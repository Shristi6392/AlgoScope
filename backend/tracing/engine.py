from dataclasses import dataclass, field
from typing import Any


@dataclass
class VariableState:
    value: Any = None
    initialized: bool = False
    type: str = "unknown"


@dataclass
class ExecutionStep:
    step_index: int
    line: int
    event: str
    variables: dict[str, VariableState] = field(default_factory=dict)
    function: str = "main"
    description: str = ""
    branch: str | None = None
    result: bool | None = None
    loop_type: str | None = None
    loop_id: int | None = None
    iteration: int | None = None
    changed_index: int | None = None
    changed_row: int | None = None
    changed_col: int | None = None
    call_stack: list[dict[str, Any]] = field(default_factory=list)
    frame_id: int | None = None
    popped_frame: dict[str, Any] | None = None


@dataclass
class ExecutionTrace:
    status: str
    steps: list[ExecutionStep] = field(default_factory=list)
    error: str | None = None

    def to_dict(self):
        return {
            "status": self.status,
            "error": self.error,
            "total_steps": len(self.steps),
            "steps": [
                {
                    "step_index": step.step_index,
                    "line": step.line,
                    "event": step.event,
                    "function": step.function,
                    "description": step.description,
                    "branch": step.branch,
                    "result": step.result,
                    "loop_type": step.loop_type,
                    "loop_id": step.loop_id,
                    "iteration": step.iteration,
                    "changed_index": step.changed_index,
                    "changed_row": step.changed_row,
                    "changed_col": step.changed_col,
                    "frame_id": step.frame_id,
                    "call_stack": step.call_stack,
                    "popped_frame": step.popped_frame,
                    "variables": {
                        name: {
                            "value": variable.value,
                            "initialized": variable.initialized,
                            "type": variable.type,
                        }
                        for name, variable in step.variables.items()
                    },
                }
                for step in self.steps
            ],
        }
