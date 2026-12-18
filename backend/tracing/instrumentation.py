import json
import re
import tempfile
from pathlib import Path

from .ast_parser import parse_cpp_ast


def build_runtime_header(trace_path):
    trace_path_literal = json.dumps(trace_path)

    header = r'''
#include <cstddef>
#include <fstream>
#include <map>
#include <stack>
#include <queue>
#include <set>
#include <string>
#include <vector>
#include <utility>
#include <initializer_list>

namespace algoscope_runtime {
    inline bool record_loop_condition(
        bool result,
        int line,
        int loop_id,
        const char* loop_type
    ) {
        static std::map<int, int> iterations;
        int iteration = ++iterations[loop_id];

        std::ofstream trace(__TRACE_PATH__, std::ios::app);

        if (trace) {
            trace << "{\"event\":\"loop_condition\","
                  << "\"loop_type\":\"" << loop_type << "\","
                  << "\"loop_id\":" << loop_id << ","
                  << "\"iteration\":" << iteration << ","
                  << "\"result\":"
                  << (result ? "true" : "false")
                  << ",\"line\":" << line << "}"
                  << '\n';
        }

        return result;
    }

    inline std::vector<int>& active_frames() {
        static thread_local std::vector<int> frames;
        return frames;
    }

    inline int& next_frame_id() {
        static thread_local int next_id = 0;
        return next_id;
    }

    inline int current_frame_id() {
        const auto& frames = active_frames();
        return frames.empty() ? 0 : frames.back();
    }

    inline void emit_int(const char* name, long long value, int line) {
        std::ofstream trace(__TRACE_PATH__, std::ios::app);

        if (trace) {
            trace << "{\"event\":\"variable_update\","
                  << "\"name\":\"" << name << "\","
                  << "\"value\":" << value << ","
                  << "\"line\":" << line << ","
                  << "\"frame_id\":" << current_frame_id() << ","
                  << "\"type\":\"int\"}"
                  << '\n';
        }
    }

    inline void write_json_string(
        std::ofstream& trace,
        const std::string& value
    ) {
        static const char hex[] = "0123456789abcdef";
        trace << '"';

        for (unsigned char ch : value) {
            switch (ch) {
                case '"': trace << "\\\""; break;
                case '\\': trace << "\\\\"; break;
                case '\b': trace << "\\b"; break;
                case '\f': trace << "\\f"; break;
                case '\n': trace << "\\n"; break;
                case '\r': trace << "\\r"; break;
                case '\t': trace << "\\t"; break;
                default:
                    if (ch < 0x20) {
                        trace << "\\u00"
                              << hex[(ch >> 4) & 0x0f]
                              << hex[ch & 0x0f];
                    } else {
                        trace << static_cast<char>(ch);
                    }
            }
        }

        trace << '"';
    }

    class FrameGuard {
    public:
        FrameGuard(
            const char* function,
            int line,
            std::initializer_list<std::pair<const char*, long long>> args = {}
        )
            : id_(++next_frame_id()),
              function_(function),
              line_(line) {

            active_frames().push_back(id_);

            std::ofstream trace(__TRACE_PATH__, std::ios::app);
            if (!trace) return;

            trace << "{\"event\":\"function_enter\","
                  << "\"frame_id\":" << id_
                  << ",\"function\":";
            write_json_string(trace, function_);

            trace << ",\"args\":{";

            bool first = true;
            for (const auto& arg : args) {
                if (!first) trace << ",";
                first = false;
                write_json_string(trace, arg.first);
                trace << ":" << arg.second;
            }

            trace << "},\"line\":" << line_ << "}\n";
        }

        FrameGuard(const FrameGuard&) = delete;
        FrameGuard& operator=(const FrameGuard&) = delete;

        ~FrameGuard() {
            {
                std::ofstream trace(__TRACE_PATH__, std::ios::app);
                if (trace) {
                    trace << "{\"event\":\"function_exit\","
                          << "\"frame_id\":" << id_
                          << ",\"function\":";
                    write_json_string(trace, function_);
                    trace << ",\"line\":" << line_ << "}\n";
                }
            }

            auto& frames = active_frames();
            if (!frames.empty() && frames.back() == id_) {
                frames.pop_back();
            }
        }

    private:
        int id_;
        std::string function_;
        int line_;
    };

    inline int record_return(int value, int line) {
        std::ofstream trace(__TRACE_PATH__, std::ios::app);

        if (trace) {
            trace << "{\"event\":\"return_value\","
                  << "\"frame_id\":" << current_frame_id()
                  << ",\"value\":" << value
                  << ",\"line\":" << line << "}\n";
        }

        return value;
    }

    inline void emit_string(
        const char* name,
        const std::string& value,
        int line
    ) {
        std::ofstream trace(__TRACE_PATH__, std::ios::app);
        if (!trace) return;

        trace << "{\"event\":\"variable_update\",\"name\":";
        write_json_string(trace, name);
        trace << ",\"value\":";
        write_json_string(trace, value);
        trace << ",\"line\":" << line
              << ",\"type\":\"string\"}" << '\n';
    }

    template <std::size_t N>
    inline void emit_char_array(
        const char* name,
        const char (&values)[N],
        int line
    ) {
        std::string value;
        for (std::size_t i = 0; i < N && values[i] != '\0'; ++i) {
            value += values[i];
        }
        emit_string(name, value, line);
    }

    template <std::size_t N>
    inline void emit_int_array(
        const char* name,
        const int (&values)[N],
        int line,
        int changed_index = -1
    ) {
        std::ofstream trace(__TRACE_PATH__, std::ios::app);

        if (trace) {
            trace << "{\"event\":\"array_update\","
                  << "\"name\":\"" << name << "\","
                  << "\"values\":[";

            for (std::size_t i = 0; i < N; ++i) {
                if (i > 0) {
                    trace << ",";
                }
                trace << values[i];
            }

            trace << "],\"line\":" << line
                  << ",\"changed_index\":" << changed_index
                  << "}" << '\n';
        }
    }

    template <std::size_t Rows, std::size_t Cols>
    inline void emit_int_matrix(
        const char* name,
        const int (&values)[Rows][Cols],
        int line,
        const char* operation,
        int changed_row = -1,
        int changed_col = -1
    ) {
        std::ofstream trace(__TRACE_PATH__, std::ios::app);
        if (trace) {
            trace << "{\"event\":\"matrix_update\","
                  << "\"name\":\"" << name << "\","
                  << "\"rows\":" << Rows << ","
                  << "\"cols\":" << Cols << ","
                  << "\"values\":[";
            for (std::size_t row = 0; row < Rows; ++row) {
                if (row > 0) trace << ",";
                trace << "[";
                for (std::size_t col = 0; col < Cols; ++col) {
                    if (col > 0) trace << ",";
                    trace << values[row][col];
                }
                trace << "]";
            }
            trace << "],\"changed_row\":" << changed_row
                  << ",\"changed_col\":" << changed_col
                  << ",\"line\":" << line
                  << ",\"operation\":\"" << operation << "\"}"
                  << '\n';
        }
    }

    inline void emit_int_stack(
        const char* name,
        const std::stack<int>& values,
        int line,
        const char* operation
    ) {
        std::stack<int> snapshot = values;
        std::ofstream trace(__TRACE_PATH__, std::ios::app);

        if (trace) {
            trace << "{\"event\":\"stack_update\","
                  << "\"name\":\"" << name << "\","
                  << "\"values\":[";

            bool first = true;
            while (!snapshot.empty()) {
                if (!first) {
                    trace << ",";
                }
                trace << snapshot.top();
                snapshot.pop();
                first = false;
            }

            trace << "],\"line\":" << line
                  << ",\"operation\":\"" << operation << "\"}"
                  << '\n';
        }
    }

    inline void emit_int_queue(
        const char* name,
        const std::queue<int>& values,
        int line,
        const char* operation
    ) {
        std::queue<int> snapshot = values;
        std::ofstream trace(__TRACE_PATH__, std::ios::app);

        if (trace) {
            trace << "{\"event\":\"queue_update\","
                  << "\"name\":\"" << name << "\","
                  << "\"values\":[";

            bool first = true;
            while (!snapshot.empty()) {
                if (!first) {
                    trace << ",";
                }
                trace << snapshot.front();
                snapshot.pop();
                first = false;
            }

            trace << "],\"line\":" << line
                  << ",\"operation\":\"" << operation << "\"}"
                  << '\n';
        }
    }

    inline void emit_int_priority_queue(
        const char* name,
        const std::priority_queue<int>& values,
        int line,
        const char* operation
    ) {
        std::priority_queue<int> snapshot = values;
        std::ofstream trace(__TRACE_PATH__, std::ios::app);

        if (trace) {
            trace << "{\"event\":\"priority_queue_update\","
                  << "\"name\":\"" << name << "\","
                  << "\"values\":[";

            bool first = true;
            while (!snapshot.empty()) {
                if (!first) trace << ",";
                trace << snapshot.top();
                snapshot.pop();
                first = false;
            }

            trace << "],\"top\":";
            if (values.empty()) trace << "null";
            else trace << values.top();

            trace << ",\"line\":" << line
                  << ",\"operation\":\"" << operation << "\"}"
                  << '\n';
        }
    }

    inline void emit_int_vector(
        const char* name,
        const std::vector<int>& values,
        int line,
        const char* operation
    ) {
        std::ofstream trace(__TRACE_PATH__, std::ios::app);

        if (trace) {
            trace << "{\"event\":\"vector_update\","
                  << "\"name\":\"" << name << "\","
                  << "\"values\":[";

            for (std::size_t i = 0; i < values.size(); ++i) {
                if (i > 0) {
                    trace << ",";
                }
                trace << values[i];
            }

            trace << "],\"line\":" << line
                  << ",\"operation\":\"" << operation << "\"}"
                  << '\n';
        }
    }


    inline void emit_int_graph(
        const char* name,
        const std::vector<std::vector<int>>& adjacency,
        int line,
        const char* operation
    ) {
        std::ofstream trace(__TRACE_PATH__, std::ios::app);
        if (!trace) return;

        trace << "{\"event\":\"graph_update\",\"name\":";
        write_json_string(trace, name);
        trace << ",\"vertices\":" << adjacency.size()
              << ",\"adjacency\":[";

        for (std::size_t vertex = 0; vertex < adjacency.size(); ++vertex) {
            if (vertex > 0) trace << ",";
            trace << "[";
            for (std::size_t edge = 0; edge < adjacency[vertex].size(); ++edge) {
                if (edge > 0) trace << ",";
                trace << adjacency[vertex][edge];
            }
            trace << "]";
        }

        trace << "],\"line\":" << line << ",\"operation\":";
        write_json_string(trace, operation);
        trace << "}\n";
    }


    inline void emit_int_map(
        const char* name,
        const std::map<int, int>& values,
        int line,
        const char* operation
    ) {
        std::ofstream trace(__TRACE_PATH__, std::ios::app);
        if (!trace) return;

        trace << "{\"event\":\"map_update\",\"name\":";
        write_json_string(trace, name);
        trace << ",\"entries\":[";

        bool first = true;
        for (const auto& entry : values) {
            if (!first) trace << ",";
            trace << "{\"key\":" << entry.first
                  << ",\"value\":" << entry.second << "}";
            first = false;
        }

        trace << "],\"line\":" << line << ",\"operation\":";
        write_json_string(trace, operation);
        trace << "}\n";
    }

    inline void emit_int_set(
        const char* name,
        const std::set<int>& values,
        int line,
        const char* operation
    ) {
        std::ofstream trace(__TRACE_PATH__, std::ios::app);
        if (!trace) return;

        trace << "{\"event\":\"set_update\",\"name\":";
        write_json_string(trace, name);
        trace << ",\"values\":[";

        bool first = true;
        for (int value : values) {
            if (!first) trace << ",";
            trace << value;
            first = false;
        }

        trace << "],\"line\":" << line << ",\"operation\":";
        write_json_string(trace, operation);
        trace << "}\n";
    }

    template <typename NodeType>
    inline void emit_linked_list(
        const char* name,
        NodeType* head,
        int line,
        const char* operation
    ) {
        std::vector<NodeType*> nodes;
        NodeType* current = head;
        bool has_cycle = false;

        while (current != nullptr) {
            bool seen = false;

            for (NodeType* existing : nodes) {
                if (existing == current) {
                    seen = true;
                    break;
                }
            }

            if (seen) {
                has_cycle = true;
                break;
            }

            nodes.push_back(current);
            current = current->next;
        }

        std::ofstream trace(__TRACE_PATH__, std::ios::app);

        if (trace) {
            trace << "{\"event\":\"linked_list_update\","
                  << "\"name\":\"" << name << "\","
                  << "\"head\":";

            if (nodes.empty()) {
                trace << "null";
            } else {
                trace << "0";
            }

            trace << ",\"nodes\":[";

            for (std::size_t i = 0; i < nodes.size(); ++i) {
                if (i > 0) {
                    trace << ",";
                }

                trace << "{\"id\":" << i
                      << ",\"value\":" << nodes[i]->data
                      << ",\"next\":";

                NodeType* next_node = nodes[i]->next;
                bool found = false;

                for (std::size_t j = 0; j < nodes.size(); ++j) {
                    if (nodes[j] == next_node) {
                        trace << j;
                        found = true;
                        break;
                    }
                }

                if (!found) {
                    trace << "null";
                }

                trace << "}";
            }

            trace << "],\"has_cycle\":"
                  << (has_cycle ? "true" : "false")
                  << ",\"line\":" << line
                  << ",\"operation\":\"" << operation << "\"}"
                  << '\n';
        }
    }


    template <typename NodeType>
    inline void emit_binary_tree(
        const char* name,
        NodeType* root,
        int line,
        const char* operation
    ) {
        static std::map<const void*, int> stable_ids;
        static int next_id = 0;

        std::vector<NodeType*> nodes;
        std::map<NodeType*, int> local_ids;

        if (root != nullptr) {
            nodes.push_back(root);
            local_ids[root] = 0;
        }

        for (std::size_t i = 0; i < nodes.size(); ++i) {
            NodeType* current = nodes[i];

            NodeType* children[] = {
                current->left,
                current->right
            };

            for (NodeType* child : children) {
                if (child == nullptr || local_ids.count(child)) {
                    continue;
                }

                local_ids[child] = static_cast<int>(nodes.size());
                nodes.push_back(child);
            }
        }

        for (NodeType* node : nodes) {
            if (!stable_ids.count(node)) {
                stable_ids[node] = next_id++;
            }
        }

        std::ofstream trace(__TRACE_PATH__, std::ios::app);
        if (!trace) return;

        trace << "{\"event\":\"tree_update\",\"name\":";
        write_json_string(trace, name);
        trace << ",\"root\":";

        if (root == nullptr) {
            trace << "null";
        } else {
            trace << stable_ids[root];
        }

        trace << ",\"nodes\":[";

        for (std::size_t i = 0; i < nodes.size(); ++i) {
            if (i > 0) trace << ",";

            NodeType* node = nodes[i];

            trace << "{\"id\":" << stable_ids[node]
                  << ",\"value\":" << node->data
                  << ",\"left\":";

            if (node->left == nullptr || !local_ids.count(node->left)) {
                trace << "null";
            } else {
                trace << stable_ids[node->left];
            }

            trace << ",\"right\":";

            if (node->right == nullptr || !local_ids.count(node->right)) {
                trace << "null";
            } else {
                trace << stable_ids[node->right];
            }

            trace << "}";
        }

        trace << "],\"line\":" << line << ",\"operation\":";
        write_json_string(trace, operation);
        trace << "}\n";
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


def is_supported_int_array(type_name):
    normalized = " ".join(type_name.replace("const", "").split())
    return re.fullmatch(r"(?:signed )?int\[\d+\]", normalized) is not None


def is_supported_int_matrix(type_name):
    normalized = " ".join(type_name.replace("const", "").split())
    return re.fullmatch(
        r"(?:signed )?int\[\d+\]\[\d+\]",
        normalized,
    ) is not None


def is_supported_int_vector(type_name):
    normalized = " ".join(type_name.split())
    return re.fullmatch(
        r"(?:std::)?vector\s*<\s*int\s*>",
        normalized,
    ) is not None


def is_supported_int_graph(type_name):
    normalized = " ".join(type_name.split())
    return re.fullmatch(
        r"(?:std::)?vector\s*<\s*(?:std::)?vector\s*<\s*int\s*>\s*>",
        normalized,
    ) is not None


def is_supported_int_stack(type_name):
    normalized = " ".join(type_name.split())
    return re.fullmatch(
        r"(?:class\s+)?(?:std::)?stack\s*<\s*int\s*>",
        normalized,
    ) is not None


def is_supported_int_queue(type_name):
    normalized = " ".join(type_name.split())
    return re.fullmatch(
        r"(?:class\s+)?(?:std::)?queue\s*<\s*int\s*>",
        normalized,
    ) is not None


def is_supported_int_priority_queue(type_name):
    normalized = " ".join(type_name.split())
    return re.fullmatch(
        r"(?:class\s+)?(?:std::)?priority_queue\s*<\s*int\s*>",
        normalized,
    ) is not None


def is_supported_int_map(type_name):
    normalized = " ".join(type_name.split())
    return re.fullmatch(
        r"(?:class\s+)?(?:std::)?map\s*<\s*int\s*,\s*int\s*>",
        normalized,
    ) is not None


def is_supported_int_set(type_name):
    normalized = " ".join(type_name.split())
    return re.fullmatch(
        r"(?:class\s+)?(?:std::)?set\s*<\s*int\s*>",
        normalized,
    ) is not None



def is_supported_string(type_name):
    normalized = " ".join(type_name.split())
    return re.fullmatch(r"(?:class\s+)?(?:std::)?string", normalized) is not None


def is_supported_char_array(type_name):
    normalized = " ".join(type_name.split())
    return re.fullmatch(r"char\s*\[\s*\d+\s*\]", normalized) is not None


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

    supported_arrays = {
        record["name"]: record
        for record in records
        if record.get("kind") == "variable"
        and record.get("name")
        and record.get("initialized")
        and is_supported_int_array(record.get("type", ""))
    }

    supported_matrices = {
        record["name"]: record
        for record in records
        if record.get("kind") == "variable"
        and record.get("name")
        and record.get("initialized")
        and is_supported_int_matrix(record.get("type", ""))
    }

    supported_vectors = {
        record["name"]: record
        for record in records
        if record.get("kind") == "variable"
        and record.get("name")
        and record.get("initialized")
        and is_supported_int_vector(record.get("type", ""))
    }

    supported_graphs = {
        record["name"]: record
        for record in records
        if record.get("kind") == "variable"
        and record.get("name")
        and record.get("initialized")
        and is_supported_int_graph(record.get("type", ""))
    }

    supported_stacks = {
        record["name"]: record
        for record in records
        if record.get("kind") == "variable"
        and record.get("name")
        and is_supported_int_stack(record.get("type", ""))
    }

    supported_queues = {
        record["name"]: record
        for record in records
        if record.get("kind") == "variable"
        and record.get("name")
        and is_supported_int_queue(record.get("type", ""))
    }


    supported_priority_queues = {
        record["name"]: record
        for record in records
        if record.get("kind") == "variable"
        and record.get("name")
        and is_supported_int_priority_queue(record.get("type", ""))
    }

    supported_maps = {
        record["name"]: record
        for record in records
        if record.get("kind") == "variable"
        and record.get("name")
        and is_supported_int_map(record.get("type", ""))
    }

    supported_sets = {
        record["name"]: record
        for record in records
        if record.get("kind") == "variable"
        and record.get("name")
        and is_supported_int_set(record.get("type", ""))
    }

    supported_strings = {
        record["name"]: record
        for record in records
        if record.get("kind") == "variable"
        and record.get("name")
        and is_supported_string(record.get("type", ""))
    }

    supported_char_arrays = {
        record["name"]: record
        for record in records
        if record.get("kind") == "variable"
        and record.get("name")
        and is_supported_char_array(record.get("type", ""))
    }

    linked_node_types = set()

    for match in re.finditer(
        r"\bstruct\s+([A-Za-z_]\w*)\s*\{([^{}]*)\}",
        source,
        re.DOTALL,
    ):
        node_type, body = match.groups()

        has_data = re.search(r"\bint\s+data\s*;", body)
        has_next = re.search(
            rf"\b{re.escape(node_type)}\s*\*\s*next\s*;",
            body,
        )

        if has_data and has_next:
            linked_node_types.add(node_type)

    supported_linked_lists = {
        record["name"]: record
        for record in records
        if record.get("kind") == "variable"
        and record.get("name")
        and any(
            re.fullmatch(
                rf"(?:struct\s+)?{re.escape(node_type)}\s*\*",
                " ".join(record.get("type", "").split()),
            )
            for node_type in linked_node_types
        )
    }

    binary_tree_node_types = set()

    for match in re.finditer(
        r"\bstruct\s+([A-Za-z_]\w*)\s*\{([^{}]*)\}",
        source,
        re.DOTALL,
    ):
        node_type, body = match.groups()

        has_data = re.search(r"\bint\s+data\s*;", body)
        has_left = re.search(
            rf"\b{re.escape(node_type)}\s*\*\s*left\s*;",
            body,
        )
        has_right = re.search(
            rf"\b{re.escape(node_type)}\s*\*\s*right\s*;",
            body,
        )

        if has_data and has_left and has_right:
            binary_tree_node_types.add(node_type)

    supported_binary_trees = {
        record["name"]: record
        for record in records
        if record.get("kind") == "variable"
        and record.get("name")
        and any(
            re.fullmatch(
                rf"(?:struct\s+)?{re.escape(node_type)}\s*\*",
                " ".join(record.get("type", "").split()),
            )
            for node_type in binary_tree_node_types
        )
    }

    edits = {}

    def add_hook(position, hook):
        edits.setdefault(position, []).append(hook.encode("utf-8"))

    def add_variable_hook(position, name, line):
        hook = (
            f'\nalgoscope_runtime::emit_int("{name}", {name}, {line});\n'
        )
        add_hook(position, hook)

    def add_string_hook(position, name, line):
        hook = (
            f'\nalgoscope_runtime::emit_string("{name}", {name}, {line});\n'
        )
        add_hook(position, hook)

    def add_char_array_hook(position, name, line):
        hook = (
            f'\nalgoscope_runtime::emit_char_array("{name}", {name}, {line});\n'
        )
        add_hook(position, hook)

    def add_array_hook(position, name, line, changed_index=-1):
        hook = (
            f'\nalgoscope_runtime::emit_int_array('
            f'"{name}", {name}, {line}, {changed_index});\n'
        )
        add_hook(position, hook)

    def add_matrix_hook(
        position, name, line, operation="initialize",
        changed_row=-1, changed_col=-1
    ):
        hook = (
            f'\nalgoscope_runtime::emit_int_matrix('
            f'"{name}", {name}, {line}, "{operation}", '
            f'{changed_row}, {changed_col});\n'
        )
        add_hook(position, hook)

    def add_vector_hook(position, name, line, operation):
        hook = (
            f'\nalgoscope_runtime::emit_int_vector('
            f'"{name}", {name}, {line}, "{operation}");\n'
        )
        add_hook(position, hook)

    def add_graph_hook(position, name, line, operation):
        hook = (
            f'\nalgoscope_runtime::emit_int_graph('
            f'"{name}", {name}, {line}, "{operation}");\n'
        )
        add_hook(position, hook)

    def add_stack_hook(position, name, line, operation):
        hook = (
            f'\nalgoscope_runtime::emit_int_stack('
            f'"{name}", {name}, {line}, "{operation}");\n'
        )
        add_hook(position, hook)

    def add_queue_hook(position, name, line, operation):
        hook = (
            f'\nalgoscope_runtime::emit_int_queue('
            f'"{name}", {name}, {line}, "{operation}");\n'
        )
        add_hook(position, hook)

    def add_priority_queue_hook(position, name, line, operation):
        hook = (
            f'\nalgoscope_runtime::emit_int_priority_queue('
            f'"{name}", {name}, {line}, "{operation}");\n'
        )
        add_hook(position, hook)

    def add_map_hook(position, name, line, operation):
        hook = (
            f'\nalgoscope_runtime::emit_int_map('
            f'"{name}", {name}, {line}, "{operation}");\n'
        )
        add_hook(position, hook)

    def add_set_hook(position, name, line, operation):
        hook = (
            f'\nalgoscope_runtime::emit_int_set('
            f'"{name}", {name}, {line}, "{operation}");\n'
        )
        add_hook(position, hook)

    def add_linked_list_hook(position, name, line, operation):
        hook = (
            f'\nalgoscope_runtime::emit_linked_list('
            f'"{name}", {name}, {line}, "{operation}");\n'
        )
        add_hook(position, hook)

    def add_tree_hook(position, name, line, operation):
        hook = (
            f'\nalgoscope_runtime::emit_binary_tree('
            f'"{name}", {name}, {line}, "{operation}");\n'
        )
        add_hook(position, hook)


    # Instrument supported user-defined integer functions.
    function_records = [
        record for record in records
        if record.get("kind") == "function"
    ]

    supported_functions = []

    for function in function_records:
        return_type = " ".join(
            function.get("return_type", "").split()
        )
        match = re.fullmatch(r"(?:signed\s+)?int\s*\((.*)\)", return_type)

        if not match:
            continue

        parameters = function.get("parameters", [])

        if any(
            not is_supported_int(parameter.get("type", ""))
            or not parameter.get("name")
            or not re.fullmatch(r"[A-Za-z_]\w*", parameter["name"])
            for parameter in parameters
        ):
            continue

        body_start = function.get("body_start_offset")
        body_end = function.get("body_end_exclusive")

        if (
            body_start is None
            or body_end is None
            or body_start >= len(source_bytes)
            or source_bytes[body_start:body_start + 1] != b"{"
        ):
            continue

        supported_functions.append(function)

    for index, function in enumerate(supported_functions):
        parameters = function.get("parameters", [])

        arguments = ", ".join(
            f'{{"{parameter["name"]}", '
            f'static_cast<long long>({parameter["name"]})}}'
            for parameter in parameters
        )

        guard_args = "{" + arguments + "}" if arguments else "{}"

        function_name = function["name"]
        line = function.get("line", 0)
        body_start = function["body_start_offset"]

        hook = (
            f'\nalgoscope_runtime::FrameGuard '
            f'algoscope_frame_guard_{index}('
            f'"{function_name}", {line}, {guard_args});\n'
        )

        add_hook(body_start + 1, hook)

    # Wrap return expressions only when their owning function is supported.
    for record in records:
        if record.get("kind") != "return_statement":
            continue

        if not record.get("has_value"):
            continue

        return_start = record.get("start_offset")
        expression_start = record.get("expression_start_offset")
        expression_end = record.get("expression_end_exclusive")

        if (
            return_start is None
            or expression_start is None
            or expression_end is None
            or expression_start >= expression_end
        ):
            continue

        owners = [
            function for function in supported_functions
            if function["body_start_offset"] < return_start
            < function["body_end_exclusive"]
        ]

        if not owners:
            continue

        owner = min(
            owners,
            key=lambda item: (
                item["body_end_exclusive"]
                - item["body_start_offset"]
            ),
        )

        line = record.get("line", 0)

        add_hook(
            expression_start,
            "algoscope_runtime::record_return((",
        )
        add_hook(
            expression_end,
            f"), {line})",
        )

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

        for name, variable in supported_arrays.items():
            variable_start = variable.get("start_offset")
            variable_end = variable.get("end_exclusive")

            if (
                variable_start is not None
                and variable_end is not None
                and start <= variable_start
                and variable_end <= end
            ):
                add_array_hook(
                    end, name, statement.get("line", 0)
                )

        for name, variable in supported_matrices.items():
            variable_start = variable.get("start_offset")
            variable_end = variable.get("end_exclusive")
            if (
                variable_start is not None
                and variable_end is not None
                and start <= variable_start
                and variable_end <= end
            ):
                add_matrix_hook(
                    end, name, statement.get("line", 0), "initialize"
                )

        for name, variable in supported_vectors.items():
            variable_start = variable.get("start_offset")
            variable_end = variable.get("end_exclusive")

            if (
                variable_start is not None
                and variable_end is not None
                and start <= variable_start
                and variable_end <= end
            ):
                add_vector_hook(
                    end, name, statement.get("line", 0), "initialize"
                )

        for name, variable in supported_graphs.items():
            variable_start = variable.get("start_offset")
            variable_end = variable.get("end_exclusive")
            if (
                variable_start is not None
                and variable_end is not None
                and start <= variable_start
                and variable_end <= end
            ):
                add_graph_hook(
                    end, name, statement.get("line", 0), "initialize"
                )

        for name, variable in supported_strings.items():
            variable_start = variable.get("start_offset")
            variable_end = variable.get("end_exclusive")
            if (
                variable.get("initialized")
                and variable_start is not None
                and variable_end is not None
                and start <= variable_start
                and variable_end <= end
            ):
                add_string_hook(end, name, statement.get("line", 0))

        for name, variable in supported_char_arrays.items():
            variable_start = variable.get("start_offset")
            variable_end = variable.get("end_exclusive")
            if (
                variable.get("initialized")
                and variable_start is not None
                and variable_end is not None
                and start <= variable_start
                and variable_end <= end
            ):
                add_char_array_hook(end, name, statement.get("line", 0))

    for statement in declaration_statements:
        start = statement.get("start_offset")
        end = statement.get("end_exclusive")

        if start is None or end is None:
            continue

        if not is_simple_statement(source_bytes, start):
            continue

        for name, variable in supported_stacks.items():
            variable_start = variable.get("start_offset")
            variable_end = variable.get("end_exclusive")

            if (
                variable_start is not None
                and variable_end is not None
                and start <= variable_start
                and variable_end <= end
            ):
                add_stack_hook(
                    end, name, statement.get("line", 0), "initialize"
                )

    for statement in declaration_statements:
        start = statement.get("start_offset")
        end = statement.get("end_exclusive")

        if start is None or end is None:
            continue

        if not is_simple_statement(source_bytes, start):
            continue

        for name, variable in supported_queues.items():
            variable_start = variable.get("start_offset")
            variable_end = variable.get("end_exclusive")

            if (
                variable_start is not None
                and variable_end is not None
                and start <= variable_start
                and variable_end <= end
            ):
                add_queue_hook(
                    end, name, statement.get("line", 0), "initialize"
                )

    # Capture priority queue initialization snapshots.
    for statement in declaration_statements:
        start = statement.get("start_offset")
        end = statement.get("end_exclusive")

        if start is None or end is None:
            continue

        if not is_simple_statement(source_bytes, start):
            continue

        for name, variable in supported_priority_queues.items():
            variable_start = variable.get("start_offset")
            variable_end = variable.get("end_exclusive")

            if (
                variable_start is not None
                and variable_end is not None
                and start <= variable_start
                and variable_end <= end
            ):
                add_priority_queue_hook(
                    end, name, statement.get("line", 0), "initialize"
                )

    # Capture map and set initialization snapshots.
    for statement in declaration_statements:
        start = statement.get("start_offset")
        end = statement.get("end_exclusive")

        if start is None or end is None:
            continue

        if not is_simple_statement(source_bytes, start):
            continue

        for name, variable in supported_maps.items():
            variable_start = variable.get("start_offset")
            variable_end = variable.get("end_exclusive")
            if (
                variable_start is not None
                and variable_end is not None
                and start <= variable_start
                and variable_end <= end
            ):
                add_map_hook(end, name, statement.get("line", 0), "initialize")

        for name, variable in supported_sets.items():
            variable_start = variable.get("start_offset")
            variable_end = variable.get("end_exclusive")
            if (
                variable_start is not None
                and variable_end is not None
                and start <= variable_start
                and variable_end <= end
            ):
                add_set_hook(end, name, statement.get("line", 0), "initialize")

    # Capture initialized custom linked-list head pointers.
    for statement in declaration_statements:
        start = statement.get("start_offset")
        end = statement.get("end_exclusive")

        if start is None or end is None:
            continue

        if not is_simple_statement(source_bytes, start):
            continue

        for name, variable in supported_linked_lists.items():
            variable_start = variable.get("start_offset")
            variable_end = variable.get("end_exclusive")

            if (
                variable.get("initialized")
                and variable_start is not None
                and variable_end is not None
                and start <= variable_start
                and variable_end <= end
            ):
                add_linked_list_hook(
                    end, name, statement.get("line", 0), "initialize"
                )

    # Capture initialized binary-tree root pointers.
    for statement in declaration_statements:
        start = statement.get("start_offset")
        end = statement.get("end_exclusive")

        if start is None or end is None:
            continue

        if not is_simple_statement(source_bytes, start):
            continue

        for name, variable in supported_binary_trees.items():
            variable_start = variable.get("start_offset")
            variable_end = variable.get("end_exclusive")

            if (
                variable.get("initialized")
                and variable_start is not None
                and variable_end is not None
                and start <= variable_start
                and variable_end <= end
            ):
                add_tree_hook(
                    end, name, statement.get("line", 0), "initialize"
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

    # Record every supported for, while, and do-while condition check.
    loop_records = [
        record for record in records
        if record.get("kind") in ("ForStmt", "WhileStmt", "DoStmt")
    ]

    for loop_id, record in enumerate(loop_records):
        start = record.get("condition_start_offset")
        end = record.get("condition_end_exclusive")

        if (
            start is None
            or end is None
            or not (0 <= start < end <= len(source_bytes))
        ):
            continue

        loop_type = record.get("loop_type")
        if loop_type not in ("for", "while", "do_while"):
            continue

        line = record.get("line", 0)

        header_variables = []

        if loop_type == "for":
            loop_start = record.get("start_offset")

            for variable in supported_variables.values():
                variable_start = variable.get("start_offset")
                variable_end = variable.get("end_exclusive")
                name = variable.get("name")

                if (
                    variable.get("initialized")
                    and name
                    and loop_start is not None
                    and variable_start is not None
                    and variable_end is not None
                    and loop_start <= variable_start
                    and variable_end <= start
                ):
                    header_variables.append(variable)

        if header_variables:
            emit_hooks = ", ".join(
                f'algoscope_runtime::emit_int("{variable["name"]}", '
                f'{variable["name"]}, {line})'
                for variable in header_variables
            )

            add_hook(
                start,
                "algoscope_runtime::record_loop_condition(("
                f"({emit_hooks}, "
            )

            add_hook(
                end,
                f')), {line}, {loop_id}, "{loop_type}")'
            )
        else:
            add_hook(
                start,
                "algoscope_runtime::record_loop_condition(("
            )

            add_hook(
                end,
                f'), {line}, {loop_id}, "{loop_type}")'
            )

    update_kinds = {
        "assignment",
        "compound_assignment",
        "unary_update",
    }

    array_accesses = [
        record for record in records
        if record.get("kind") == "array_access"
    ]

    for record in records:
        if record.get("kind") not in update_kinds:
            continue

        name = record.get("name")
        start = record.get("start_offset")
        end = record.get("end_exclusive")

        if name is None or start is None or end is None:
            continue

        if not is_simple_statement(source_bytes, start):
            continue

        statement_end = find_statement_end(source_bytes, end)

        if statement_end is None:
            continue

        statement_source = source_bytes[start:statement_end]

        # Capture changes to a supported binary tree.
        if name in supported_binary_trees:
            add_tree_hook(
                statement_end,
                name,
                record.get("line", 0),
                "update",
            )
            continue

        # Capture linked-list changes made through next-pointer assignments.
        if re.search(rb"(?:->|\.)\s*next\b", statement_source):
            eligible_lists = [
                (list_name, list_record)
                for list_name, list_record in supported_linked_lists.items()
                if list_record.get("start_offset") is not None
                and list_record["start_offset"] < start
                and list_name != name
            ]

            if eligible_lists:
                # Prefer pointers initialized from an actual node address/allocation.
                root_candidates = []

                for list_name, list_record in eligible_lists:
                    declaration = source_bytes[
                        list_record["start_offset"]:
                        list_record["end_exclusive"]
                    ].decode("utf-8", errors="ignore")

                    if re.search(r"=\\s*(?:&|new\\b)", declaration):
                        root_candidates.append((list_name, list_record))

                # Otherwise prefer a pointer explicitly reassigned in the program.
                if not root_candidates:
                    assigned_heads = {
                        record.get("name")
                        for record in records
                        if record.get("kind") in update_kinds
                        and record.get("name") in supported_linked_lists
                    }
                    root_candidates = [
                        item for item in eligible_lists
                        if item[0] in assigned_heads
                    ]

                # Last resort: use the most recently declared eligible pointer.
                if not root_candidates:
                    root_candidates = eligible_lists

                head_name, _ = min(
                    root_candidates,
                    key=lambda item: item[1]["start_offset"],
                )
                add_linked_list_hook(
                    statement_end,
                    head_name,
                    record.get("line", 0),
                    "update",
                )

        if name in supported_matrices:
            matrix_pattern = (
                rb"\s*" + re.escape(name.encode("ascii")) +
                rb"\s*\[\s*([A-Za-z_]\w*|\d+)\s*\]"
                rb"\s*\[\s*([A-Za-z_]\w*|\d+)\s*\]"
            )
            matrix_match = re.match(matrix_pattern, statement_source)

            if not matrix_match:
                continue

            row_expression = matrix_match.group(1).decode("ascii")
            col_expression = matrix_match.group(2).decode("ascii")

            add_matrix_hook(
                statement_end,
                name,
                record.get("line", 0),
                "update",
                row_expression,
                col_expression,
            )
            continue

        if name in supported_maps:
            add_map_hook(statement_end, name, record.get("line", 0), "update")
            continue

        if name in supported_sets:
            add_set_hook(statement_end, name, record.get("line", 0), "update")
            continue

        if name in supported_strings:
            add_string_hook(statement_end, name, record.get("line", 0))
            continue

        if name in supported_char_arrays:
            add_char_array_hook(statement_end, name, record.get("line", 0))
            continue

        if name in supported_arrays:
            matching_accesses = [
                access for access in array_accesses
                if access.get("name") == name
                and access.get("start_offset") == start
                and access.get("index") is not None
            ]

            if not matching_accesses:
                continue

            index_expression = matching_accesses[0]["index"].strip()

            # Avoid evaluating an index expression with side effects twice.
            if not re.fullmatch(
                r"(?:[A-Za-z_]\w*|\d+)",
                index_expression,
            ):
                continue

            add_array_hook(
                statement_end,
                name,
                record.get("line", 0),
                index_expression,
            )
            continue

        if name in supported_linked_lists:
            add_linked_list_hook(
                statement_end,
                name,
                record.get("line", 0),
                "update",
            )
            continue

        if name in supported_variables:
            add_variable_hook(
                statement_end, name, record.get("line", 0)
            )

    # Capture stack contents after push() and pop() operations.
    for record in records:
        if record.get("kind") != "container_operation":
            continue

        operation = record.get("name")
        name = record.get("container_variable")

        if operation not in {"push", "pop"}:
            continue

        if not name or name not in supported_stacks:
            continue

        start = record.get("start_offset")
        end = record.get("end_exclusive")

        if start is None or end is None:
            continue

        if not is_simple_statement(source_bytes, start):
            continue

        statement_end = find_statement_end(source_bytes, end)

        if statement_end is None:
            continue

        add_stack_hook(
            statement_end,
            name,
            record.get("line", 0),
            operation,
        )

    # Capture queue contents after push() and pop() operations.
    for record in records:
        if record.get("kind") != "container_operation":
            continue

        operation = record.get("name")
        name = record.get("container_variable")

        if operation not in {"push", "pop"}:
            continue

        if not name or name not in supported_queues:
            continue

        start = record.get("start_offset")
        end = record.get("end_exclusive")

        if start is None or end is None:
            continue

        if not is_simple_statement(source_bytes, start):
            continue

        statement_end = find_statement_end(source_bytes, end)

        if statement_end is None:
            continue

        add_queue_hook(
            statement_end,
            name,
            record.get("line", 0),
            operation,
        )

    # Capture priority queue contents after push() and pop() operations.
    for record in records:
        if record.get("kind") != "container_operation":
            continue

        operation = record.get("name")
        name = record.get("container_variable")

        if operation not in {"push", "pop"}:
            continue

        if not name or name not in supported_priority_queues:
            continue

        start = record.get("start_offset")
        end = record.get("end_exclusive")

        if start is None or end is None:
            continue

        if not is_simple_statement(source_bytes, start):
            continue

        statement_end = find_statement_end(source_bytes, end)

        if statement_end is None:
            continue

        add_priority_queue_hook(
            statement_end,
            name,
            record.get("line", 0),
            operation,
        )

    # Capture graph adjacency changes after nested-vector push_back calls.
    for record in records:
        if record.get("kind") != "container_operation":
            continue

        if record.get("name") != "push_back":
            continue

        name = record.get("container_variable")
        if not name or name not in supported_graphs:
            continue

        start = record.get("start_offset")
        end = record.get("end_exclusive")
        if start is None or end is None:
            continue

        if not is_simple_statement(source_bytes, start):
            continue

        statement_end = find_statement_end(source_bytes, end)
        if statement_end is None:
            continue

        add_graph_hook(
            statement_end, name, record.get("line", 0), "add_edge"
        )

    # Capture vector contents after push_back and pop_back operations.
    for record in records:
        if record.get("kind") != "container_operation":
            continue

        operation = record.get("name")
        name = record.get("container_variable")

        if operation not in {"push_back", "pop_back"}:
            continue

        if not name or name not in supported_vectors:
            continue

        start = record.get("start_offset")
        end = record.get("end_exclusive")

        if start is None or end is None:
            continue

        if not is_simple_statement(source_bytes, start):
            continue

        statement_end = find_statement_end(source_bytes, end)

        if statement_end is None:
            continue

        add_vector_hook(
            statement_end,
            name,
            record.get("line", 0),
            operation,
        )

    # Capture map and set changes after insert(), erase(), and clear().
    for record in records:
        if record.get("kind") != "container_operation":
            continue

        operation = record.get("name")
        name = record.get("container_variable")

        if operation not in {"insert", "erase", "clear"}:
            continue

        if not name or (
            name not in supported_maps and name not in supported_sets
        ):
            continue

        start = record.get("start_offset")
        end = record.get("end_exclusive")

        if start is None or end is None:
            continue

        if not is_simple_statement(source_bytes, start):
            continue

        statement_end = find_statement_end(source_bytes, end)
        if statement_end is None:
            continue

        if name in supported_maps:
            add_map_hook(statement_end, name, record.get("line", 0), operation)
        else:
            add_set_hook(statement_end, name, record.get("line", 0), operation)

    instrumented = source_bytes

    for position in sorted(edits, reverse=True):
        instrumented = (
            instrumented[:position]
            + b"".join(edits[position])
            + instrumented[position:]
        )

    return build_runtime_header(trace_path) + instrumented.decode("utf-8")
