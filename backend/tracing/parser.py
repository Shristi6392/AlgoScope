import copy
import json
import re

from .engine import (
    ExecutionStep,
    ExecutionTrace,
    VariableState,
)


def parse_gdb_output(output: str) -> ExecutionTrace:
    steps = []
    current_variables = {}
    current_step = None

    def save_snapshot():
        if current_step is not None:
            steps.append(
                ExecutionStep(
                    step_index=current_step,
                    line=0,
                    event="locals_snapshot",
                    variables=copy_variables(current_variables),
                    function="main",
                    description="GDB local-variable snapshot",
                )
            )

    for raw_line in output.splitlines():
        line = raw_line.strip()

        marker = re.match(r"^ALGO_STEP_(\d+)$", line)

        if marker:
            save_snapshot()
            current_step = int(marker.group(1))
            current_variables = {}
            continue

        match = re.match(
            r"^([a-zA-Z_]\w*)\s*=\s*(-?\d+)$",
            line,
        )

        if match and current_step is not None:
            name = match.group(1)
            value = int(match.group(2))

            current_variables[name] = VariableState(
                value=value,
                initialized=False,
                type="unknown",
            )

    save_snapshot()

    return ExecutionTrace(
        status="completed",
        steps=steps,
    )


def copy_variables(variables):
    return {
        name: VariableState(
            value=copy.deepcopy(variable.value),
            initialized=variable.initialized,
            type=variable.type,
        )
        for name, variable in variables.items()
    }


