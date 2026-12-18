# AlgoScope

### Visualize. Trace. Understand.

**AlgoScope** is an interactive C++ execution visualizer and AI-powered learning environment designed to make Data Structures and Algorithms easier to understand.

Write C++ code in an editor, execute it in an isolated environment, inspect runtime events, and follow program execution through animated visualizations. Use the integrated AI Explainer to understand the logic and complexity of your code.

---

## Features

### Interactive C++ Code Editor
- Monaco Editor with a VS Code-inspired coding experience.
- C++ code execution and compilation.
- Runtime output and diagnostic reporting.

### Animated Data Structure Visualizations
Explore how data changes during program execution:

| Category | Supported visualizations |
|---|---|
| Fundamentals | Variables, arrays, strings, character arrays |
| STL Containers | Vectors, stacks, queues, maps, sets, priority queues |
| Data Structures | Linked lists, binary trees, binary search trees, graphs |
| Multidimensional Data | 2D arrays and matrices |
| Program Execution | Recursion and function call stack |

### Execution Timeline
- Step-by-step runtime event inspection.
- Forward, backward, reset, and playback controls.
- Adjustable playback speed.
- Visual feedback for changing values and execution state.

### AI Code Explainer
Powered by OpenRouter, the AI Explainer provides beginner-friendly explanations of submitted C++ code.

It covers:
- Program overview.
- Logic breakdown.
- Step-by-step example.
- Time complexity.
- Space complexity.
- Relevant edge cases and potential bugs.

### Execution Diagnostics
- Compilation error reporting.
- Runtime error detection.
- Execution output and trace information.

### Isolated Execution
C++ programs run inside a Docker-based environment with execution restrictions, resource limits, and a non-root runner user.

---

## Tech Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Code Editor | Monaco Editor |
| UI & Icons | CSS, Lucide React |
| Backend | Python, FastAPI |
| C++ Analysis | Clang AST |
| Compilation & Execution | GCC, Docker |
| AI Integration | OpenRouter API |
| Runtime Visualization | Custom instrumentation and event tracing |

---

## Architecture

```text
             C++ Source Code
                    |
                    v
          React + Monaco Editor
                    |
                    v
             FastAPI Backend
                    |
          +---------+---------+
          |                   |
          v                   v
     Clang AST          AI Explainer
     Analysis           OpenRouter API
          |
          v
    C++ Instrumentation
          |
          v
     Docker Runner
          |
          v
    Runtime Execution
          |
          v
     Runtime Events
          |
          v
   Trace Parser / Engine
          |
          v
   React Visualization
          |
          v
    Animated Timeline
```

---

## Project Structure

```text
AlgoScope/
├── backend/
│   ├── main.py
│   ├── runner/
│   │   └── Dockerfile
│   └── tracing/
│       ├── ast_parser.py
│       ├── instrumentation.py
│       ├── parser.py
│       └── engine.py
├── public/
├── src/
│   ├── assets/
│   ├── components/
│   │   ├── AIExplainer.tsx
│   │   └── Visualizer.tsx
│   ├── App.tsx
│   ├── App.css
│   └── index.css
├── .env.example
├── .gitignore
├── package.json
├── requirements.txt
└── README.md
```

---

## Getting Started

### Prerequisites

Install the following:

- Node.js and npm.
- Python 3.10 or later.
- Docker Desktop or Docker Engine.
- Clang for C++ AST analysis.
- GCC through the provided Docker runner image.

Make sure Docker is running before executing C++ programs.

### 1. Clone the repository

```bash
git clone https://github.com/Shristi6392/AlgoScope.git
cd AlgoScope
```

### 2. Set up the frontend

```bash
npm install
npm run dev
```

Open the local URL printed by Vite, usually:

```text
http://localhost:5173
```

### 3. Set up the Python backend

Create and activate a virtual environment:

**Linux / macOS / WSL**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows PowerShell**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the backend from the project root:

```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Backend health check:

```text
http://127.0.0.1:8000/health
```

Interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

### 4. Build the Docker runner image

From the project root:

```bash
docker build -t algoscope-cpp-runner -f backend/runner/Dockerfile backend/runner
```

The backend uses this image to compile and execute submitted C++ programs.

---

## Configure the AI Explainer

AlgoScope uses OpenRouter to generate code explanations.

1. Create an API key from [OpenRouter](https://openrouter.ai/).
2. Copy the environment template:

```bash
cp .env.example .env
```

3. Open `.env` and replace the placeholder with your API key:

```env
OPENROUTER_API_KEY=your_openrouter_api_key_here
OPENROUTER_MODEL=openrouter/free
```

4. Restart the backend.

**Security notes:**
- Never commit your `.env` file.
- Keep API keys private.
- `.env` is excluded through `.gitignore`.
- `.env.example` contains placeholders only.
- OpenRouter free-model availability and rate limits may vary.

---

## Backend API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Backend status |
| GET | `/health` | Health check |
| POST | `/code/prepare` | Prepare C++ code for execution |
| POST | `/code/run` | Execute C++ and collect runtime trace |
| POST | `/code/compile` | Compile C++ code |
| POST | `/ai/explain` | Generate an AI-powered code explanation |

Interactive API documentation is available at `/docs` when the backend is running.

---

## Current Scope and Limitations

AlgoScope is an evolving educational debugger, not a complete replacement for a production C++ debugger.

- C++ is the currently supported language.
- Runtime visualization supports a practical subset of C++ constructs and data structures.
- Unsupported or complex language constructs may not produce complete visual traces.
- AI explanations depend on OpenRouter availability and model output.
- Docker must be installed and running for isolated execution.

---

## Development Checks

Run frontend production build:

```bash
npm run build
```

Run frontend lint checks:

```bash
npm run lint
```

Check backend Python syntax:

```bash
python -m compileall -q backend
```

---

## Author

**Shristi Shukla**

B.Tech — Computer Science and Engineering

GitHub: [Shristi6392](https://github.com/Shristi6392)

Project: [AlgoScope](https://github.com/Shristi6392/AlgoScope)

---

*Built to make understanding code as intuitive as writing it.*
