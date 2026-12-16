from pathlib import Path
import json
import subprocess


def parse_cpp_ast(cpp_file):
    cpp_path = Path(cpp_file).resolve()

    if not cpp_path.exists():
        raise FileNotFoundError(f"C++ file not found: {cpp_path}")

    source_bytes = cpp_path.read_bytes()
    source_length = len(source_bytes)

    result = subprocess.run(
        [
            "clang++",
            "-std=c++17",
            "-Xclang",
            "-ast-dump=json",
            "-fsyntax-only",
            str(cpp_path),
        ],
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        raise RuntimeError(result.stderr)

    ast = json.loads(result.stdout)
    declarations = []

    def unwrap_location(location):
        if not isinstance(location, dict):
            return {}

        return (
            location.get("expansionLoc")
            or location.get("spellingLoc")
            or location
        )

    def get_location(node):
        location = unwrap_location(node.get("loc", {}))

        if not location:
            source_range = node.get("range", {})
            location = unwrap_location(source_range.get("begin", {}))

        offset = location.get("offset")
        line = location.get("line")

        if line is None and offset is not None:
            line = source_bytes[:offset].count(b"\n") + 1

        return {
            "line": line,
            "offset": offset,
        }

    def get_source_range(node):
        source_range = node.get("range", {})

        start = unwrap_location(source_range.get("begin", {}))
        end = unwrap_location(source_range.get("end", {}))

        start_offset = start.get("offset")
        end_offset = end.get("offset")
        end_token_length = end.get("tokLen", 1)

        if start_offset is None or end_offset is None:
            return {
                "start_offset": None,
                "end_offset": None,
                "end_token_length": None,
                "end_exclusive": None,
            }

        return {
            "start_offset": start_offset,
            "end_offset": end_offset,
            "end_token_length": end_token_length,
            "end_exclusive": end_offset + end_token_length,
        }

    def find_user_functions(node):
        functions = []

        def search(current):
            if not isinstance(current, dict):
                return

            if current.get("kind") == "FunctionDecl":
                children = current.get("inner", [])

                has_body = any(
                    child.get("kind") == "CompoundStmt"
                    for child in children
                    if isinstance(child, dict)
                )

                source_range = get_source_range(current)

                start = source_range["start_offset"]
                end = source_range["end_offset"]

                if (
                    has_body
                    and start is not None
                    and end is not None
                    and 0 <= start < source_length
                    and 0 <= end < source_length
                ):
                    functions.append(current)

            for child in current.get("inner", []):
                search(child)

        search(node)
        return functions

    def find_callee_name(node):
        if not isinstance(node, dict):
            return None

        if node.get("kind") == "DeclRefExpr":
            referenced = node.get("referencedDecl", {})
            return referenced.get("name")

        for child in node.get("inner", []):
            name = find_callee_name(child)
            if name:
                return name

        return None

    def walk(node):
        if not isinstance(node, dict):
            return

        kind = node.get("kind")
        location = get_location(node)
        source_range = get_source_range(node)

        if kind == "ParmVarDecl" and node.get("name"):
            declarations.append({
                "kind": "parameter",
                "name": node.get("name"),
                "type": node.get("type", {}).get("qualType"),
                **location,
                **source_range,
            })

        elif kind == "VarDecl" and node.get("name"):
            declarations.append({
                "kind": "variable",
                "name": node.get("name"),
                "type": node.get("type", {}).get("qualType"),
                "initialized": node.get("init") is not None,
                **location,
                **source_range,
            })

        elif kind == "BinaryOperator":
            declarations.append({
                "kind": "binary_operator",
                "operator": node.get("opcode"),
                **location,
                **source_range,
            })

        elif kind == "UnaryOperator":
            declarations.append({
                "kind": "unary_operator",
                "operator": node.get("opcode"),
                **location,
                **source_range,
            })

        elif kind == "CallExpr":
            callee_name = None
            children = node.get("inner", [])

            if children:
                callee_name = find_callee_name(children[0])

            declarations.append({
                "kind": "function_call",
                "name": callee_name,
                **location,
                **source_range,
            })

        elif kind in (
            "IfStmt",
            "ForStmt",
            "WhileStmt",
            "DoStmt",
            "SwitchStmt",
            "CaseStmt",
            "DefaultStmt",
        ):
            declarations.append({
                "kind": kind,
                "has_else": node.get("hasElse", False),
                **location,
                **source_range,
            })

        for child in node.get("inner", []):
            walk(child)

    functions = find_user_functions(ast)

    for function in functions:
        function_location = get_location(function)
        function_range = get_source_range(function)

        declarations.append({
            "kind": "function",
            "name": function.get("name"),
            "return_type": function.get("type", {}).get("qualType"),
            **function_location,
            **function_range,
        })

    for function in functions:
        for child in function.get("inner", []):
            if isinstance(child, dict):
                walk(child)

    return declarations
