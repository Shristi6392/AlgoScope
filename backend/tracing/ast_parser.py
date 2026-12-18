from pathlib import Path
import json
import subprocess
import re




def find_preprocessor_directives(source_bytes):
    import re

    declarations = []
    lines = source_bytes.splitlines(keepends=True)

    offset = 0
    pending = b""
    pending_offset = 0
    pending_line = 1

    pattern = re.compile(
        rb"^[ \t]*#[ \t]*"
        rb"(define|include|ifdef|ifndef|if|elif|else|endif|undef)\b"
        rb"(.*)$",
        re.DOTALL,
    )

    for line_number, line in enumerate(lines, 1):
        if not pending:
            pending_offset = offset
            pending_line = line_number

        pending += line
        offset += len(line)

        if line.rstrip(b"\r\n").endswith(b"\\"):
            continue

        raw = pending
        pending = b""

        match = pattern.match(raw.strip())
        if not match:
            continue

        directive = match.group(1).decode()
        argument = match.group(2).strip()

        record = {
            "line": pending_line,
            "start_offset": pending_offset,
            "end_offset": pending_offset + len(raw) - 1,
            "end_token_length": 1,
            "end_exclusive": pending_offset + len(raw),
            "source_text": raw.decode("utf-8", errors="replace").strip(),
        }

        if directive == "define":
            macro = re.match(
                rb"([A-Za-z_][A-Za-z0-9_]*)(\([^)]*\))?(?:[ \t]+(.*))?$",
                argument,
                re.DOTALL,
            )
            if not macro:
                continue

            parameters = macro.group(2)
            replacement = macro.group(3) or b""

            record.update({
                "kind": "macro_definition",
                "name": macro.group(1).decode(),
                "macro_type": "function_like" if parameters is not None else "object_like",
                "parameters": parameters[1:-1].decode().strip() if parameters is not None else None,
                "replacement": replacement.decode("utf-8", errors="replace").strip(),
            })

        elif directive == "include":
            record.update({
                "kind": "include_directive",
                "target": argument.decode("utf-8", errors="replace").strip(),
            })

        elif directive == "undef":
            record.update({
                "kind": "macro_undefinition",
                "name": argument.decode("utf-8", errors="replace").strip(),
            })

        else:
            record.update({
                "kind": "conditional_directive",
                "directive": directive,
                "expression": argument.decode("utf-8", errors="replace").strip(),
            })

        declarations.append(record)

    if pending:
        match = pattern.match(pending.strip())
        if match:
            directive = match.group(1).decode()
            argument = match.group(2).strip()
            if directive in ("ifdef", "ifndef", "if", "elif", "else", "endif"):
                declarations.append({
                    "kind": "conditional_directive",
                    "directive": directive,
                    "expression": argument.decode("utf-8", errors="replace").strip(),
                    "line": pending_line,
                    "start_offset": pending_offset,
                    "end_offset": pending_offset + len(pending) - 1,
                    "end_token_length": 1,
                    "end_exclusive": pending_offset + len(pending),
                })

    return declarations


class CppSyntaxError(Exception):
    """Raised when Clang detects invalid C++ source code."""


