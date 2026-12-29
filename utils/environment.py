r"""
Environment Detector Module
===========================
Detects the operating environment (Windows Native, WSL, Linux, macOS) and
provides appropriate path handling and shell execution commands.

WHY THIS MATTERS:
- Windows uses backslashes (\) and drive letters (C:\)
- WSL uses forward slashes (/) and Linux-style paths (/mnt/c/)
- Shell commands differ: PowerShell/CMD vs Bash
- Ghost Terminal adapts its prompts and executor to the current environment.
"""

import os
import sys
import shutil
import platform
from pathlib import Path
from typing import List, Optional


class EnvironmentDetector:
    """Detects the current execution environment and builds run commands."""

    def __init__(self):
        self.platform_system = platform.system()
        self.platform_release = platform.release()

        self.is_wsl = self._detect_wsl()
        self.is_windows = self.platform_system == "Windows" and not self.is_wsl
        self.is_linux = self.platform_system == "Linux" and not self.is_wsl
        self.is_macos = self.platform_system == "Darwin"

        self.shell = self._get_default_shell()
        self.path_separator = self._get_path_separator()

    # ---------------------------------------------------------------- detection
    def _detect_wsl(self) -> bool:
        """Detect whether we are running inside Windows Subsystem for Linux."""
        if self.platform_system != "Linux":
            return False

        if 'microsoft' in self.platform_release.lower() or 'wsl' in self.platform_release.lower():
            return True

        try:
            with open('/proc/version', 'r', encoding='utf-8', errors='ignore') as handle:
                if 'microsoft' in handle.read().lower():
                    return True
        except OSError:
            pass

        return any(var in os.environ for var in ('WSL_DISTRO_NAME', 'WSL_INTEROP'))

    def _get_default_shell(self) -> str:
        """Return the preferred shell executable name for this environment."""
        if self.is_windows:
            return 'powershell'
        if self.is_wsl or self.is_linux or self.is_macos:
            return 'bash'
        return 'sh'

    def _get_path_separator(self) -> str:
        return '\\' if self.is_windows else '/'

    @property
    def os_type(self) -> str:
        """Upper-case environment label used in prompts and the UI."""
        if self.is_wsl:
            return "WSL"
        if self.is_windows:
            return "WINDOWS"
        if self.is_macos:
            return "MACOS"
        if self.is_linux:
            return "LINUX"
        return "UNKNOWN"

    # ------------------------------------------------------------------ helpers
    def get_script_extension(self, script_type: str = 'python') -> str:
        """Return the file extension for a script type."""
        extensions = {
            'python': '.py',
            'batch': '.bat' if self.is_windows else '.sh',
            'bash': '.sh',
            'powershell': '.ps1',
        }
        return extensions.get(script_type, '.txt')

    def convert_path_for_environment(self, path: str) -> str:
        r"""
        Convert a path between Windows and WSL formats.

        Examples:
            WSL:     C:\Users\me  -> /mnt/c/Users/me
            Windows: /mnt/c/Users -> C:\Users
        """
        path_str = str(path)

        if self.is_wsl:
            if len(path_str) >= 2 and path_str[1] == ':':
                drive = path_str[0].lower()
                rest = path_str[2:].replace('\\', '/').lstrip('/')
                return f'/mnt/{drive}/{rest}'
            return path_str

        if self.is_windows:
            if path_str.startswith('/mnt/'):
                parts = path_str.split('/')
                if len(parts) >= 3:
                    drive = parts[2].upper()
                    rest = '\\'.join(parts[3:])
                    return f'{drive}:\\{rest}'
            return path_str

        return path_str

    def get_temp_dir(self) -> Path:
        """Return (and create) the project's temporary scripts directory."""
        temp_dir = Path(__file__).resolve().parent.parent / 'scripts'
        temp_dir.mkdir(parents=True, exist_ok=True)
        return temp_dir

    def get_ollama_command(self) -> str:
        """Return a curl command prefix suitable for this environment."""
        if self.is_windows:
            return 'curl.exe -s'
        return 'curl -s'

    def build_execution_command(self, script_path, script_type: str = 'python',
                                python_executable: Optional[str] = None) -> List[str]:
        """
        Build the subprocess command list used to execute a generated script.

        Args:
            script_path: Path to the temporary script file.
            script_type: 'python', 'bash', or 'powershell'.
            python_executable: Interpreter for Python scripts (default: sys.executable).

        Returns:
            List[str]: Command ready for subprocess.run().
        """
        script_path = str(script_path)
        script_type = (script_type or 'python').lower()

        if script_type == 'python':
            return [python_executable or sys.executable, script_path]

        if script_type == 'powershell':
            exe = 'powershell'
            if not self.is_windows:
                exe = shutil.which('pwsh') or shutil.which('powershell') or 'pwsh'
            return [exe, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', script_path]

        if script_type == 'bash':
            exe = shutil.which('bash') if self.is_windows else (shutil.which('bash') or 'bash')
            if self.is_windows and not exe:
                # No bash available natively; best effort through WSL/Git Bash
                exe = 'bash'
            return [exe, script_path]

        # Fallback: execute with the default shell
        if self.is_windows:
            return ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', script_path]
        return ['sh', script_path]

    def describe_environment(self) -> str:
        """Return a human-readable multi-line description of the environment."""
        return (
            f"Environment: {self.os_type}\n"
            f"  Platform: {self.platform_system} {self.platform_release}\n"
            f"  Shell: {self.shell}\n"
            f"  Path Separator: '{self.path_separator}'\n"
            f"  Python: {sys.version.split()[0]}"
        )


def get_environment() -> EnvironmentDetector:
    """Create and return an EnvironmentDetector instance."""
    return EnvironmentDetector()
