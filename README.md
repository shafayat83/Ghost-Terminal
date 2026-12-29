<div align="center">

# 👻 GHOST TERMINAL

### *Your machine's ghost in the shell.*

**Natural language in. Real system execution out.**  
A local-first AI terminal agent that turns plain-English requests into clean, locally executed Python, Bash, or PowerShell — with a human safety gate before anything runs.

[![CI](https://github.com/shafayat83/Ghost-Terminal/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/shafayat83/Ghost-Terminal/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![Powered by Ollama](https://img.shields.io/badge/Powered%20by-Ollama-000000.svg)](https://ollama.com)
[![Version](https://img.shields.io/badge/version-2.0.0-00d4ff.svg)](https://github.com/shafayat83/Ghost-Terminal)

</div>

---

## 🧠 What is Ghost Terminal?

Ghost Terminal sits between your intent and your operating system.

You describe a task in everyday language — *"find every log file over 10 MB and zip them"* — and a **local Ollama model** writes the exact script for your environment. Ghost Terminal sanitizes the output, analyzes its risk, shows you every line, and waits for your approval before executing it.

No cloud APIs. No telemetry. No surprise execution.

```text
  You                    Ghost Terminal                          Your OS
   │                          │                                    │
   │  "compress my logs"      │                                    │
   ├─────────────────────────▶│                                    │
   │                          │  1. Translate  (local Ollama)      │
   │                          │  2. Sanitize   (strip markdown)    │
   │                          │  3. Analyze    (risk scoring)      │
   │                          │  4. Confirm    (you approve)       │
   │                          │  5. Execute    (subprocess) ──────▶│
   │                          │  6. Clean up   (wipe temp script)  │
   │◀─────────────────────────┤                                    │
   │     stdout + stderr      │                                    │
```

---

## 📑 Table of Contents

- [Why Ghost Terminal](#why-ghost-terminal)
- [Quick Start](#quick-start)
- [Usage](#usage)
  - [Interactive Mode](#interactive-mode)
  - [One-Shot Mode](#one-shot-mode)
  - [Dry Run](#dry-run)
- [Example Session](#example-session)
- [CLI Reference](#cli-reference)
- [Interactive Commands](#interactive-commands)
- [Configuration](#configuration)
- [Safety Model](#safety-model)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Testing](#testing)
- [Contributing](#contributing)
- [License](#license)

---

## Why Ghost Terminal

| | Feature | What it does |
|---|---|---|
| 🧠 | **Local AI** | Runs entirely against your Ollama instance — nothing leaves your machine. |
| 🖥️ | **Environment-aware** | Detects Windows, WSL, Linux, and macOS, then adapts its prompt, shell, and paths. |
| 🧹 | **Strict sanitizer** | Extracts code from markdown fences, removes conversational fluff, validates Python syntax, preserves indentation. |
| 🛡️ | **Risk engine** | Scores destructive and high-risk patterns (`rm -rf`, `shutil.rmtree`, `eval`, `os.system`, encoded PowerShell, pipe-to-shell, …). |
| 🔐 | **Double confirmation** | High-risk scripts require typing `DELETE` in addition to `Y`. |
| 🧪 | **Dry-run mode** | Generate and inspect code + risk analysis without executing anything. |
| ⏱️ | **Timeouts everywhere** | Configurable limits for both the LLM request and script execution. |
| 🧽 | **Clean by design** | Unique temporary scripts are always deleted, even on failure or timeout. |

---

## Quick Start

### 1. Prerequisites

- **Python 3.10+**
- **[Ollama](https://ollama.com)** installed and running
- A code-capable model (recommended: `llama3`, `qwen2.5-coder`, or `codellama`)

```bash
ollama pull llama3
```

### 2. Install

```bash
git clone https://github.com/shafayat83/Ghost-Terminal.git
cd Ghost-Terminal

python -m venv .venv
# Windows:        .venv\Scripts\activate
# Linux/macOS/WSL: source .venv/bin/activate

pip install -r requirements.txt
```

> **Optional:** `send2trash` is included in `requirements.txt`. It lets generated Python scripts move files to the recycle bin instead of permanently deleting them.

### 3. Summon the ghost

```bash
python ghost.py
```

---

## Usage

### Interactive Mode

```bash
python ghost.py
```

```text
Ghost Terminal Online | Env: WINDOWS | Model: llama3
Ollama: http://localhost:11434
Type a request in natural language. 'exit' to quit, ':help' for commands.

Ghost $> find all pdfs in Downloads from this year
```

### One-Shot Mode

Pass your request as arguments and Ghost Terminal generates, confirms, executes, and exits:

```bash
python ghost.py "List the 10 largest files in this folder"
```

### Dry Run

Preview the generated script and its risk report without executing:

```bash
python ghost.py --dry-run "Delete all temporary files older than 7 days"
```

### Health Check

Verify Ollama is reachable and your model is installed:

```bash
python ghost.py --check
python ghost.py --list-models
```

### Pick a Model or Endpoint

```bash
python ghost.py --model qwen2.5-coder "Show disk usage per folder"
python ghost.py --base-url http://192.168.1.50:11434 "Print the current date"
```

---

## Example Session

```text
Ghost $> delete old build folders

[Ghost] Translating request via llama3...

======================================================================
[GHOST TERMINAL] EXECUTION CONFIRMATION
======================================================================
[WARN] POTENTIALLY DANGEROUS OPERATIONS DETECTED:

  1. Delete directory tree (pattern: 'shutil.rmtree')

  Overall Risk Score: 5/10
  [CRITICAL] DESTRUCTIVE OPERATION - Extra caution advised

[HINT] SAFER ALTERNATIVES:
  - Use 'send2trash' - Sends files to the trash/recycle bin (recoverable)
  - Use 'PowerShell Remove-Item -Confirm' - Prompts before deletion

----------------------------------------------------------------------
CODE TO EXECUTE:
----------------------------------------------------------------------
   1 | import send2trash
   2 | from pathlib import Path
   3 |
   4 | for folder in Path('.').glob('build'):
   5 |     if folder.is_dir():
   6 |         send2trash.send2trash(str(folder))
   7 |         print(f'Recycled: {folder}')
----------------------------------------------------------------------
Script Type: PYTHON
Risk Level: 5/10 (HIGH)

[CRITICAL] DESTRUCTIVE OPERATION - Execute anyway? (Y/N): y

[CRITICAL] DOUBLE CONFIRMATION REQUIRED
Type 'DELETE' to confirm destructive operation:
> DELETE

[OK] Double confirmation received
[OK] Execution confirmed

[Ghost] Executing (python)...

--- STDOUT ---
Recycled: build

[Ghost] Execution successful.
[Ghost] Temporary script deleted.
```

---

## CLI Reference

| Option | Description |
|---|---|
| `command ...` | Natural-language request to run once. Omit for interactive mode. |
| `-m, --model NAME` | Ollama model to use. Default: `llama3` (or `$GHOST_MODEL`). |
| `--base-url URL` | Ollama base URL. Default: `http://localhost:11434`. |
| `--timeout SECONDS` | LLM request timeout. Default: `60`. |
| `--exec-timeout SECONDS` | Generated script timeout. Default: `300`. |
| `-y, --yes` | Skip confirmation prompts. **Unsafe** — only for trusted prompts. |
| `--dry-run` | Generate and analyze code without executing it. |
| `--check` | Check Ollama connectivity and model availability, then exit. |
| `--list-models` | List installed Ollama models, then exit. |
| `--version` | Print the version and exit. |
| `-h, --help` | Show help. |

---

## Interactive Commands

| Command | Action |
|---|---|
| `exit`, `quit`, `q` | Leave Ghost Terminal |
| `:help` | Show in-session help |
| `:env` | Show detected OS, shell, path separator, and Python version |
| `:models` | List installed Ollama models |
| `:model <name>` | Switch the active model for the session |
| `:check` | Check Ollama connectivity and model availability |

---

## Configuration

Edit `config.py` or override at runtime with environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `GHOST_MODEL` | `llama3` | Default Ollama model |
| `GHOST_OLLAMA_HOST` | `localhost` | Ollama host |
| `GHOST_OLLAMA_PORT` | `11434` | Ollama port |
| `GHOST_OLLAMA_BASE_URL` | `http://localhost:11434` | Full base URL (overrides host/port) |
| `GHOST_OLLAMA_TIMEOUT` | `60` | LLM request timeout (seconds) |
| `GHOST_EXECUTION_TIMEOUT` | `300` | Script execution timeout (seconds) |
| `GHOST_MAX_CODE_LENGTH` | `50000` | Maximum generated code length (characters) |

Safety switches in `config.py`:

```python
REQUIRE_CONFIRMATION = True        # Always ask before running code
DOUBLE_CONFIRM_DESTRUCTIVE = True  # Require typed DELETE for high-risk scripts
```

---

## Safety Model

Ghost Terminal assumes AI-generated code can be wrong, sloppy, or dangerous. Every request passes through **five defensive layers**:

| Layer | What it protects against |
|---|---|
| **1. Prompt constraints** | Instructs the model to emit raw code only, use safe deletion (`send2trash`), and match your OS. |
| **2. Sanitizer** | Strips markdown fences and prose, truncates oversized output, validates Python syntax, and warns on suspicious output. |
| **3. Risk analyzer** | Case-insensitive pattern matching for destructive operations, shell execution, dynamic code (`eval`/`exec`), network uploads, encoded PowerShell, pipe-to-shell installs, and fork bombs. |
| **4. Human confirmation** | Displays numbered code and risk summary, requires `Y`, and requires typing `DELETE` for high-risk scripts (risk ≥ 5). |
| **5. Execution hygiene** | Runs in a subprocess with a configurable timeout, captures stdout/stderr safely, and always deletes the temporary script. |

### Detected patterns (examples)

| Category | Patterns |
|---|---|
| **File deletion** | `shutil.rmtree`, `os.remove`, `os.unlink`, `Path.unlink`, `rm -rf`, `Remove-Item`, `del /F`, `rd /S` |
| **System changes** | `format`, `mkfs`, `dd if=`, `shutdown`, `reboot`, `chmod 777` |
| **Code / shell execution** | `eval(`, `exec(`, `__import__`, `os.system`, `os.popen`, `subprocess.run` |
| **Network & injection** | `requests.post`, `socket.`, encoded PowerShell (`-EncodedCommand`), `curl … \| sh` |
| **File writes** | `open(..., "w"/"a")`, `Path.write_text`, `shutil.move`, `os.rename` |

> [!CAUTION]
> Ghost Terminal is a safety **gate**, not a sandbox. Generated code runs with your user privileges. Always read the script before confirming, keep backups of important data, and avoid `--yes` with untrusted prompts.

---

## Architecture

```text
┌────────────────────────────────────────────────────────────────────────┐
│                              ghost.py                                  │
│                     CLI · REPL · Orchestrator                          │
└───────┬───────────────────────────┬───────────────────────────┬────────┘
        │                           │                           │
        ▼                           ▼                           ▼
┌───────────────┐         ┌───────────────────┐       ┌──────────────────┐
│  Listener     │         │  Translator       │       │  Executor        │
│  REPL / CLI   │────────▶│  Ollama /api/gen  │──────▶│  subprocess      │
│  commands     │         │  system prompt    │       │  timeout + IO    │
└───────────────┘         └───────────────────┘       └────────┬─────────┘
                                  │                            │
                                  ▼                            ▼
                        ┌───────────────────┐       ┌──────────────────┐
                        │  CodeSanitizer    │       │  SafetyChecker   │
                        │  fences · prose   │       │  risk score      │
                        │  syntax · detect  │       │  confirm gate    │
                        └───────────────────┘       └──────────────────┘
                                  │
                                  ▼
                        ┌───────────────────┐
                        │  Environment      │
                        │  Windows/WSL/     │
                        │  Linux/macOS      │
                        └───────────────────┘
```

| Module | Responsibility |
|---|---|
| `ghost.py` | CLI parsing, interactive REPL, Ollama communication, confirmation flow, execution, cleanup |
| `config.py` | Central settings with environment-variable overrides and OS-specific system prompts |
| `utils/environment.py` | OS/WSL detection, path conversion, script extensions, subprocess command builder |
| `utils/sanitizer.py` | Markdown/prose stripping, syntax validation, length limits, script-type detection |
| `utils/safety.py` | Risk scoring, pattern library, safe alternatives, confirmation and double-confirmation gates |

---

## Project Structure

```text
Ghost-Terminal/
├── ghost.py                    # Orchestrator + CLI
├── config.py                   # Configuration & env-var overrides
├── requirements.txt            # requests, send2trash
├── utils/
│   ├── __init__.py
│   ├── environment.py          # OS/WSL detection & command builder
│   ├── sanitizer.py            # Code cleanup & validation
│   └── safety.py               # Risk analysis & confirmations
├── tests/
│   ├── test_ghost.py
│   ├── test_environment.py
│   ├── test_safety.py
│   └── test_sanitizer.py
├── scripts/                    # Temp script helper dir (gitignored except .gitkeep)
├── .github/workflows/ci.yml    # CI: Linux + Windows test matrix
├── .gitignore
├── LICENSE
└── README.md
```

---

## Testing

The test suite uses only the standard library (`unittest`) and mocks all network and subprocess calls — no Ollama instance required:

```bash
python -m unittest discover -s tests -v
```

CI runs the full suite on **Ubuntu** and **Windows** across Python **3.10, 3.12, and 3.13**.

---

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-idea`
3. Run the tests: `python -m unittest discover -s tests -v`
4. Commit with clear messages and open a pull request

Bug reports and feature ideas are welcome in [Issues](https://github.com/shafayat83/Ghost-Terminal/issues).

---

## License

Licensed under the **MIT License** — see [LICENSE](LICENSE) for details.

<div align="center">

**Ghost Terminal v2.0.0** · *Local. Transparent. Under your control.*

*Move at the speed of thought — without losing the safety brakes.*

</div>