def parse_runtime_events(output: str) -> ExecutionTrace:
    steps = []
    current_variables = {}
    call_stack = []

    def stack_snapshot():
        return copy.deepcopy(call_stack)

    def active_function():
        return call_stack[-1]["function"] if call_stack else "main"

    def append_frame_step(
        event, line, description, frame_id=None,
        popped_frame=None, function_name=None
    ):
        steps.append(
            ExecutionStep(
                step_index=len(steps) + 1,
                line=line,
                event=event,
                variables=copy_variables(current_variables),
                function=function_name or active_function(),
                description=description,
                call_stack=stack_snapshot(),
                frame_id=frame_id,
                popped_frame=copy.deepcopy(popped_frame),
            )
        )

    for raw_line in output.splitlines():
        raw_line = raw_line.strip()

        if not raw_line:
            continue

        try:
            event_data = json.loads(raw_line)
        except json.JSONDecodeError:
            return ExecutionTrace(
                status="error",
                steps=steps,
                error="Invalid runtime event JSON.",
            )

        if not isinstance(event_data, dict):
            return ExecutionTrace(
                status="error",
                steps=steps,
                error="Runtime event must be a JSON object.",
            )

        event_type = event_data.get("event")
        line = event_data.get("line", 0)

        if not isinstance(line, int) or isinstance(line, bool) or line < 0:
            return ExecutionTrace(
                status="error",
                steps=steps,
                error="Invalid runtime event line.",
            )

        if event_type == "function_enter":
            frame_id = event_data.get("frame_id")
            function_name = event_data.get("function")
            args = event_data.get("args")

            if (
                not isinstance(frame_id, int)
                or isinstance(frame_id, bool)
                or frame_id <= 0
                or not isinstance(function_name, str)
                or not function_name.isidentifier()
                or not isinstance(args, dict)
                or any(
                    not isinstance(name, str)
                    or not name.isidentifier()
                    or isinstance(value, bool)
                    or not isinstance(value, int)
                    for name, value in args.items()
                )
                or any(frame["frame_id"] == frame_id for frame in call_stack)
            ):
                return ExecutionTrace(
                    status="error",
                    steps=steps,
                    error="Invalid function entry event.",
                )

            frame = {
                "frame_id": frame_id,
                "function": function_name,
                "args": copy.deepcopy(args),
                "locals": {},
                "return_value": None,
            }

            call_stack.append(frame)

            append_frame_step(
                "function_enter",
                line,
                f"Entered {function_name} (frame {frame_id})",
                frame_id=frame_id,
            )

        elif event_type == "return_value":
            frame_id = event_data.get("frame_id")
            value = event_data.get("value")

            if (
                not call_stack
                or not isinstance(frame_id, int)
                or isinstance(frame_id, bool)
                or frame_id != call_stack[-1]["frame_id"]
                or isinstance(value, bool)
                or not isinstance(value, int)
            ):
                return ExecutionTrace(
                    status="error",
                    steps=steps,
                    error="Invalid function return event.",
                )

            call_stack[-1]["return_value"] = value

            append_frame_step(
                "return_value",
                line,
                f"{call_stack[-1]['function']} returned {value}",
                frame_id=frame_id,
            )

        elif event_type == "function_exit":
            frame_id = event_data.get("frame_id")
            function_name = event_data.get("function")

            if (
                not call_stack
                or not isinstance(frame_id, int)
                or isinstance(frame_id, bool)
                or frame_id != call_stack[-1]["frame_id"]
                or function_name != call_stack[-1]["function"]
            ):
                return ExecutionTrace(
                    status="error",
                    steps=steps,
                    error="Invalid function exit event.",
                )

            popped_frame = call_stack.pop()

            append_frame_step(
                "function_exit",
                line,
                f"Exited {function_name} (frame {frame_id})",
                frame_id=frame_id,
                popped_frame=popped_frame,
                function_name=popped_frame["function"],
            )

        elif event_type == "variable_update":
            name = event_data.get("name")
            value = event_data.get("value")
            variable_type = event_data.get("type", "unknown")

            if (
                not isinstance(name, str)
                or not name.isidentifier()
                or isinstance(value, bool)
                or not isinstance(value, (int, float, str))
                or not isinstance(variable_type, str)
            ):
                return ExecutionTrace(
                    status="error",
                    steps=steps,
                    error="Invalid variable update event.",
                )

            current_variables[name] = VariableState(
                value=value,
                initialized=True,
                type=variable_type,
            )

            event_frame_id = event_data.get("frame_id")

            if event_frame_id is not None:
                if (
                    not isinstance(event_frame_id, int)
                    or isinstance(event_frame_id, bool)
                    or not call_stack
                    or event_frame_id != call_stack[-1]["frame_id"]
                ):
                    return ExecutionTrace(
                        status="error",
                        steps=steps,
                        error="Invalid variable update frame.",
                    )

                call_stack[-1]["locals"][name] = {
                    "value": copy.deepcopy(value),
                    "type": variable_type,
                }

            steps.append(
                ExecutionStep(
                    step_index=len(steps) + 1,
                    line=line,
                    event="variable_update",
                    variables=copy_variables(current_variables),
                    function=active_function(),
                    description=f"{name} updated to {value}",
                    call_stack=stack_snapshot(),
                    frame_id=(
                        call_stack[-1]["frame_id"]
                        if call_stack else None
                    ),
                )
            )

        elif event_type == "array_update":
            name = event_data.get("name")
            values = event_data.get("values")
            changed_index = event_data.get("changed_index", -1)

            if (
                not isinstance(name, str)
                or not name.isidentifier()
                or not isinstance(values, list)
                or not all(
                    isinstance(value, int) and not isinstance(value, bool)
                    for value in values
                )
                or not isinstance(changed_index, int)
                or isinstance(changed_index, bool)
                or changed_index < -1
                or changed_index >= len(values)
            ):
                return ExecutionTrace(
                    status="error",
                    steps=steps,
                    error="Invalid array update event.",
                )

            current_variables[name] = VariableState(
                value=copy.deepcopy(values),
                initialized=True,
                type="int[]",
            )

            steps.append(
                ExecutionStep(
                    step_index=len(steps) + 1,
                    line=line,
                    event="array_update",
                    variables=copy_variables(current_variables),
                    function=active_function(),
                    call_stack=stack_snapshot(),
                    frame_id=(
                        call_stack[-1]["frame_id"]
                        if call_stack else None
                    ),
                    description=(
                        f"{name} initialized: {values}"
                        if changed_index == -1
                        else f"{name}[{changed_index}] updated: {values}"
                    ),
                    changed_index=(
                        None if changed_index == -1 else changed_index
                    ),
                )
            )

        elif event_type == "matrix_update":
            name = event_data.get("name")
            values = event_data.get("values")
            rows = event_data.get("rows")
            cols = event_data.get("cols")
            changed_row = event_data.get("changed_row", -1)
            changed_col = event_data.get("changed_col", -1)
            operation = event_data.get("operation")

            valid_values = (
                isinstance(values, list)
                and len(values) == rows
                and all(
                    isinstance(row, list)
                    and len(row) == cols
                    and all(
                        isinstance(value, int) and not isinstance(value, bool)
                        for value in row
                    )
                    for row in values
                )
            ) if (
                isinstance(rows, int) and not isinstance(rows, bool)
                and rows > 0
                and isinstance(cols, int) and not isinstance(cols, bool)
                and cols > 0
            ) else False

            valid_coordinates = (
                changed_row == -1 and changed_col == -1
            ) or (
                isinstance(changed_row, int)
                and not isinstance(changed_row, bool)
                and isinstance(changed_col, int)
                and not isinstance(changed_col, bool)
                and 0 <= changed_row < rows
                and 0 <= changed_col < cols
            )

            if (
                not isinstance(name, str)
                or not name.isidentifier()
                or not valid_values
                or not valid_coordinates
                or operation not in {"initialize", "update"}
                or (
                    operation == "initialize"
                    and (changed_row != -1 or changed_col != -1)
                )
                or (
                    operation == "update"
                    and (changed_row < 0 or changed_col < 0)
                )
            ):
                return ExecutionTrace(
                    status="error",
                    steps=steps,
                    error="Invalid matrix update event.",
                )

            current_variables[name] = VariableState(
                value=copy.deepcopy(values),
                initialized=True,
                type="int[][]",
            )

            is_initialization = operation == "initialize"

            steps.append(
                ExecutionStep(
                    step_index=len(steps) + 1,
                    line=line,
                    event="matrix_update",
                    variables=copy_variables(current_variables),
                    function=active_function(),
                    call_stack=stack_snapshot(),
                    frame_id=(
                        call_stack[-1]["frame_id"]
                        if call_stack else None
                    ),
                    description=(
                        f"{name} initialized ({rows} x {cols})"
                        if is_initialization
                        else (
                            f"{name}[{changed_row}][{changed_col}] "
                            f"updated to {values[changed_row][changed_col]}"
                        )
                    ),
                    changed_row=(
                        None if is_initialization else changed_row
                    ),
                    changed_col=(
                        None if is_initialization else changed_col
                    ),
                )
            )

        elif event_type == "vector_update":
            name = event_data.get("name")
            values = event_data.get("values")
            operation = event_data.get("operation")

            if (
                not isinstance(name, str)
                or not name.isidentifier()
                or not isinstance(values, list)
                or not all(
                    isinstance(value, int) and not isinstance(value, bool)
                    for value in values
                )
                or operation not in ("initialize", "push_back", "pop_back")
            ):
                return ExecutionTrace(
                    status="error",
                    steps=steps,
                    error="Invalid vector update event.",
                )

            current_variables[name] = VariableState(
                value=copy.deepcopy(values),
                initialized=True,
                type="vector<int>",
            )

            descriptions = {
                "initialize": f"{name} initialized: {values}",
                "push_back": f"{name}: push_back → {values}",
                "pop_back": f"{name}: pop_back → {values}",
            }

            steps.append(
                ExecutionStep(
                    step_index=len(steps) + 1,
                    line=line,
                    event="vector_update",
                    variables=copy_variables(current_variables),
                    function=active_function(),
                    call_stack=stack_snapshot(),
                    frame_id=(
                        call_stack[-1]["frame_id"]
                        if call_stack else None
                    ),
                    description=descriptions[operation],
                )
            )

        elif event_type == "graph_update":
            name = event_data.get("name")
            vertices = event_data.get("vertices")
            adjacency = event_data.get("adjacency")
            operation = event_data.get("operation")

            valid_adjacency = (
                isinstance(adjacency, list)
                and isinstance(vertices, int)
                and not isinstance(vertices, bool)
                and vertices >= 0
                and len(adjacency) == vertices
                and all(
                    isinstance(neighbors, list)
                    and all(
                        isinstance(neighbor, int)
                        and not isinstance(neighbor, bool)
                        and 0 <= neighbor < vertices
                        for neighbor in neighbors
                    )
                    for neighbors in adjacency
                )
            )

            if (
                not isinstance(name, str)
                or not name.isidentifier()
                or not valid_adjacency
                or operation not in ("initialize", "add_edge")
            ):
                return ExecutionTrace(
                    status="error",
                    steps=steps,
                    error="Invalid graph update event.",
                )

            graph_snapshot = {
                "vertices": vertices,
                "adjacency": copy.deepcopy(adjacency),
            }

            current_variables[name] = VariableState(
                value=graph_snapshot,
                initialized=True,
                type="graph<int>",
            )

            description = (
                f"{name} initialized with {vertices} vertices"
                if operation == "initialize"
                else f"{name}: edge added"
            )

            steps.append(
                ExecutionStep(
                    step_index=len(steps) + 1,
                    line=line,
                    event="graph_update",
                    variables=copy_variables(current_variables),
                    function=active_function(),
                    call_stack=stack_snapshot(),
                    frame_id=(
                        call_stack[-1]["frame_id"]
                        if call_stack else None
                    ),
                    description=description,
                )
            )

        elif event_type == "stack_update":
            name = event_data.get("name")
            values = event_data.get("values")
            operation = event_data.get("operation")

            if (
                not isinstance(name, str)
                or not name.isidentifier()
                or not isinstance(values, list)
                or not all(
                    isinstance(value, int) and not isinstance(value, bool)
                    for value in values
                )
                or operation not in ("initialize", "push", "pop")
            ):
                return ExecutionTrace(
                    status="error",
                    steps=steps,
                    error="Invalid stack update event.",
                )

            current_variables[name] = VariableState(
                value=copy.deepcopy(values),
                initialized=True,
                type="stack<int>",
            )

            descriptions = {
                "initialize": f"{name} initialized: {values}",
                "push": f"{name}: push → {values}",
                "pop": f"{name}: pop → {values}",
            }

            steps.append(
                ExecutionStep(
                    step_index=len(steps) + 1,
                    line=line,
                    event="stack_update",
                    variables=copy_variables(current_variables),
                    function=active_function(),
                    call_stack=stack_snapshot(),
                    frame_id=(
                        call_stack[-1]["frame_id"]
                        if call_stack else None
                    ),
                    description=descriptions[operation],
                )
            )

        elif event_type == "queue_update":
            name = event_data.get("name")
            values = event_data.get("values")
            operation = event_data.get("operation")

            if (
                not isinstance(name, str)
                or not name.isidentifier()
                or not isinstance(values, list)
                or not all(
                    isinstance(value, int) and not isinstance(value, bool)
                    for value in values
                )
                or operation not in ("initialize", "push", "pop")
            ):
                return ExecutionTrace(
                    status="error",
                    steps=steps,
                    error="Invalid queue update event.",
                )

            current_variables[name] = VariableState(
                value=copy.deepcopy(values),
                initialized=True,
                type="queue<int>",
            )

            descriptions = {
                "initialize": f"{name} initialized: {values}",
                "push": f"{name}: enqueue → {values}",
                "pop": f"{name}: dequeue → {values}",
            }

            steps.append(
                ExecutionStep(
                    step_index=len(steps) + 1,
                    line=line,
                    event="queue_update",
                    variables=copy_variables(current_variables),
                    function=active_function(),
                    call_stack=stack_snapshot(),
                    frame_id=(
                        call_stack[-1]["frame_id"]
                        if call_stack else None
                    ),
                    description=descriptions[operation],
                )
            )

        elif event_type == "priority_queue_update":
            name = event_data.get("name")
            values = event_data.get("values")
            top = event_data.get("top")
            operation = event_data.get("operation")

            valid_values = (
                isinstance(values, list)
                and all(
                    isinstance(value, int) and not isinstance(value, bool)
                    for value in values
                )
            )

            valid_top = (
                (top is None and valid_values and not values)
                or (
                    valid_values
                    and bool(values)
                    and isinstance(top, int)
                    and not isinstance(top, bool)
                    and top == values[0]
                )
            )

            if (
                not isinstance(name, str)
                or not name.isidentifier()
                or not valid_values
                or not valid_top
                or operation not in ("initialize", "push", "pop")
            ):
                return ExecutionTrace(
                    status="error",
                    steps=steps,
                    error="Invalid priority queue update event.",
                )

            current_variables[name] = VariableState(
                value=copy.deepcopy(values),
                initialized=True,
                type="priority_queue<int>",
            )

            descriptions = {
                "initialize": f"{name} initialized: {values}",
                "push": f"{name}: push → {values} (top: {top})",
                "pop": f"{name}: pop → {values} (top: {top})",
            }

            steps.append(
                ExecutionStep(
                    step_index=len(steps) + 1,
                    line=line,
                    event="priority_queue_update",
                    variables=copy_variables(current_variables),
                    function=active_function(),
                    call_stack=stack_snapshot(),
                    frame_id=(
                        call_stack[-1]["frame_id"]
                        if call_stack else None
                    ),
                    description=descriptions[operation],
                )
            )

        elif event_type == "map_update":
            name = event_data.get("name")
            entries = event_data.get("entries")
            operation = event_data.get("operation")

            valid_entries = (
                isinstance(entries, list)
                and all(
                    isinstance(entry, dict)
                    and isinstance(entry.get("key"), int)
                    and not isinstance(entry.get("key"), bool)
                    and isinstance(entry.get("value"), int)
                    and not isinstance(entry.get("value"), bool)
                    for entry in entries
                )
            )

            keys = [entry["key"] for entry in entries] if valid_entries else []

            if (
                not isinstance(name, str)
                or not name.isidentifier()
                or not valid_entries
                or len(keys) != len(set(keys))
                or operation not in ("initialize", "update", "insert", "erase", "clear")
            ):
                return ExecutionTrace(
                    status="error",
                    steps=steps,
                    error="Invalid map update event.",
                )

            map_values = [
                [entry["key"], entry["value"]]
                for entry in entries
            ]

            current_variables[name] = VariableState(
                value=copy.deepcopy(map_values),
                initialized=True,
                type="map<int,int>",
            )

            descriptions = {
                "initialize": f"{name} initialized: {map_values}",
                "update": f"{name} key/value updated: {map_values}",
                "insert": f"{name}: inserted entry → {map_values}",
                "erase": f"{name}: erased entry → {map_values}",
                "clear": f"{name}: cleared",
            }

            steps.append(
                ExecutionStep(
                    step_index=len(steps) + 1,
                    line=line,
                    event="map_update",
                    variables=copy_variables(current_variables),
                    function=active_function(),
                    call_stack=stack_snapshot(),
                    frame_id=(
                        call_stack[-1]["frame_id"]
                        if call_stack else None
                    ),
                    description=descriptions[operation],
                )
            )

        elif event_type == "set_update":
            name = event_data.get("name")
            values = event_data.get("values")
            operation = event_data.get("operation")

            if (
                not isinstance(name, str)
                or not name.isidentifier()
                or not isinstance(values, list)
                or not all(
                    isinstance(value, int) and not isinstance(value, bool)
                    for value in values
                )
                or len(values) != len(set(values))
                or values != sorted(values)
                or operation not in ("initialize", "insert", "erase", "clear")
            ):
                return ExecutionTrace(
                    status="error",
                    steps=steps,
                    error="Invalid set update event.",
                )

            current_variables[name] = VariableState(
                value=copy.deepcopy(values),
                initialized=True,
                type="set<int>",
            )

            descriptions = {
                "initialize": f"{name} initialized: {values}",
                "insert": f"{name}: inserted value → {values}",
                "erase": f"{name}: erased value → {values}",
                "clear": f"{name}: cleared",
            }

            steps.append(
                ExecutionStep(
                    step_index=len(steps) + 1,
                    line=line,
                    event="set_update",
                    variables=copy_variables(current_variables),
                    function=active_function(),
                    call_stack=stack_snapshot(),
                    frame_id=(
                        call_stack[-1]["frame_id"]
                        if call_stack else None
                    ),
                    description=descriptions[operation],
                )
            )

        elif event_type == "linked_list_update":
            name = event_data.get("name")
            head = event_data.get("head")
            nodes = event_data.get("nodes")
            has_cycle = event_data.get("has_cycle")
            operation = event_data.get("operation")

            valid_nodes = (
                isinstance(nodes, list)
                and all(
                    isinstance(node, dict)
                    and isinstance(node.get("id"), int)
                    and not isinstance(node.get("id"), bool)
                    and isinstance(node.get("value"), int)
                    and not isinstance(node.get("value"), bool)
                    and (
                        node.get("next") is None
                        or (
                            isinstance(node.get("next"), int)
                            and not isinstance(node.get("next"), bool)
                        )
                    )
                    for node in nodes
                )
            )

            node_ids = (
                [node["id"] for node in nodes]
                if valid_nodes
                else []
            )

            valid_links = (
                valid_nodes
                and len(node_ids) == len(set(node_ids))
                and all(
                    node["next"] is None or node["next"] in node_ids
                    for node in nodes
                )
                and (
                    head is None
                    or (
                        isinstance(head, int)
                        and not isinstance(head, bool)
                        and head in node_ids
                    )
                )
            )

            if (
                not isinstance(name, str)
                or not name.isidentifier()
                or not valid_links
                or not isinstance(has_cycle, bool)
                or operation not in ("initialize", "update")
            ):
                return ExecutionTrace(
                    status="error",
                    steps=steps,
                    error="Invalid linked-list update event.",
                )

            current_variables[name] = VariableState(
                value={
                    "head": head,
                    "nodes": copy.deepcopy(nodes),
                    "has_cycle": has_cycle,
                },
                initialized=True,
                type="linked_list<int>",
            )

            description = (
                f"{name} initialized with {len(nodes)} node(s)"
                if operation == "initialize"
                else f"{name} updated: {len(nodes)} node(s)"
            )

            if has_cycle:
                description += " (cycle detected)"

            steps.append(
                ExecutionStep(
                    step_index=len(steps) + 1,
                    line=line,
                    event="linked_list_update",
                    variables=copy_variables(current_variables),
                    function=active_function(),
                    call_stack=stack_snapshot(),
                    frame_id=(
                        call_stack[-1]["frame_id"]
                        if call_stack else None
                    ),
                    description=description,
                )
            )

        elif event_type == "tree_update":
            name = event_data.get("name")
            root = event_data.get("root")
            nodes = event_data.get("nodes")
            operation = event_data.get("operation")

            valid_nodes = (
                isinstance(nodes, list)
                and all(
                    isinstance(node, dict)
                    and isinstance(node.get("id"), int)
                    and not isinstance(node.get("id"), bool)
                    and isinstance(node.get("value"), int)
                    and not isinstance(node.get("value"), bool)
                    and all(
                        node.get(pointer) is None
                        or (
                            isinstance(node.get(pointer), int)
                            and not isinstance(node.get(pointer), bool)
                        )
                        for pointer in ("left", "right")
                    )
                    for node in nodes
                )
            )

            node_ids = (
                [node["id"] for node in nodes]
                if valid_nodes
                else []
            )

            valid_links = (
                valid_nodes
                and len(node_ids) == len(set(node_ids))
                and all(
                    node[pointer] is None or node[pointer] in node_ids
                    for node in nodes
                    for pointer in ("left", "right")
                )
                and (
                    root is None
                    or (
                        isinstance(root, int)
                        and not isinstance(root, bool)
                        and root in node_ids
                    )
                )
            )

            if (
                not isinstance(name, str)
                or not name.isidentifier()
                or not valid_links
                or operation not in ("initialize", "update")
            ):
                return ExecutionTrace(
                    status="error",
                    steps=steps,
                    error="Invalid binary-tree update event.",
                )

            current_variables[name] = VariableState(
                value={
                    "root": root,
                    "nodes": copy.deepcopy(nodes),
                },
                initialized=True,
                type="binary_tree<int>",
            )

            description = (
                f"{name} initialized with {len(nodes)} node(s)"
                if operation == "initialize"
                else f"{name} updated: {len(nodes)} node(s)"
            )

            steps.append(
                ExecutionStep(
                    step_index=len(steps) + 1,
                    line=line,
                    event="tree_update",
                    variables=copy_variables(current_variables),
                    function=active_function(),
                    call_stack=stack_snapshot(),
                    frame_id=(
                        call_stack[-1]["frame_id"]
                        if call_stack else None
                    ),
                    description=description,
                )
            )

        elif event_type == "branch":
            branch = event_data.get("branch")
            result = event_data.get("result")

            if (
                branch not in ("if", "else", "none")
                or not isinstance(result, bool)
                or (result and branch != "if")
                or (not result and branch == "if")
                or (branch == "none" and result)
            ):
                return ExecutionTrace(
                    status="error",
                    steps=steps,
                    error="Invalid branch event.",
                )

            description = (
                "if branch taken"
                if branch == "if"
                else "else branch taken"
                if branch == "else"
                else "condition false; no else branch"
            )

            steps.append(
                ExecutionStep(
                    step_index=len(steps) + 1,
                    line=line,
                    event="branch",
                    variables=copy_variables(current_variables),
                    function=active_function(),
                    call_stack=stack_snapshot(),
                    frame_id=(
                        call_stack[-1]["frame_id"]
                        if call_stack else None
                    ),
                    description=description,
                    branch=branch,
                    result=result,
                )
            )

        elif event_type == "loop_condition":
            loop_type = event_data.get("loop_type")
            loop_id = event_data.get("loop_id")
            iteration = event_data.get("iteration")
            result = event_data.get("result")

            if (
                loop_type not in ("for", "while", "do_while")
                or not isinstance(loop_id, int)
                or isinstance(loop_id, bool)
                or loop_id < 0
                or not isinstance(iteration, int)
                or isinstance(iteration, bool)
                or iteration < 1
                or not isinstance(result, bool)
            ):
                return ExecutionTrace(
                    status="error",
                    steps=steps,
                    error="Invalid loop condition event.",
                )

            outcome = "true; loop continues" if result else "false; loop exits"

            steps.append(
                ExecutionStep(
                    step_index=len(steps) + 1,
                    line=line,
                    event="loop_condition",
                    variables=copy_variables(current_variables),
                    function=active_function(),
                    call_stack=stack_snapshot(),
                    frame_id=(
                        call_stack[-1]["frame_id"]
                        if call_stack else None
                    ),
                    description=(
                        f"{loop_type} loop check {iteration}: {outcome}"
                    ),
                    result=result,
                    loop_type=loop_type,
                    loop_id=loop_id,
                    iteration=iteration,
                )
            )

    return ExecutionTrace(
        status="completed",
        steps=steps,
    )
