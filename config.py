"""
Ghost Terminal Configuration
============================
Central configuration for all Ghost Terminal settings.

Every value can be overridden with an environment variable (shown in the
comments) so you can customise behaviour without editing this file.
"""

import os
from pathlib import Path

# --- Project metadata -------------------------------------------------------
VERSION = "2.0.0"
PROJECT_ROOT = Path(__file__).resolve().parent


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


# --- Ollama API settings ----------------------------------------------------
OLLAMA_HOST = os.getenv("GHOST_OLLAMA_HOST", "localhost")
OLLAMA_PORT = _env_int("GHOST_OLLAMA_PORT", 11434)
OLLAMA_BASE_URL = os.getenv(
    "GHOST_OLLAMA_BASE_URL", f"http://{OLLAMA_HOST}:{OLLAMA_PORT}"
).rstrip("/")
OLLAMA_MODEL = os.getenv("GHOST_MODEL", "llama3")
OLLAMA_TIMEOUT = _env_float("GHOST_OLLAMA_TIMEOUT", 60.0)

# Backwards-compatible endpoint constants
OLLAMA_URL = f"{OLLAMA_BASE_URL}/api/generate"
OLLAMA_TAGS_URL = f"{OLLAMA_BASE_URL}/api/tags"

# --- Script generation settings --------------------------------------------
TEMP_SCRIPTS_DIR = "scripts"  # Relative to project root
TEMP_FILENAME = "temp_ghost_script"
PYTHON_SCRIPT_NAME = "temp_ghost_script.py"
BASH_SCRIPT_NAME = "temp_ghost_script.bat"  # Windows
WSL_SCRIPT_NAME = "temp_ghost_script.sh"  # WSL/Linux

# --- Safety settings --------------------------------------------------------
REQUIRE_CONFIRMATION = True  # Always ask before executing generated code
DOUBLE_CONFIRM_DESTRUCTIVE = True  # Require double confirmation for high-risk code

DESTRUCTIVE_ACTION_KEYWORDS = [
    "delete", "remove", "rm", "del", "rmdir",
    "shutil.rmtree", "os.remove", "os.unlink",
    "format", "destroy", "erase",
]

# --- Code generation settings ----------------------------------------------
MAX_CODE_LENGTH = _env_int("GHOST_MAX_CODE_LENGTH", 50000)
EXECUTION_TIMEOUT = _env_int("GHOST_EXECUTION_TIMEOUT", 300)  # seconds

# --- System prompt ----------------------------------------------------------
_SHELL_HINTS = {
    "WINDOWS": "PowerShell (preferred) or Python. Do NOT generate Bash scripts for native Windows.",
    "WSL": "Bash or Python. Use Linux paths (e.g. /mnt/c/... for Windows drives).",
    "LINUX": "Bash or Python.",
    "MACOS": "Bash (zsh-compatible) or Python.",
}


def build_system_prompt(os_type: str = "LINUX") -> str:
    """Build the system prompt for the detected operating environment."""
    shell_hint = _SHELL_HINTS.get(os_type, "Python or a shell appropriate for the OS.")
    return f"""You are 'Ghost Terminal', an Elite AI Systems Architect.
Translate the user's natural language request into raw, executable code for {os_type}.

STRICT CONSTRAINTS:
1. Output ONLY raw code. NO markdown fences, NO explanations, NO intro text.
2. Target shell/language: {shell_hint}
3. Default to Python for complex logic, or the native shell for simple OS tasks.
4. For file deletion, ALWAYS use safe deletion methods:
   - Python: use 'send2trash.send2trash(path)' if available.
   - PowerShell: use 'Remove-Item' with confirmation, never force-delete silently.
   - Bash: move files to a trash/backup directory instead of 'rm -rf'.
5. Ensure paths and commands are correct for {os_type}.
6. Include error handling and print meaningful results to stdout.
7. Never fabricate command output. If a task is impossible, print a clear error and exit(1).

OUTPUT FORMAT:
- Just the raw code, nothing else.
"""


# Kept for backwards compatibility. Prefer build_system_prompt(os_type).
SYSTEM_PROMPT = build_system_prompt()
