
from pathlib import Path
import json
import subprocess


def parse_cpp_ast(source_file: str):
    result = subprocess.run(
        [
            "clang++",
            "-std=c++17",
            "-Xclang",
            "-ast-dump=json",
            "-fsyntax-only",
            source_file,
        ],
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        raise RuntimeError(result.stderr)

    ast = json.loads(result.stdout)

    declarations = []
    source_bytes = Path(source_file).read_bytes()

    def get_location(node):
        location = node.get("range", {}).get("begin", {})

        if "expansionLoc" in location:
            location = location["expansionLoc"]

        offset = location.get("offset")

        line = (
            source_bytes.count(b"\n", 0, offset) + 1
            if offset is not None
            else location.get("line")
        )

        return {
            "line": line,
            "start_offset": offset,
        }

    def get_source_range(node):
        source_range = node.get("range", {})
        begin = source_range.get("begin", {})
        end = source_range.get("end", {})

        if "expansionLoc" in begin:
            begin = begin["expansionLoc"]

        if "expansionLoc" in end:
            end = end["expansionLoc"]

        start_offset = begin.get("offset")
        end_offset = end.get("offset")
        end_token_length = end.get("tokLen", 0)

        return {
            "start_offset": start_offset,
            "end_offset": end_offset,
            "end_token_length": end_token_length,
            "end_exclusive": (
                end_offset + end_token_length
                if end_offset is not None
                else None
            ),
        }

    def find_main(node):
        if not isinstance(node, dict):
            return None

        if (
            node.get("kind") == "FunctionDecl"
            and node.get("name") == "main"
        ):
            return node

        for child in node.get("inner", []):
            found = find_main(child)
            if found:
                return found

        return None

    main_function = find_main(ast)

    if not main_function:
        return declarations

    def walk(node):
        if not isinstance(node, dict):
            return

        kind = node.get("kind")
        location = get_location(node)
        source_range = get_source_range(node)

        if kind == "VarDecl" and node.get("name"):
            declarations.append({
                "kind": "variable",
                "name": node["name"],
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

        elif kind in (
            "IfStmt",
            "ForStmt",
            "WhileStmt",
            "DoStmt",
            "SwitchStmt",
        ):
            declarations.append({
                "kind": "control_flow",
                "statement": kind,
                **location,
                **source_range,
            })

        for child in node.get("inner", []):
            walk(child)

    walk(main_function)

    return declarations

