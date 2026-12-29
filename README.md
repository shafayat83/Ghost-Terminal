# 👻 Ghost Terminal v2.0

**Elite AI Systems Architect** — An OS-level AI entity that translates natural language into dynamically generated, locally executed scripts using a local Ollama model.

---

## 🌑 The Concept

Ghost Terminal is your system's "ghost in the machine." It bridges the gap between human intent and machine execution by using a local **Ollama** LLM to generate precise, environment-aware code on the fly — with a built-in safety gate before anything runs.

> [!IMPORTANT]
> **Safety First**: Ghost Terminal never executes code without your explicit consent. It shows the sanitized script, calculates a risk score, warns about destructive operations, and requires a typed double-confirmation (`DELETE`) for high-risk scripts.

---

## ✨ Features

- **Natural language → executable code** using local Ollama models (no cloud calls).
- **Environment aware** — detects Windows, WSL, Linux, and macOS, and picks the right shell (PowerShell / Bash / Python).
- **Automatic script-type detection** (Python, Bash, PowerShell) with Windows-friendly adaptation.
- **Robust sanitizer** — strips markdown fences, drops conversational prose, validates Python syntax, preserves indentation, and enforces a length limit.
- **Safety engine** — pattern-based risk scoring for deletion, shell execution, network uploads, encoded PowerShell, pipe-to-shell installs, and more.
- **Double confirmation** for destructive actions (type `DELETE`).
- **Dry-run mode** (`--dry-run`) to preview generated code and risk analysis without executing.
- **CLI tooling** — health check, model listing, model/timeout selection, single-shot or interactive mode.
- **Clean execution** — unique temporary script files are always deleted after execution, with configurable execution timeout.
- **No external CLI dependencies** — just Python + `requests` (and optional `send2trash`).

---

## 🛠️ Architecture

1. **The Listener** — collects natural-language input from the terminal (interactive REPL or one-shot CLI argument).
2. **The Translator** — sends a constrained, environment-specific prompt to the local Ollama `/api/generate` endpoint.
3. **The Generator / Sanitizer** — extracts raw executable code, removes markdown/prose, validates syntax, and detects the script type.
4. **The Safety Gate** — scores risk, lists detected patterns, suggests safer alternatives, and asks for confirmation.
5. **The Executor** — writes the code to a unique temp file, runs it via `subprocess` with a timeout, and streams captured output back.
6. **The Cleaner** — always removes the temporary script afterwards.

Configuration lives in `config.py` and the logic is split across `utils/` (`environment.py`, `sanitizer.py`, `safety.py`).

---

## 🚀 Getting Started

### 1. Prerequisites

