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

    def get_source_line(node):
        location = (
            node.get("loc")
            or node.get("range", {}).get("begin", {})
        )

        if "expansionLoc" in location:
            location = location["expansionLoc"]

        offset = location.get("offset")

        if offset is not None:
            return source_bytes.count(b"\n", 0, offset) + 1

        return location.get("line")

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

        if kind == "VarDecl" and node.get("name"):
            declarations.append({
                "kind": "variable",
                "name": node["name"],
                "type": node.get("type", {}).get("qualType"),
                "initialized": node.get("init") is not None,
                "line": get_source_line(node),
            })

        elif kind == "BinaryOperator":
            declarations.append({
                "kind": "binary_operator",
                "operator": node.get("opcode"),
                "line": get_source_line(node),
            })

        elif kind in ("IfStmt", "ForStmt", "WhileStmt", "DoStmt", "SwitchStmt"):
            declarations.append({
                "kind": "control_flow",
                "statement": kind,
                "line": get_source_line(node),
            })

        for child in node.get("inner", []):
            walk(child)



    walk(main_function)

    return declarations
