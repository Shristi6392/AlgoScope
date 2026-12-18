from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import os
import subprocess
import tempfile
from pathlib import Path

from dotenv import load_dotenv
import json
import urllib.error
import urllib.request

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from backend.tracing.instrumentation import instrument_cpp_source
from backend.tracing.ast_parser import CppSyntaxError
from backend.tracing.parser import parse_runtime_events


class CodeRequest(BaseModel):
    code: str = Field(min_length=1, max_length=50000)
    input: str = ""
    language: str = "cpp"


class AIExplainRequest(BaseModel):
    code: str = Field(min_length=1, max_length=20000)
    language: str = "cpp"


app = FastAPI(
    title="AlgoScope Execution Engine",
    description="Backend API for C++ DSA visualization",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {
        "message": "AlgoScope Execution Engine is running!",
        "status": "ready"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}



@app.post("/ai/explain")
def explain_code(request: AIExplainRequest):
    code = request.code.strip()

    if not code:
        raise HTTPException(status_code=400, detail="Code cannot be empty.")

    if request.language.lower() != "cpp":
        raise HTTPException(status_code=400, detail="Currently only C++ is supported.")

    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise HTTPException(status_code=503, detail="OpenRouter API key is not configured on the backend.")

    model = os.getenv("OPENROUTER_MODEL", "openrouter/free")

    prompt = f"""You are AlgoScope's expert C++ and Data Structures & Algorithms tutor.

Explain this C++ code accurately and in beginner-friendly language.

Use these sections:
1. OVERVIEW — what the program does.
2. LOGIC BREAKDOWN — explain important statements and the algorithm.
3. STEP-BY-STEP EXAMPLE — trace an example using the actual code.
4. TIME COMPLEXITY — give Big-O and explain why.
5. SPACE COMPLEXITY — give Big-O and explain why.
6. EDGE CASES — mention relevant cases the code may not handle.

Important:
- Explain only what the submitted code actually does.
- Do not invent missing algorithm steps.
- Clearly point out bugs or incomplete code.
- Keep the explanation readable and educational.
- Use plain text headings and bullet points. No Markdown tables.

C++ CODE:
```cpp
{code}
```"""

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2,
        "max_tokens": 1800,
    }

    api_request = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "X-Title": "AlgoScope",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(api_request, timeout=90) as response:
            result = json.loads(response.read().decode("utf-8"))

        choices = result.get("choices") or []
        message = choices[0].get("message", {}) if choices else {}
        content = message.get("content", "")

        if isinstance(content, list):
            explanation = "\n".join(
                item.get("text", "") for item in content
                if isinstance(item, dict) and item.get("type") == "text"
            ).strip()
        else:
            explanation = (content or "").strip()

        if not explanation:
            raise HTTPException(status_code=502, detail="OpenRouter returned an empty explanation.")

        return {
            "status": "success",
            "model": result.get("model", model),
            "explanation": explanation,
        }

    except HTTPException:
        raise
    except urllib.error.HTTPError as exc:
        provider_error = exc.read().decode("utf-8", errors="replace")[:1200]
        provider_error = provider_error.replace(api_key, "[REDACTED]")
        print(f"OpenRouter API error (HTTP {exc.code}): {provider_error}", flush=True)
        raise HTTPException(
            status_code=502,
            detail=f"OpenRouter request failed (HTTP {exc.code}). Check backend logs."
        )
    except Exception as exc:
        error_message = str(exc).replace(api_key, "[REDACTED]")
        print(f"OpenRouter API error ({type(exc).__name__}): {error_message}", flush=True)
        raise HTTPException(
            status_code=502,
            detail="OpenRouter could not generate an explanation. Check backend logs."
        )

@app.post("/code/prepare")
def prepare_code(request: CodeRequest):
    validate_request(request)

    return {
        "status": "accepted",
        "language": "cpp",
        "message": "C++ code received successfully!",
        "code_length": len(request.code)
    }