- **Python 3.10+**
- **Ollama** — download from [ollama.com](https://ollama.com)
- **A code-capable model** (recommended: `llama3` or a coding model such as `qwen2.5-coder`):
  ```bash
  ollama pull llama3
  ```

### 2. Installation

```bash
git clone https://github.com/shafayat83/Ghost-Terminal.git
cd Ghost-Terminal
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS/WSL: source .venv/bin/activate
pip install -r requirements.txt
```

`send2trash` is optional but recommended so generated code can move files to the recycle bin instead of deleting them permanently.

### 3. Usage

Start **Interactive Mode**:

```bash
python ghost.py
```

Run a **Single Command**:

```bash
python ghost.py "Find all log files larger than 10MB and compress them into a zip"
```

Preview without executing:

```bash
python ghost.py --dry-run "List the 10 largest files in this folder"
```

Use another model or Ollama endpoint:

```bash
python ghost.py --model qwen2.5-coder "Show disk usage per folder"
python ghost.py --base-url http://192.168.1.50:11434 "Print the current date"
```

Check Ollama connectivity and list models:

```bash
python ghost.py --check
python ghost.py --list-models
```

#### CLI options

| Option | Description |
|---|---|
| `command ...` | Natural-language request to run once (omit for interactive mode) |
| `-m, --model NAME` | Ollama model (default: `llama3` / `$GHOST_MODEL`) |
| `--base-url URL` | Ollama base URL (default: `http://localhost:11434`) |
| `--timeout SECONDS` | Ollama request timeout (default: `60`) |
| `--exec-timeout SECONDS` | Generated-script execution timeout (default: `300`) |
| `-y, --yes` | Skip confirmation prompts (**unsafe** — use only with trusted prompts) |
| `--dry-run` | Generate + analyze code without executing it |
| `--check` | Check Ollama connectivity and model availability, then exit |
| `--list-models` | List installed Ollama models, then exit |
| `--version` | Show version and exit |

#### Interactive commands

| Command | Action |
|---|---|
| `exit`, `quit`, `q` | Leave Ghost Terminal |
| `:help` | Show command help |
| `:env` | Show detected OS/environment details |
| `:models` | List installed Ollama models |
| `:model <name>` | Switch the active model |
| `:check` | Check Ollama connectivity and model availability |

---

## ⚙️ Configuration

Edit `config.py` or override with environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `GHOST_MODEL` | `llama3` | Default Ollama model |
| `GHOST_OLLAMA_HOST` | `localhost` | Ollama host |
| `GHOST_OLLAMA_PORT` | `11434` | Ollama port |
| `GHOST_OLLAMA_BASE_URL` | `http://localhost:11434` | Full base URL (overrides host/port) |
| `GHOST_OLLAMA_TIMEOUT` | `60` | Request timeout in seconds |
| `GHOST_EXECUTION_TIMEOUT` | `300` | Script execution timeout in seconds |
| `GHOST_MAX_CODE_LENGTH` | `50000` | Maximum generated code length |

---

## 🛡️ Safety & Constraints

- **Zero Markdown**: LLM output is parsed and only executable code survives.
- **Confirmation Loop**: Every script is displayed with line numbers before execution and requires `Y`.
- **Risk Analysis**: Destructive keywords (`shutil.rmtree`, `os.remove`, `rm -rf`, `Remove-Item`, `del /F`, …), shell execution (`os.system`, `subprocess`, `eval`, `exec`), network uploads, encoded PowerShell commands, and pipe-to-shell installs are detected and scored.
- **Typed Double Confirmation**: High-risk scripts (score ≥ 5) require typing `DELETE` after the first confirmation.
- **Safer Alternatives**: Suggests `send2trash`, PowerShell `Remove-Item -Confirm`, or moving files to a backup directory.
- **Environment Awareness**: Detects Windows Native, WSL, Linux, and macOS, adapts prompts, and converts paths between Windows and WSL formats.
- **Timeouts**: Both LLM requests and script execution have configurable timeouts.
- **Cleanup**: Temporary scripts are created with unique names and always removed.

> [!NOTE]
> Ghost Terminal is a safety *gate*, not a sandbox. Generated code runs with your user privileges. Always review the script before confirming, and keep backups of important data.

---

## 🧪 Testing

The test suite uses only the Python standard library (`unittest`) and mocks all Ollama network calls:

```bash
python -m unittest discover -s tests -v
```

CI runs the same suite on Linux and Windows via GitHub Actions (`.github/workflows/ci.yml`).

---

## 📂 Project Structure

```text
Ghost-Terminal/
├── ghost.py                    # Main orchestrator + CLI (Listener, Translator, Safety, Executor, Cleaner)
├── config.py                   # Central configuration + environment-variable overrides
├── requirements.txt            # Python dependencies
├── utils/
│   ├── __init__.py
│   ├── environment.py          # OS/WSL detection, path conversion, execution command builder
│   ├── sanitizer.py            # Markdown stripping, validation, script-type detection
│   └── safety.py               # Risk analysis, confirmation gates, safer alternatives
├── tests/
│   ├── test_ghost.py
│   ├── test_safety.py
│   ├── test_sanitizer.py
│   └── test_environment.py
├── scripts/                    # Helper directory for generated scripts (gitignored except .gitkeep)
├── .github/workflows/ci.yml    # CI: run tests on Linux + Windows
├── .gitignore
├── LICENSE                     # MIT License
└── README.md
```

---

## 📜 License

Licensed under the **MIT License**. Use at your own risk. Ghost Terminal executes AI-generated code; always review the proposed script before confirming execution.

---

*Designed for the elite developer who wants to move at the speed of thought.*
