
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import subprocess
import tempfile
from pathlib import Path

class CodeRequest(BaseModel):
    code: str = Field(min_length=1, max_length=50000)
    input: str = ""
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

@app.post("/code/prepare")
def prepare_code(request: CodeRequest):
    if request.language.lower() != "cpp":
        from fastapi import HTTPException
        raise HTTPException(
            status_code=400,
            detail="Currently only C++ is supported."
        )

    if not request.code.strip():
        from fastapi import HTTPException
        raise HTTPException(
            status_code=400,
            detail="Code cannot be empty."
        )

    return {
        "status": "accepted",
        "language": "cpp",
        "message": "C++ code received successfully!",
        "code_length": len(request.code)
    }


@app.post("/code/run")
def run_code(request: CodeRequest):
    from fastapi import HTTPException

    if request.language.lower() != "cpp":
        raise HTTPException(
            status_code=400,
            detail="Currently only C++ is supported."
        )

    if not request.code.strip():
        raise HTTPException(
            status_code=400,
            detail="Code cannot be empty."
        )

    try:
        result = execute_cpp(request.code, request.input)

        return result

    except subprocess.TimeoutExpired:
        return {
            "status": "time_limit_exceeded",
            "output": "",
            "error": "Execution exceeded the time limit."
        }

       
def compile_cpp(code: str):
    with tempfile.TemporaryDirectory() as temp_dir:
        source_file = Path(temp_dir) / "main.cpp"
        executable = Path(temp_dir) / "main"

        source_file.write_text(code)

        result = subprocess.run(
            [
                "/usr/bin/g++",
                str(source_file),
                "-std=c++17",
                "-o",
                str(executable)
            ],
            capture_output=True,
            text=True,
            timeout=10
        )

        if result.returncode != 0:
            return {
                "success": False,
                "error": result.stderr
            }

        return {
            "success": True,
            "binary": executable.read_bytes()
        }
@app.post("/code/compile")

def execute_cpp(code: str, user_input: str = ""):
    with tempfile.TemporaryDirectory(prefix="algoscope_") as temp_dir:
        source_file = Path(temp_dir) / "main.cpp"
        source_file.write_text(code)
        source_file.chmod(0o644)
        Path(temp_dir).chmod(0o755)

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
            "algoscope-cpp-runner",
            "sh", "-c",
            "g++ -std=c++17 /workspace/main.cpp -o /tmp/main 2>&1 || exit 20; timeout 3s /tmp/main"
        ]

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            input=user_input,
            timeout=25
        )

        if result.returncode == 20:
            return {
                "status": "compilation_failed",
                "output": result.stdout + result.stderr
            }

        if result.returncode == 124:
            return {
                "status": "time_limit_exceeded",
                "output": result.stdout
            }

        return {
            "status": "completed" if result.returncode == 0 else "runtime_error",
            "output": result.stdout,
            "error": result.stderr,
            "exit_code": result.returncode
        }

def compile_code(request: CodeRequest):
    from fastapi import HTTPException

    if request.language.lower() != "cpp":
        raise HTTPException(
            status_code=400,
            detail="Currently only C++ is supported."
        )

    try:
        result = compile_cpp(request.code)

        if not result["success"]:
            return {
                "status": "compilation_failed",
                "error": result["error"]
            }

        return {
            "status": "compiled",
            "message": "C++ code compiled successfully!",
            "binary_size": len(result["binary"])
        }

    except subprocess.TimeoutExpired:
        raise HTTPException(
            status_code=408,
            detail="Compilation timed out."
        )
