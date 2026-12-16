
import re
from tracing.engine import (
    ExecutionStep,
    ExecutionTrace,
    VariableState,
)


def parse_gdb_output(output: str) -> ExecutionTrace:
    steps = []
    current_variables = {}
    current_step = None

    for raw_line in output.splitlines():
        line = raw_line.strip()

        marker = re.match(r"^ALGO_STEP_(\d+)$", line)

        if marker:
            if current_step is not None:
                steps.append(
                    ExecutionStep(
                        line=current_step,
                        event="locals_snapshot",
                        variables=current_variables.copy(),
                    )
                )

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
            )

    if current_step is not None:
        steps.append(
            ExecutionStep(
                line=current_step,
                event="locals_snapshot",
                variables=current_variables.copy(),
            )
        )

    return ExecutionTrace(
        status="completed",
        steps=steps,
    )