def run_docker(source_code, user_input="", compile_only=False):
    with tempfile.TemporaryDirectory(prefix="algoscope_") as temp_dir:
        with tempfile.TemporaryDirectory(prefix="algoscope_trace_") as trace_dir:

            source_file = Path(temp_dir) / "main.cpp"
            trace_file = Path(trace_dir) / "algoscope_trace.jsonl"

            source_file.write_text(source_code, encoding="utf-8")
            source_file.chmod(0o644)

            Path(temp_dir).chmod(0o755)

            # The container runs as UID 10001, so it needs
            # write access only to this isolated trace directory.
            Path(trace_dir).chmod(0o777)

            if compile_only:
                container_script = (
                    "g++ -std=c++17 /workspace/main.cpp "
                    "-o /tmp/main 2>&1 || exit 20; "
                    "echo 'Compilation successful.'"
                )
            else:
                container_script = (
                    "g++ -std=c++17 /workspace/main.cpp "
                    "-o /tmp/main 2>&1 || exit 20; "
                    "timeout 3s /tmp/main"
                )

            command = [
                "docker", "run", "--rm", "-i",
                "--network", "none",
                "--memory=256m",
                "--memory-swap=256m",
                "--cpus=0.5",
                "--pids-limit=64",
                "--read-only",
                "--tmpfs", "/tmp:rw,exec,nosuid,nodev,size=64m",
                "--security-opt", "no-new-privileges",
                "--cap-drop", "ALL",
                "--user", "10001:10001",
                "-v", f"{temp_dir}:/workspace:ro",
                "-v", f"{trace_dir}:/trace:rw",
                "algoscope-cpp-runner",
                "sh", "-c",
                container_script
            ]

            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                input=user_input,
                timeout=25
            )

            trace_output = ""

            if trace_file.exists():
                trace_output = trace_file.read_text(
                    encoding="utf-8",
                    errors="replace"
                )

            return result, trace_output


@app.post("/code/run")
def run_code(request: CodeRequest):
    validate_request(request)

    try:
        instrumented_code = instrument_cpp_source(
            request.code,
            trace_path="/trace/algoscope_trace.jsonl"
        )

        result, trace_output = run_docker(
            instrumented_code,
            request.input
        )

        execution_trace = parse_runtime_events(trace_output)

        main_exited = any(
            step.event == "function_exit"
            and step.function == "main"
            for step in execution_trace.steps
        )

        if result.returncode not in (0, 20, 124) and not main_exited:
            if execution_trace.status == "completed":
                execution_trace.status = "error"
                execution_trace.error = (
                    result.stderr.strip()
                    or f"Program exited with code {result.returncode}."
                )

        if result.returncode == 20:
            return {
                "status": "compilation_failed",
                "output": result.stdout + result.stderr,
                "execution_trace": execution_trace.to_dict()
            }

        if result.returncode == 124:
            return {
                "status": "time_limit_exceeded",
                "output": result.stdout,
                "error": "Execution exceeded the time limit.",
                "execution_trace": execution_trace.to_dict()
            }

        return {
            "status": (
                "completed" if result.returncode == 0 or main_exited
                else "runtime_error"
            ),
            "output": result.stdout,
            "error": result.stderr,
            "exit_code": result.returncode,
            "execution_trace": execution_trace.to_dict()
        }

    except CppSyntaxError as error:
        return {
            "status": "compilation_failed",
            "output": "",
            "error": str(error),
            "execution_trace": {
                "status": "error",
                "total_steps": 0,
                "steps": [],
                "error": "C++ compilation failed."
            }
        }

    except subprocess.TimeoutExpired:
        return {
            "status": "time_limit_exceeded",
            "output": "",
            "error": "Execution exceeded the time limit.",
            "execution_trace": {
                "status": "error",
                "total_steps": 0,
                "steps": [],
                "error": "Execution timed out."
            }
        }

    except Exception as error:
        return {
            "status": "instrumentation_failed",
            "output": "",
            "error": str(error),
            "execution_trace": {
                "status": "error",
                "total_steps": 0,
                "steps": [],
                "error": "Runtime instrumentation could not be completed."
            }
        }


@app.post("/code/compile")
def compile_code(request: CodeRequest):
    validate_request(request)

    try:
        result, _ = run_docker(
            request.code,
            compile_only=True
        )

        if result.returncode == 20:
            return {
                "status": "compilation_failed",
                "error": result.stdout + result.stderr
            }

        return {
            "status": "compiled",
            "message": "C++ code compiled successfully!"
        }

    except subprocess.TimeoutExpired:
        raise HTTPException(
            status_code=408,
            detail="Compilation timed out."
        )
