"""
Safety Checker Module
=====================
Implements safety protocols for dynamically generated code execution.

SECURITY FEATURES:
1. Detects destructive / high-risk operations (file deletion, shell injection,
   network uploads, encoded commands, etc.).
2. Calculates a risk score and flags destructive operations.
3. Requires explicit user confirmation, with a typed double-confirmation
   gate for high-risk scripts.
4. Suggests safer alternatives (e.g. send2trash).

The confirmation loop is the last line of defence: no code executes without
passing through it (unless the caller explicitly opts out with --yes).
"""

import re
from typing import Dict, List, Optional, Tuple
from pathlib import Path


class SafetyChecker:
    """Analyzes code for dangerous operations and enforces confirmation."""

    # Literal patterns (matched case-insensitively) with risk level 1-5.
    DESTRUCTIVE_PATTERNS: Dict[str, Tuple[str, int]] = {
        # File deletion - HIGH RISK
        'shutil.rmtree': ('Delete directory tree', 5),
        'os.remove': ('Delete file', 4),
        'os.unlink': ('Delete file (unlink)', 4),
        'os.rmdir': ('Remove directory', 4),
        'path.unlink': ('Delete file (Path)', 4),
        'path.rmdir': ('Remove directory (Path)', 4),
        '.unlink(': ('Delete file (unlink)', 4),
        'rm -rf': ('Force delete (Unix)', 5),
        'rm -fr': ('Force delete (Unix)', 5),
        'rm -r': ('Recursive delete (Unix)', 4),
        'remove-item': ('File removal (PowerShell)', 4),
        'remove-item -recurse -force': ('Force delete (PowerShell)', 5),
        'del /f': ('Force delete (CMD)', 4),
        'del /q': ('Quiet delete (CMD)', 4),
        'del /s': ('Recursive delete (CMD)', 4),
        'rd /s': ('Remove directory (CMD)', 4),
        'rmdir /s': ('Remove directory (CMD)', 4),

        # System modifications - HIGH RISK
        'format ': ('Format drive (CMD)', 5),
        'mkfs': ('Format filesystem', 5),
        'dd if=': ('Raw disk write', 5),
        'chmod 777': ('Unsafe permissions (world-writable)', 3),
        'shutdown': ('Shutdown system', 4),
        'reboot': ('Reboot system', 4),
        'subprocess.call': ('Execute system command', 3),
        'subprocess.run': ('Execute system command', 3),
        'subprocess.popen': ('Execute system command', 3),
        'os.system': ('Execute shell command', 4),
        'os.popen': ('Execute shell command', 4),
        'eval(': ('Evaluate dynamic code', 5),
        'exec(': ('Execute dynamic code', 5),
        '__import__': ('Dynamic import', 4),

        # Network operations - MEDIUM RISK
        'requests.post': ('HTTP POST request', 3),
        'socket.': ('Network socket operation', 3),
        'urllib.request': ('URL request', 2),

        # File system - LOW/MEDIUM RISK
        'shutil.move': ('Move/rename file', 2),
        'shutil.copy': ('Copy file', 1),
        'os.rename': ('Rename file', 2),
        'os.makedirs': ('Create directory', 1),
        'path.write_text': ('Write to file', 2),

        # Environment - MEDIUM RISK
        'os.environ': ('Environment variable access', 3),
        'os.putenv': ('Set environment variable', 4),
    }

    # Regex patterns for things that cannot be expressed as a simple literal.
    REGEX_PATTERNS: Dict[str, Tuple[str, int]] = {
        r'open\s*\([^)\n]*,\s*["\'][wax][b+]?["\']': ('Open file for writing', 2),
        r'\b(?:powershell|pwsh)\b[^\n]*-(?:enc|encodedcommand)\b': ('Encoded PowerShell command', 5),
        r'\b(?:curl|wget)\b[^|\n]*\|\s*(?:ba)?sh\b': ('Pipe remote script to shell', 5),
        r':\(\)\s*\{\s*:\|:&\s*\};:': ('Fork bomb', 5),
    }

    SAFE_DELETION_SUGGESTIONS = {
        'send2trash': 'Sends files to the trash/recycle bin (recoverable)',
        'PowerShell Remove-Item -Confirm': 'Prompts before deletion',
        'shutil.move to backup': 'Move to a backup folder instead of deleting',
    }

    def __init__(self, require_confirmation: bool = True,
                 double_confirm_destructive: bool = True):
        """
        Args:
            require_confirmation: Always ask Y/N before execution.
            double_confirm_destructive: Require typed confirmation for high-risk code.
        """
        self.require_confirmation = require_confirmation
        self.double_confirm_destructive = double_confirm_destructive
        self.detected_patterns: List[dict] = []
        self.risk_score = 0
        self.is_destructive = False

    # ----------------------------------------------------------------- analysis
    def analyze(self, code: str, script_type: str = 'python') -> dict:
        """
        Scan code for dangerous patterns and calculate an overall risk score.

        Args:
            code: Code to analyze.
            script_type: 'python', 'bash', or 'powershell'.

        Returns:
            dict with risk_score (0-10), is_destructive, detected_patterns,
            requires_double_confirm, and safe_to_execute.
        """
        self.detected_patterns = []
        self.risk_score = 0
        self.is_destructive = False

        seen = set()

        def record(pattern: str, description: str, base_risk: int) -> None:
            key = pattern.lower()
            if key in seen:
                return
            seen.add(key)
            self.detected_patterns.append({
                'pattern': pattern,
                'description': description,
                'base_risk': base_risk,
            })
            self.risk_score += base_risk
            if base_risk >= 4:
                self.is_destructive = True

        for pattern, (description, base_risk) in self.DESTRUCTIVE_PATTERNS.items():
            if self._pattern_in_code(pattern, code, script_type):
                record(pattern, description, base_risk)

        for pattern, (description, base_risk) in self.REGEX_PATTERNS.items():
            if re.search(pattern, code, re.IGNORECASE | re.MULTILINE):
                record(pattern, description, base_risk)

        self.risk_score = min(self.risk_score, 10)

        requires_double_confirm = (
            self.double_confirm_destructive
            and self.is_destructive
            and self.risk_score >= 5
        )

        return {
            'risk_score': self.risk_score,
            'is_destructive': self.is_destructive,
            'detected_patterns': self.detected_patterns,
            'requires_double_confirm': requires_double_confirm,
            'safe_to_execute': self.risk_score < 3,
        }

    def _pattern_in_code(self, pattern: str, code: str, script_type: str = 'python') -> bool:
        """Case-insensitive literal substring match."""
        return pattern.lower() in (code or '').lower()

    # ------------------------------------------------------------------ reports
    def get_risk_summary(self) -> str:
        """Return a human-readable risk summary."""
        if not self.detected_patterns:
            return "[OK] No dangerous patterns detected"

        lines = ["[WARN] POTENTIALLY DANGEROUS OPERATIONS DETECTED:", ""]
        for i, info in enumerate(self.detected_patterns, 1):
            lines.append(
                f"  {i}. {info['description']} (pattern: '{info['pattern']}')"
            )
        lines.append("")
        lines.append(f"  Overall Risk Score: {self.risk_score}/10")
        if self.is_destructive:
            lines.append("  [CRITICAL] DESTRUCTIVE OPERATION - Extra caution advised")
        return '\n'.join(lines)

    def get_safe_alternatives(self) -> List[str]:
        """Suggest safer alternatives for any detected deletion patterns."""
        suggestions: List[str] = []
        for info in self.detected_patterns:
            pattern = info['pattern'].lower()
            if any(word in pattern for word in
                   ('remove', 'unlink', 'rmdir', 'rmtree', 'rm ', 'del ', 'rd /')):
                for safe_method, description in self.SAFE_DELETION_SUGGESTIONS.items():
                    line = f"  - Use '{safe_method}' - {description}"
                    if line not in suggestions:
                        suggestions.append(line)
        return suggestions

    # ------------------------------------------------------------- confirmation
    def confirm_execution(self, code: str, script_type: str = 'python',
                          double_confirm: bool = False) -> bool:
        """
        Show the code, risk analysis, and ask for explicit confirmation.

        Returns:
            bool: True only if the user confirms (twice when double_confirm=True).
        """
        analysis = self.analyze(code, script_type)

        print("\n" + "=" * 70)
        print("[GHOST TERMINAL] EXECUTION CONFIRMATION")
        print("=" * 70)
        print(self.get_risk_summary())

        if self.is_destructive:
            alternatives = self.get_safe_alternatives()
            if alternatives:
                print("\n[HINT] SAFER ALTERNATIVES:")
                for suggestion in alternatives:
                    print(suggestion)

        print("\n" + "-" * 70)
        print("CODE TO EXECUTE:")
        print("-" * 70)
        for i, line in enumerate(code.split('\n'), 1):
            print(f"{i:4d} | {line}")
        print("-" * 70)
        level = 'HIGH' if self.risk_score >= 5 else 'MEDIUM' if self.risk_score >= 3 else 'LOW'
        print(f"Script Type: {script_type.upper()}")
        print(f"Risk Level: {self.risk_score}/10 ({level})")
        print()

        prompt = ("[CRITICAL] DESTRUCTIVE OPERATION - Execute anyway? (Y/N): "
                  if double_confirm else "Execute this script? (Y/N): ")
        try:
            response = input(prompt).strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\n[CANCEL] Execution cancelled (no input received)")
            return False

        if response not in ('y', 'yes'):
            print("\n[CANCEL] Execution cancelled by user")
            return False

        if double_confirm:
            print("\n[CRITICAL] DOUBLE CONFIRMATION REQUIRED")
            print("Type 'DELETE' to confirm destructive operation:")
            try:
                double_response = input("> ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n[CANCEL] Execution cancelled - double confirmation failed")
                return False
            if double_response != 'DELETE':
                print("\n[CANCEL] Execution cancelled - double confirmation failed")
                return False
            print("\n[OK] Double confirmation received")

        print("\n[OK] Execution confirmed")
        return True

    def confirm_safe_deletion(self, file_path: str) -> bool:
        """Extra confirmation helper with details about a path to be deleted."""
        print("\n" + "=" * 70)
        print("[FILE DELETION] CONFIRMATION")
        print("=" * 70)

        path = Path(file_path)
        if path.exists():
            if path.is_file():
                print(f"  File: {file_path}")
                print(f"  Size: {path.stat().st_size:,} bytes")
            elif path.is_dir():
                item_count = sum(1 for _ in path.rglob('*'))
                print(f"  Directory: {file_path}")
                print(f"  Contains: {item_count} items")
        else:
            print(f"  [WARN] Path does not exist: {file_path}")

        print("\n[WARN] This operation may be IRREVERSIBLE")
        print("Recommended: Use send2trash for recoverable deletion\n")

        try:
            response = input("Proceed with deletion? (Y/N): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return False
        return response in ('y', 'yes')


def check_and_confirm(code: str, script_type: str = 'python',
                      require_double: bool = False) -> Tuple[bool, dict]:
    """Analyze code and run the confirmation gate in one call."""
    checker = SafetyChecker()
    analysis = checker.analyze(code, script_type)
    double = require_double or analysis['requires_double_confirm']
    confirmed = checker.confirm_execution(code, script_type, double_confirm=double)
    return confirmed, analysis
