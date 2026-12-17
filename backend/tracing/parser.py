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
                    variables=current_variables.copy(),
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


def parse_runtime_events(output: str) -> ExecutionTrace:
    steps = []
    current_variables = {}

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

        if event_data.get("event") != "variable_update":
            continue

        name = event_data.get("name")
        value = event_data.get("value")
        line = event_data.get("line", 0)
        variable_type = event_data.get("type", "unknown")

        if (
            not isinstance(name, str)
            or not name.isidentifier()
            or isinstance(value, bool)
            or not isinstance(value, (int, float, str))
            or not isinstance(line, int)
            or line < 0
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

        step_index = len(steps) + 1

        steps.append(
            ExecutionStep(
                step_index=step_index,
                line=line,
                event="variable_update",
                variables={
                    key: VariableState(
                        value=variable.value,
                        initialized=variable.initialized,
                        type=variable.type,
                    )
                    for key, variable in current_variables.items()
                },
                function="main",
                description=f"{name} updated to {value}",
            )
        )

    return ExecutionTrace(
        status="completed",
        steps=steps,
    )
