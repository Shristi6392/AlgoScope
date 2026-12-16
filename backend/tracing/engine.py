
from dataclasses import dataclass, field
from typing import Any


@dataclass
class VariableState:
    value: Any = None
    initialized: bool = False


@dataclass
class ExecutionStep:
    line: int
    event: str
    variables: dict[str, VariableState] = field(default_factory=dict)


@dataclass
class ExecutionTrace:
    status: str
    steps: list[ExecutionStep] = field(default_factory=list)

    def to_dict(self):
        return {
            "status": self.status,
            "steps": [
                {
                    "line": step.line,
                    "event": step.event,
                    "variables": {
                        name: {
                            "value": variable.value,
                            "initialized": variable.initialized,
                        }
                        for name, variable in step.variables.items()
                    },
                }
                for step in self.steps
            ],
        }

