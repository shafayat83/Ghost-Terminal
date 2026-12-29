"""
Ghost Terminal - OS-Level AI Entity
==================================
An AI Systems Architect tool that translates natural language commands into
dynamically generated, locally executed scripts using a local Ollama model.

ARCHITECTURE:
1. The Listener    - Captures natural language intent from the user.
2. The Translator  - Consults a local Ollama API with a constrained system prompt.
3. The Generator   - Extracts raw executable code (Python/Bash/PowerShell).
4. The Safety Gate - Analyzes risk and requires explicit user confirmation.
5. The Executor    - Runs code via subprocess and captures output.
6. The Cleaner     - Removes temporary script files after execution.

Author: Ghost Terminal Project
License: MIT
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List, Optional

import requests

import config
from utils.environment import EnvironmentDetector
from utils.safety import SafetyChecker
from utils.sanitizer import CodeSanitizer


class GhostTerminal:
    """
    Main orchestrator for Ghost Terminal.

    Handles the loop: Listen -> Translate -> Sanitize -> Confirm -> Execute -> Clean.
    """

    def __init__(self, model: Optional[str] = None,
                 base_url: Optional[str] = None,
                 timeout: Optional[float] = None,
                 execution_timeout: Optional[int] = None,
                 auto_confirm: bool = False,
                 dry_run: bool = False):
        self.model = model or config.OLLAMA_MODEL
        self.base_url = (base_url or config.OLLAMA_BASE_URL).rstrip('/')
        self.generate_url = f"{self.base_url}/api/generate"
        self.tags_url = f"{self.base_url}/api/tags"
        self.timeout = timeout if timeout is not None else config.OLLAMA_TIMEOUT
        self.execution_timeout = (
            execution_timeout if execution_timeout is not None else config.EXECUTION_TIMEOUT
        )
        self.auto_confirm = auto_confirm
        self.dry_run = dry_run

        self.env = EnvironmentDetector()
        self.os_type = self.env.os_type
        self.sanitizer = CodeSanitizer(max_length=config.MAX_CODE_LENGTH)
        self.safety = SafetyChecker(
            require_confirmation=config.REQUIRE_CONFIRMATION,
            double_confirm_destructive=config.DOUBLE_CONFIRM_DESTRUCTIVE,
        )
        self.system_prompt = config.build_system_prompt(self.os_type)

    # ------------------------------------------------------------- translation
    def translate_request(self, user_input: str) -> Optional[str]:
        """Ask the local Ollama model for code and return sanitized source."""
        if not user_input or not user_input.strip():
            print("[Ghost] Empty request.")
            return None

        payload = {
            "model": self.model,
            "prompt": f"{self.system_prompt}\nUser Request: {user_input}\nCode:",
            "stream": False,
            "options": {"temperature": 0.1},
        }

        print(f"\n[Ghost] Translating request via {self.model}...")
        try:
            response = requests.post(self.generate_url, json=payload, timeout=self.timeout)
        except requests.exceptions.ConnectionError:
            print(f"ERROR: Could not connect to Ollama at {self.base_url}. Is it running? (ollama serve)")
            return None
        except requests.exceptions.Timeout:
            print(f"ERROR: Ollama did not respond within {self.timeout:g}s.")
            return None
        except requests.exceptions.RequestException as exc:
            print(f"ERROR: Request to Ollama failed: {exc}")
            return None

        if response.status_code == 404:
            print(
                f"ERROR: Model '{self.model}' was not found in Ollama. "
                f"Install it with: ollama pull {self.model}"
            )
            return None

        try:
            response.raise_for_status()
            data = response.json()
        except requests.exceptions.HTTPError as exc:
            detail = (response.text or "").strip()[:300]
            print(f"ERROR: Ollama returned HTTP {response.status_code}: {exc}")
            if detail:
                print(f"       {detail}")
            return None
        except ValueError:
            print("ERROR: Ollama returned an invalid JSON response.")
            return None

        raw_output = data.get("response", "")
        if not raw_output or not raw_output.strip():
            print("[Ghost] Ollama returned an empty response.")
            return None

        raw_type = self.sanitizer.detect_script_type(raw_output)
        try:
            cleaned = self.sanitizer.sanitize(raw_output, raw_type)
        except ValueError as exc:
            print(f"[Ghost] Failed to sanitize generated code: {exc}")
            return None

        for warning in self.sanitizer.get_warnings():
            print(f"[Ghost] Warning: {warning}")

        return cleaned

    # ------------------------------------------------------------- model utils
    def _fetch_models(self) -> Optional[List[str]]:
        """Return installed model names, or None if Ollama cannot be reached."""
        try:
            response = requests.get(self.tags_url, timeout=min(self.timeout, 10))
            response.raise_for_status()
            data = response.json()
            return [
                m.get("name") or m.get("model")
                for m in data.get("models", [])
                if m.get("name") or m.get("model")
            ]
        except requests.exceptions.ConnectionError:
            print(f"ERROR: Could not connect to Ollama at {self.base_url}. Is it running? (ollama serve)")
        except requests.exceptions.Timeout:
            print("ERROR: Timed out while contacting Ollama.")
        except requests.exceptions.RequestException as exc:
            print(f"ERROR: Could not list Ollama models: {exc}")
        except ValueError:
            print("ERROR: Ollama returned an invalid JSON response.")
        return None

    def list_models(self) -> List[str]:
        """Return installed models (empty list on failure)."""
        return self._fetch_models() or []

    def _model_installed(self, models: List[str]) -> bool:
        wanted = self.model.lower()
        for name in models:
            base = name.lower().split(':', 1)[0]
            if name.lower() == wanted or base == wanted:
                return True
        return False

    def check_connection(self) -> bool:
        """Verify Ollama is reachable and the configured model is installed."""
        models = self._fetch_models()
        if models is None:
            return False

        print(f"[Ghost] Connected to Ollama at {self.base_url}")
        if models:
            print(f"[Ghost] Installed models: {', '.join(models)}")
        else:
            print("[Ghost] No models are installed yet. Run: ollama pull " + self.model)

        if not self._model_installed(models):
            print(f"[Ghost] WARNING: Model '{self.model}' is not installed. Run: ollama pull {self.model}")
        else:
            print(f"[Ghost] Model '{self.model}' is ready.")
        return True

    # -------------------------------------------------------------- script type
    def _resolve_script_type(self, code: str) -> str:
        """Detect script type from source and adapt to the current environment."""
        script_type = self.sanitizer.detect_script_type(code)
        if self.env.is_windows and script_type == 'bash':
            stripped = code.lstrip()
            # PowerShell has no shebang convention; commands like echo/ls work there.
            if not stripped.startswith('#!') and not re.search(r'\b(?:fi|done|esac)\b', code):
                script_type = 'powershell'
        return script_type

    # ----------------------------------------------------------------- display
    @staticmethod
    def _print_code(code: str, script_type: str) -> None:
        print("\n" + "=" * 60)
        print(f" GENERATED CODE ({script_type.upper()}) ".center(60, "="))
        print("=" * 60)
        for i, line in enumerate(code.split('\n'), 1):
            print(f"{i:4d} | {line}")
        print("=" * 60)

    # --------------------------------------------------------------- execution
    def execute_script(self, code: Optional[str], script_type: Optional[str] = None,
                       auto_confirm: Optional[bool] = None) -> bool:
        """
        Confirm, execute, and clean up a generated script.

        Returns:
            bool: True if the script executed successfully (or dry-run succeeded).
        """
        auto = self.auto_confirm if auto_confirm is None else auto_confirm

        if not code or not str(code).strip():
            print("[Ghost] Failed to generate code.")
            return False

        code = code.strip()
        script_type = (script_type or self._resolve_script_type(code)).lower()
        analysis = self.safety.analyze(code, script_type)

        if self.dry_run:
            print("\n[Ghost] DRY RUN - the script will NOT be executed.")
            print(self.safety.get_risk_summary())
            self._print_code(code, script_type)
            print(f"Target Environment: {self.os_type}")
            return True

        if self.safety.require_confirmation and not auto:
            confirmed = self.safety.confirm_execution(
                code, script_type,
                double_confirm=bool(analysis['requires_double_confirm']),
            )
            if not confirmed:
                print("[Ghost] Execution cancelled.")
                return False
        else:
            if auto and self.safety.require_confirmation:
                print("\n[Ghost] WARNING: confirmation bypassed (--yes).")
            self._print_code(code, script_type)
            print(self.safety.get_risk_summary())
            print(f"\nTarget Environment: {self.os_type}")

        script_path = None
        try:
            suffix = self.env.get_script_extension(script_type)
            fd, temp_name = tempfile.mkstemp(prefix="ghost_", suffix=suffix)
            script_path = Path(temp_name)
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(code)

            cmd = self.env.build_execution_command(script_path, script_type)
            print(f"\n[Ghost] Executing ({script_type})...")
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.execution_timeout,
                cwd=str(Path.cwd()),
            )

            if result.stdout:
                print(f"\n--- STDOUT ---\n{result.stdout.rstrip()}")
            if result.stderr:
                print(f"\n--- STDERR ---\n{result.stderr.rstrip()}")

            if result.returncode == 0:
                print("\n[Ghost] Execution successful.")
                return True

            print(f"\n[Ghost] Execution failed with return code {result.returncode}")
            return False

        except subprocess.TimeoutExpired as exc:
            print(f"\n[Ghost] Execution timed out after {self.execution_timeout}s.")
            if exc.stdout:
                print(f"--- PARTIAL STDOUT ---\n{exc.stdout}")
            if exc.stderr:
                print(f"--- PARTIAL STDERR ---\n{exc.stderr}")
            return False
        except FileNotFoundError as exc:
            print(f"\n[Ghost] Required interpreter was not found: {exc}")
            return False
        except KeyboardInterrupt:
            print("\n[Ghost] Execution interrupted by user.")
            return False
        except Exception as exc:  # pragma: no cover - defensive catch-all
            print(f"\n[Ghost] Runtime error: {exc}")
            return False
        finally:
            if script_path is not None:
                try:
                    script_path.unlink(missing_ok=True)
                    print("[Ghost] Temporary script deleted.")
                except OSError as exc:
                    print(f"[Ghost] Warning: could not delete temporary script: {exc}")

    # -------------------------------------------------------------- interfaces
    def run_listener(self) -> None:
        """Interactive REPL loop for natural language requests."""
        print(f"\nGhost Terminal Online | Env: {self.os_type} | Model: {self.model}")
        print(f"Ollama: {self.base_url}")
        if self.dry_run:
            print("Mode: DRY RUN (scripts are shown but never executed)")
        if self.auto_confirm:
            print("Mode: AUTO-CONFIRM (--yes enabled)")
        print("Type a request in natural language. 'exit' to quit, ':help' for commands.")

        while True:
            try:
                user_input = input("\nGhost $> ").strip()
            except (KeyboardInterrupt, EOFError):
                print("\n[Ghost] Ghost Terminal offline.")
                break

            if not user_input:
                continue

            lowered = user_input.lower()

            if lowered in ('exit', 'quit', 'q', ':exit', ':quit'):
                print("[Ghost] Ghost Terminal offline.")
                break

            if lowered in ('help', ':help', '?'):
                self._print_help()
                continue

            if lowered == ':env':
                print(self.env.describe_environment())
                continue

            if lowered == ':models':
                models = self._fetch_models()
                if models is not None:
                    if models:
                        for name in models:
                            print(f"  - {name}")
                    else:
                        print("  (no models installed)")
                continue

            if lowered == ':check':
                self.check_connection()
                continue

            if lowered.startswith(':model '):
                new_model = user_input.split(None, 1)[1].strip()
                if new_model:
                    self.model = new_model
                    print(f"[Ghost] Model switched to '{self.model}'.")
                else:
                    print("[Ghost] Usage: :model <name>")
                continue

            if lowered.startswith(':'):
                print(f"[Ghost] Unknown command '{user_input}'. Type ':help' for commands.")
                continue

            code = self.translate_request(user_input)
            if code:
                self.execute_script(code)

    @staticmethod
    def _print_help() -> None:
        print(
            "\nCommands:\n"
            "  exit, quit, q    Leave Ghost Terminal\n"
            "  :help            Show this help\n"
            "  :env             Show detected environment details\n"
            "  :models          List installed Ollama models\n"
            "  :model <name>    Switch the active model\n"
            "  :check           Check Ollama connectivity and model availability\n"
        )

    def strip_markdown(self, text: str) -> str:
        """Backwards-compatible helper: return sanitized code from LLM output."""
        script_type = self._resolve_script_type(text or '')
        try:
            return self.sanitizer.sanitize(text, script_type)
        except ValueError:
            return ""


# ---------------------------------------------------------------------- CLI
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ghost",
        description="Ghost Terminal - translate natural language into locally executed scripts.",
    )
    parser.add_argument(
        "command", nargs="*",
        help="Natural-language command to run once. Omit for interactive mode.",
    )
    parser.add_argument(
        "-m", "--model", default=None,
        help=f"Ollama model to use (default: {config.OLLAMA_MODEL})",
    )
    parser.add_argument(
        "--base-url", default=None,
        help=f"Ollama base URL (default: {config.OLLAMA_BASE_URL})",
    )
    parser.add_argument(
        "--timeout", type=float, default=None,
        help=f"Ollama request timeout in seconds (default: {config.OLLAMA_TIMEOUT:g})",
    )
    parser.add_argument(
        "--exec-timeout", type=int, default=None,
        help=f"Script execution timeout in seconds (default: {config.EXECUTION_TIMEOUT})",
    )
    parser.add_argument(
        "-y", "--yes", action="store_true",
        help="Skip confirmation prompts (UNSAFE - use only with trusted prompts)",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Generate and analyze code without executing it",
    )
    parser.add_argument(
        "--check", action="store_true",
        help="Check Ollama connectivity and model availability, then exit",
    )
    parser.add_argument(
        "--list-models", action="store_true",
        help="List installed Ollama models, then exit",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {config.VERSION}",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    terminal = GhostTerminal(
        model=args.model,
        base_url=args.base_url,
        timeout=args.timeout,
        execution_timeout=args.exec_timeout,
        auto_confirm=args.yes,
        dry_run=args.dry_run,
    )

    if args.list_models:
        models = terminal._fetch_models()
        if models is None:
            return 1
        if not models:
            print("No models installed. Run: ollama pull " + terminal.model)
            return 0
        for name in models:
            print(name)
        return 0

    if args.check:
        return 0 if terminal.check_connection() else 1

    if args.command:
        command = " ".join(args.command).strip()
        if not command:
            parser.error("command cannot be empty")
        generated_code = terminal.translate_request(command)
        if not generated_code:
            return 1
        return 0 if terminal.execute_script(generated_code) else 1

    terminal.run_listener()
    return 0


if __name__ == "__main__":
    sys.exit(main())
