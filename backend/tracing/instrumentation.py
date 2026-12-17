import json
import tempfile
from pathlib import Path

from .ast_parser import parse_cpp_ast


def build_runtime_header(trace_path):
    trace_path_literal = json.dumps(trace_path)

    header = r'''
#include <fstream>

namespace algoscope_runtime {
    inline void emit_int(const char* name, long long value, int line) {
        std::ofstream trace(__TRACE_PATH__, std::ios::app);

        if (trace) {
            trace << "{\"event\":\"variable_update\","
                  << "\"name\":\"" << name << "\","
                  << "\"value\":" << value << ","
                  << "\"line\":" << line << ","
                  << "\"type\":\"int\"}"
                  << '\n';
        }
    }

    inline bool record_condition(bool result, int line, bool has_else) {
        std::ofstream trace(__TRACE_PATH__, std::ios::app);

        if (trace) {
            trace << "{\"event\":\"branch\",\"branch\":\""
                  << (result ? "if" : (has_else ? "else" : "none"))
                  << "\",\"result\":"
                  << (result ? "true" : "false")
                  << ",\"line\":" << line << "}\n";
        }

        return result;
    }
}

#line 1 "algoscope_user.cpp"
'''

    return header.replace("__TRACE_PATH__", trace_path_literal)


def is_supported_int(type_name):
    normalized = " ".join(type_name.replace("const", "").split())
    return normalized in {"int", "signed int"}


def is_simple_statement(source_bytes, start_offset):
    boundaries = [
        source_bytes.rfind(b"{", 0, start_offset),
        source_bytes.rfind(b"}", 0, start_offset),
        source_bytes.rfind(b";", 0, start_offset),
    ]

    previous_boundary = max(boundaries)
    prefix = source_bytes[previous_boundary + 1:start_offset]

    return not prefix.strip()


def find_statement_end(source_bytes, end_exclusive):
    position = end_exclusive

    while position < len(source_bytes) and source_bytes[position] in b" \t\r\n":
        position += 1

    if position < len(source_bytes) and source_bytes[position:position + 1] == b";":
        return position + 1

    return None


def instrument_cpp_source(
    source,
    trace_path="/tmp/algoscope_trace.jsonl",
):
    source_bytes = source.encode("utf-8")

    with tempfile.TemporaryDirectory(prefix="algoscope_ast_") as directory:
        cpp_file = Path(directory) / "main.cpp"
        cpp_file.write_bytes(source_bytes)
        records = parse_cpp_ast(cpp_file)

    supported_variables = {
        record["name"]: record
        for record in records
        if record.get("kind") == "variable"
        and record.get("name")
        and is_supported_int(record.get("type", ""))
    }

    edits = {}

    def add_hook(position, hook):
        edits.setdefault(position, []).append(hook.encode("utf-8"))

    def add_variable_hook(position, name, line):
        hook = (
            f'\nalgoscope_runtime::emit_int("{name}", {name}, {line});\n'
        )
        add_hook(position, hook)

    declaration_statements = [
        record for record in records
        if record.get("kind") == "declaration_statement"
    ]

    for statement in declaration_statements:
        start = statement.get("start_offset")
        end = statement.get("end_exclusive")

        if start is None or end is None:
            continue

        if not is_simple_statement(source_bytes, start):
            continue

        for name, variable in supported_variables.items():
            variable_start = variable.get("start_offset")
            variable_end = variable.get("end_exclusive")

            if (
                variable.get("initialized")
                and variable_start is not None
                and variable_end is not None
                and start <= variable_start
                and variable_end <= end
            ):
                add_variable_hook(
                    end, name, statement.get("line", 0)
                )

    # Record the actual result of each supported if condition.
    for record in records:
        if record.get("kind") != "IfStmt":
            continue

        start = record.get("condition_start_offset")
        end = record.get("condition_end_exclusive")

        if (
            start is None
            or end is None
            or not (0 <= start < end <= len(source_bytes))
        ):
            continue

        line = record.get("line", 0)
        has_else = record.get("has_else", False)

        add_hook(
            start,
            "algoscope_runtime::record_condition(("
        )

        add_hook(
            end,
            f"), {line}, {'true' if has_else else 'false'})"
        )

    update_kinds = {
        "assignment",
        "compound_assignment",
        "unary_update",
    }

    for record in records:
        if record.get("kind") not in update_kinds:
            continue

        name = record.get("name")
        start = record.get("start_offset")
        end = record.get("end_exclusive")

        if name not in supported_variables or start is None or end is None:
            continue

        if not is_simple_statement(source_bytes, start):
            continue

        statement_end = find_statement_end(source_bytes, end)

        if statement_end is not None:
            add_variable_hook(
                statement_end, name, record.get("line", 0)
            )

    instrumented = source_bytes

    for position in sorted(edits, reverse=True):
        instrumented = (
            instrumented[:position]
            + b"".join(edits[position])
            + instrumented[position:]
        )

    return build_runtime_header(trace_path) + instrumented.decode("utf-8")