def parse_cpp_ast(cpp_file):
    cpp_path = Path(cpp_file).resolve()

    if not cpp_path.exists():
        raise FileNotFoundError(f"C++ file not found: {cpp_path}")

    source_bytes = cpp_path.read_bytes()
    source_length = len(source_bytes)

    result = subprocess.run(
        [
            "clang++", "-std=c++17",
            "-Xclang", "-ast-dump=json",
            "-fsyntax-only", str(cpp_path),
        ],
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        raise CppSyntaxError(result.stderr)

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
            location = unwrap_location(
                node.get("range", {}).get("begin", {})
            )

        offset = location.get("offset")
        line = location.get("line")

        if line is None and offset is not None:
            line = source_bytes[:offset].count(b"\n") + 1

        return {"line": line, "offset": offset}

    def get_source_range(node):
        source_range = node.get("range", {})
        start = unwrap_location(source_range.get("begin", {}))
        end = unwrap_location(source_range.get("end", {}))

        start_offset = start.get("offset")
        end_offset = end.get("offset")
        token_length = end.get("tokLen", 1)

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
            "end_token_length": token_length,
            "end_exclusive": end_offset + token_length,
        }

    def is_user_source(node):
        location = unwrap_location(node.get("loc", {}))

        if not location:
            location = unwrap_location(
                node.get("range", {}).get("begin", {})
            )

        if location.get("includedFrom"):
            return False

        source_range = get_source_range(node)
        start = source_range["start_offset"]
        end = source_range["end_offset"]

        return (
            start is not None
            and end is not None
            and 0 <= start < source_length
            and 0 <= end < source_length
        )

    def find_user_records(node):
        records = []

        def search(current):
            if not isinstance(current, dict):
                return

            if current.get("kind") in ("RecordDecl", "CXXRecordDecl"):
                if (
                    current.get("name")
                    and current.get("completeDefinition")
                    and not current.get("isImplicit", False)
                    and is_user_source(current)
                ):
                    records.append(current)

            for child in current.get("inner", []):
                search(child)

        search(node)
        return records

    def find_user_functions(node):
        functions = []

        def search(current):
            if not isinstance(current, dict):
                return

            if current.get("kind") in ("FunctionDecl", "CXXMethodDecl"):
                has_body = any(
                    isinstance(child, dict)
                    and child.get("kind") == "CompoundStmt"
                    for child in current.get("inner", [])
                )

                if has_body and is_user_source(current):
                    functions.append(current)

            for child in current.get("inner", []):
                search(child)

        search(node)
        return functions

    def find_user_lambdas(node):
        lambdas = []

        def search(current):
            if not isinstance(current, dict):
                return

            if current.get("kind") == "LambdaExpr" and is_user_source(current):
                lambdas.append(current)

            for child in current.get("inner", []):
                search(child)

        search(node)
        return lambdas

    def find_user_templates(node):
        templates = []

        template_kinds = {
            "FunctionTemplateDecl",
            "ClassTemplateDecl",
            "TemplateTypeParmDecl",
            "ClassTemplateSpecializationDecl",
        }

        def search(current):
            if not isinstance(current, dict):
                return

            kind = current.get("kind")

            if (
                kind in template_kinds
                and current.get("name")
                and not current.get("isImplicit", False)
                and is_user_source(current)
            ):
                templates.append(current)

            for child in current.get("inner", []):
                search(child)

        search(node)
        return templates

    def find_callee_name(node):
        if not isinstance(node, dict):
            return None

        if node.get("kind") == "DeclRefExpr":
            return node.get("referencedDecl", {}).get("name")

        for child in node.get("inner", []):
            name = find_callee_name(child)
            if name:
                return name

        return None

    def find_decl_name(node):
        if not isinstance(node, dict):
            return None

        if node.get("kind") == "DeclRefExpr":
            return node.get("referencedDecl", {}).get("name")

        if node.get("kind") == "CXXOperatorCallExpr":
            children = node.get("inner", [])
            if len(children) > 1:
                object_name = find_decl_name(children[1])
                if object_name:
                    return object_name

        for child in node.get("inner", []):
            name = find_decl_name(child)
            if name:
                return name

        return None

    container_types = {
        "vector": "sequence",
        "list": "sequence",
        "deque": "sequence",
        "stack": "stack",
        "queue": "queue",
        "priority_queue": "priority_queue",
        "map": "ordered_associative",
        "unordered_map": "unordered_associative",
        "set": "ordered_associative",
        "unordered_set": "unordered_associative",
    }

    def get_container_type(type_name):
        if not type_name:
            return None

        cleaned = re.sub(r"\b(const|volatile)\b|[&*]", "", type_name)

        match = re.search(
            r"(?:^|::)(vector|list|deque|stack|queue|priority_queue|"
            r"map|unordered_map|set|unordered_set)\s*<",
            cleaned,
        )

        return match.group(1) if match else None

    def walk(node):
        if not isinstance(node, dict):
            return

        kind = node.get("kind")

        if kind != "TranslationUnitDecl" and not is_user_source(node):
            return

        location = get_location(node)
        source_range = get_source_range(node)

        if kind == "NamespaceDecl" and is_user_source(node):
            declarations.append({
                "kind": "namespace_definition",
                "name": node.get("name"),
                "anonymous": node.get("name") is None,
                **location,
                **source_range,
            })

        elif kind == "EnumDecl" and is_user_source(node):
            declarations.append({
                "kind": "enum_definition",
                "name": node.get("name"),
                "enum_type": (
                    "enum class"
                    if node.get("scopedEnumTag") else "enum"
                ),
                "underlying_type": (
                    node.get("fixedUnderlyingType", {}).get("qualType")
                ),
                **location,
                **source_range,
            })

        elif kind == "EnumConstantDecl" and is_user_source(node):
            def find_enum_value(current):
                if not isinstance(current, dict):
                    return None

                if current.get("value") is not None:
                    return current["value"]

                for child in current.get("inner", []):
                    value = find_enum_value(child)
                    if value is not None:
                        return value

                return None

            declarations.append({
                "kind": "enum_constant",
                "name": node.get("name"),
                "type": node.get("type", {}).get("qualType"),
                "value": find_enum_value(node),
                **location,
                **source_range,
            })

        elif kind == "TypedefDecl" and node.get("name") and is_user_source(node):
            declarations.append({
                "kind": "typedef_alias",
                "name": node.get("name"),
                "type": node.get("type", {}).get("qualType"),
                **location,
                **source_range,
            })

        elif kind == "TypeAliasDecl" and node.get("name") and is_user_source(node):
            declarations.append({
                "kind": "type_alias",
                "name": node.get("name"),
                "type": node.get("type", {}).get("qualType"),
                **location,
                **source_range,
            })

        elif kind == "DeclStmt":
            declarations.append({
                "kind": "declaration_statement",
                **location,
                **source_range,
            })

        elif kind == "ParmVarDecl" and node.get("name"):
            parameter_type = node.get("type", {}).get("qualType", "")

            declarations.append({
                "kind": "parameter",
                "name": node["name"],
                "type": parameter_type,
                **location,
                **source_range,
            })

            if "&" in parameter_type:
                declarations.append({
                    "kind": "reference_parameter",
                    "name": node["name"],
                    "type": parameter_type,
                    **location,
                    **source_range,
                })

        elif kind == "VarDecl" and node.get("name"):
            variable_type = node.get("type", {}).get("qualType", "")

            container_name = get_container_type(variable_type)

            if container_name:
                declarations.append({
                    "kind": "container_declaration",
                    "name": node["name"],
                    "type": variable_type,
                    "container": container_name,
                    "category": container_types[container_name],
                    **location,
                    **source_range,
                })

            declarations.append({
                "kind": "variable",
                "name": node["name"],
                "type": variable_type,
                "initialized": node.get("init") is not None,
                **location,
                **source_range,
            })

            if node.get("init"):
                initializer_map = {
                    "c": "copy",
                    "call": "direct",
                    "list": "list",
                }

                declarations.append({
                    "kind": "variable_initializer",
                    "name": node["name"],
                    "type": variable_type,
                    "initialization_style": initializer_map.get(
                        node.get("init"), "other"
                    ),
                    **location,
                    **source_range,
                })

            if "*" in variable_type:
                declarations.append({
                    "kind": "pointer_declaration",
                    "name": node["name"],
                    "type": variable_type,
                    **location,
                    **source_range,
                })

            if "&" in variable_type:
                declarations.append({
                    "kind": "reference_declaration",
                    "name": node["name"],
                    "type": variable_type,
                    **location,
                    **source_range,
                })

            base_type = variable_type.split()[0] if variable_type else ""

            if base_type in record_names:
                declarations.append({
                    "kind": "object_declaration",
                    "name": node["name"],
                    "type": variable_type,
                    **location,
                    **source_range,
                })

        elif kind == "FieldDecl" and node.get("name"):
            declarations.append({
                "kind": "class_field",
                "name": node["name"],
                "type": node.get("type", {}).get("qualType"),
                **location,
                **source_range,
            })

        elif kind in ("CXXMethodDecl", "CXXConstructorDecl",
                      "CXXDestructorDecl", "CXXConversionDecl"):
            if (
                node.get("name")
                and not node.get("isImplicit", False)
                and is_user_source(node)
            ):
                declarations.append({
                    "kind": "class_method",
                    "name": node["name"],
                    "type": node.get("type", {}).get("qualType"),
                    **location,
                    **source_range,
                })

                if node["name"].startswith("operator"):
                    declarations.append({
                        "kind": "operator_overload",
                        "name": node["name"],
                        "operator": node["name"][8:],
                        "type": node.get("type", {}).get("qualType"),
                        **location,
                        **source_range,
                    })

        elif kind == "CXXOperatorCallExpr" and is_user_source(node):
            children = node.get("inner", [])
            callee_name = (
                find_callee_name(children[0]) if children else None
            )

            if callee_name and callee_name.startswith("operator"):
                operator = callee_name[8:]
                object_name = (
                    find_decl_name(children[1]) if len(children) > 1
                    else None
                )

                declarations.append({
                    "kind": "operator_call",
                    "name": callee_name,
                    "operator": operator,
                    "object_name": object_name,
                    **location,
                    **source_range,
                })

                if operator in {
                    "+=", "-=", "*=", "/=", "%=", "&=", "|=",
                    "^=", "<<=", ">>=",
                }:
                    declarations.append({
                        "kind": "compound_assignment",
                        "name": object_name,
                        "operator": operator,
                        **location,
                        **source_range,
                    })

        elif kind == "CXXMemberCallExpr":
            children = node.get("inner", [])
            member_expr = next(
                (
                    child for child in children
                    if isinstance(child, dict)
                    and child.get("kind") == "MemberExpr"
                ),
                None,
            )

            if member_expr:
                operation = member_expr.get("name")
                supported_operations = {
                    "push", "push_back", "emplace", "emplace_back",
                    "pop", "pop_back", "top", "front", "back",
                    "insert", "erase", "find", "count", "contains",
                    "clear", "empty", "size", "at", "begin", "end",
                }

                if operation in supported_operations:
                    base_children = member_expr.get("inner", [])

                    declarations.append({
                        "kind": "container_operation",
                        "name": operation,
                        "container_variable": (
                            find_decl_name(base_children[0])
                            if base_children else None
                        ),
                        **location,
                        **source_range,
                    })

        elif kind == "MemberExpr":
            declarations.append({
                "kind": "member_access",
                "name": node.get("name"),
                "is_arrow": node.get("isArrow", False),
                **location,
                **source_range,
            })

        elif kind == "BinaryOperator":
            children = node.get("inner", [])
            operator = node.get("opcode")
            target_name = find_decl_name(children[0]) if children else None

            declarations.append({
                "kind": "binary_operator",
                "operator": operator,
                **location,
                **source_range,
            })

            if operator == "=":
                declarations.append({
                    "kind": "assignment",
                    "name": target_name,
                    "operator": operator,
                    **location,
                    **source_range,
                })

        elif kind == "CompoundAssignOperator":
            children = node.get("inner", [])
            declarations.append({
                "kind": "compound_assignment",
                "name": find_decl_name(children[0]) if children else None,
                "operator": node.get("opcode"),
                **location,
                **source_range,
            })

        elif kind == "UnaryOperator":
            operator = node.get("opcode")
            children = node.get("inner", [])
            operand_name = find_decl_name(children[0]) if children else None

            declarations.append({
                "kind": "unary_operator",
                "operator": operator,
                **location,
                **source_range,
            })

            if operator in ("++", "--"):
                declarations.append({
                    "kind": "unary_update",
                    "name": operand_name,
                    "operator": operator,
                    "position": (
                        "postfix" if node.get("isPostfix") else "prefix"
                    ),
                    **location,
                    **source_range,
                })

            if operator == "&":
                declarations.append({
                    "kind": "address_of",
                    "name": operand_name,
                    **location,
                    **source_range,
                })
            elif operator == "*":
                declarations.append({
                    "kind": "dereference",
                    "name": operand_name,
                    **location,
                    **source_range,
                })

        elif kind == "ArraySubscriptExpr":
            children = node.get("inner", [])
            index_expression = None

            if len(children) > 1:
                index_range = get_source_range(children[1])
                start = index_range["start_offset"]
                end = index_range["end_exclusive"]

                if start is not None and end is not None:
                    index_expression = source_bytes[start:end].decode(
                        "utf-8", errors="replace"
                    )

            declarations.append({
                "kind": "array_access",
                "name": find_decl_name(children[0]) if children else None,
                "index": index_expression,
                **location,
                **source_range,
            })

        elif kind == "CallExpr":
            children = node.get("inner", [])
            callee_name = find_callee_name(children[0]) if children else None

            declarations.append({
                "kind": "function_call",
                "name": callee_name,
                **location,
                **source_range,
            })

        elif kind == "ReturnStmt":
            children = [
                child for child in node.get("inner", [])
                if isinstance(child, dict)
            ]

            expression = None
            expression_range = None

            if children:
                expression_range = get_source_range(children[0])
                start = expression_range["start_offset"]
                end = expression_range["end_exclusive"]

                if start is not None and end is not None:
                    expression = source_bytes[start:end].decode(
                        "utf-8", errors="replace"
                    )

            declarations.append({
                "kind": "return_statement",
                "expression": expression,
                "has_value": bool(children),
                **location,
                **source_range,
                **({
                    f"expression_{key}": value
                    for key, value in expression_range.items()
                } if expression_range else {}),
            })

        elif kind == "IfStmt":
            children = [
                child for child in node.get("inner", [])
                if isinstance(child, dict)
            ]

            def prefixed_range(child, prefix):
                if child is None:
                    return {
                        f"{prefix}_{key}": None
                        for key in (
                            "start_offset",
                            "end_offset",
                            "end_token_length",
                            "end_exclusive",
                        )
                    }

                return {
                    f"{prefix}_{key}": value
                    for key, value in get_source_range(child).items()
                }

            declarations.append({
                "kind": "IfStmt",
                "has_else": node.get("hasElse", False),
                **prefixed_range(
                    children[0] if len(children) > 0 else None,
                    "condition",
                ),
                **prefixed_range(
                    children[1] if len(children) > 1 else None,
                    "then",
                ),
                **prefixed_range(
                    children[2] if len(children) > 2 else None,
                    "else",
                ),
                **location,
                **source_range,
            })

        elif kind in ("ForStmt", "WhileStmt", "DoStmt"):
            children = node.get("inner", [])

            if kind == "ForStmt":
                condition_index = 2
                body_index = 4
                loop_type = "for"
            elif kind == "WhileStmt":
                condition_index = 0
                body_index = 1
                loop_type = "while"
            else:
                condition_index = 1
                body_index = 0
                loop_type = "do_while"

            condition_node = (
                children[condition_index]
                if len(children) > condition_index
                and isinstance(children[condition_index], dict)
                and children[condition_index].get("kind")
                else None
            )

            body_node = (
                children[body_index]
                if len(children) > body_index
                and isinstance(children[body_index], dict)
                else None
            )

            def loop_range(child, prefix):
                keys = (
                    "start_offset",
                    "end_offset",
                    "end_token_length",
                    "end_exclusive",
                )

                if child is None:
                    return {
                        f"{prefix}_{key}": None
                        for key in keys
                    }

                return {
                    f"{prefix}_{key}": value
                    for key, value in get_source_range(child).items()
                }

            declarations.append({
                "kind": kind,
                "loop_type": loop_type,
                **loop_range(condition_node, "condition"),
                **loop_range(body_node, "body"),
                **location,
                **source_range,
            })

        elif kind in ("SwitchStmt", "CaseStmt", "DefaultStmt"):
            declarations.append({
                "kind": kind,
                "has_else": False,
                **location,
                **source_range,
            })

        elif kind in (
            "CXXTryStmt", "CXXCatchStmt", "CXXThrowExpr"
        ) and is_user_source(node):

            if kind == "CXXTryStmt":
                declarations.append({
                    "kind": "try_block",
                    **location,
                    **source_range,
                })

            elif kind == "CXXCatchStmt":
                exception_variable = next(
                    (
                        child for child in node.get("inner", [])
                        if isinstance(child, dict)
                        and child.get("kind") == "VarDecl"
                    ),
                    None,
                )

                declarations.append({
                    "kind": "catch_handler",
                    "exception_name": (
                        exception_variable.get("name")
                        if exception_variable else None
                    ),
                    "exception_type": (
                        exception_variable.get("type", {}).get("qualType")
                        if exception_variable else None
                    ),
                    **location,
                    **source_range,
                })

            elif kind == "CXXThrowExpr":
                start = source_range["start_offset"]
                end = source_range["end_exclusive"]

                throw_expression = None
                if start is not None and end is not None:
                    throw_expression = source_bytes[start:end].decode(
                        "utf-8", errors="replace"
                    )

                declarations.append({
                    "kind": "throw_expression",
                    "expression": throw_expression,
                    **location,
                    **source_range,
                })

        for child in node.get("inner", []):
            walk(child)

    records = find_user_records(ast)
    record_names = {record["name"] for record in records}

    walk(ast)

    for record in records:
        tag = record.get("tagUsed")

        record_kind = {
            "struct": "struct_definition",
            "class": "class_definition",
            "union": "union_definition",
        }.get(tag, "record_definition")

        declarations.append({
            "kind": record_kind,
            "name": record["name"],
            **get_location(record),
            **get_source_range(record),
        })

    functions = find_user_functions(ast)

    for function in functions:
        body = next(
            (
                child for child in function.get("inner", [])
                if isinstance(child, dict)
                and child.get("kind") == "CompoundStmt"
            ),
            None,
        )

        body_range = get_source_range(body) if body else {}
        parameters = [
            {
                "name": child.get("name"),
                "type": child.get("type", {}).get("qualType", ""),
            }
            for child in function.get("inner", [])
            if isinstance(child, dict)
            and child.get("kind") == "ParmVarDecl"
        ]

        declarations.append({
            "kind": "function",
            "name": function.get("name"),
            "return_type": function.get("type", {}).get("qualType"),
            "parameters": parameters,
            "body_start_offset": body_range.get("start_offset"),
            "body_end_exclusive": body_range.get("end_exclusive"),
            **get_location(function),
            **get_source_range(function),
        })

    template_kind_map = {
        "FunctionTemplateDecl": "function_template",
        "ClassTemplateDecl": "class_template",
        "TemplateTypeParmDecl": "template_parameter",
        "ClassTemplateSpecializationDecl": "class_template_specialization",
    }

    for template_node in find_user_templates(ast):
        kind = template_node.get("kind")

        declarations.append({
            "kind": template_kind_map[kind],
            "name": template_node.get("name"),
            "type": template_node.get("type", {}).get("qualType"),
            "depth": template_node.get("depth"),
            "index": template_node.get("index"),
            "is_parameter_pack": template_node.get("isParameterPack", False),
            **get_location(template_node),
            **get_source_range(template_node),
        })

    for lambda_node in find_user_lambdas(ast):
        lambda_location = get_location(lambda_node)
        lambda_range = get_source_range(lambda_node)

        declarations.append({
            "kind": "lambda_expression",
            "name": None,
            **lambda_location,
            **lambda_range,
        })

        record = next(
            (
                child for child in lambda_node.get("inner", [])
                if isinstance(child, dict)
                and child.get("kind") == "CXXRecordDecl"
            ),
            None,
        )

        if record:
            for member in record.get("inner", []):
                if not isinstance(member, dict) or member.get("kind") != "FieldDecl":
                    continue

                capture_type = member.get("type", {}).get("qualType", "")

                declarations.append({
                    "kind": "lambda_capture",
                    "type": capture_type,
                    "capture_mode": (
                        "reference" if "&" in capture_type else "value"
                    ),
                    **lambda_location,
                })

        for child in lambda_node.get("inner", []):
            if isinstance(child, dict) and child.get("kind") == "CXXRecordDecl":
                for member in child.get("inner", []):
                    if isinstance(member, dict) and member.get("kind") == "CXXMethodDecl":
                        if member.get("name") == "operator()":
                            for parameter in member.get("inner", []):
                                if isinstance(parameter, dict) and parameter.get("kind") == "ParmVarDecl":
                                    declarations.append({
                                        "kind": "lambda_parameter",
                                        "name": parameter.get("name"),
                                        "type": parameter.get("type", {}).get("qualType"),
                                        **get_location(parameter),
                                        **get_source_range(parameter),
                                    })

    declarations.extend(find_preprocessor_directives(source_bytes))

    return declarations
