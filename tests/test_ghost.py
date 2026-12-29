import io
import subprocess
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import MagicMock, patch

import requests

import ghost


class FakeResponse:
    def __init__(self, status_code=200, json_data=None, text=''):
        self.status_code = status_code
        self._json = json_data if json_data is not None else {}
        self.text = text

    def json(self):
        return self._json

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError(f"HTTP {self.status_code}")


class TestGhostTerminal(unittest.TestCase):
    def setUp(self):
        self.terminal = ghost.GhostTerminal(model='llama3', base_url='http://localhost:11434')

    # ------------------------------------------------------------- translation
    @patch('ghost.requests.post')
    def test_translate_success_sanitizes_code(self, mock_post):
        mock_post.return_value = FakeResponse(
            200, {"response": "```python\nprint('hello')\n```"})
        with redirect_stdout(io.StringIO()):
            code = self.terminal.translate_request("say hello")
        self.assertEqual(code, "print('hello')")
        payload = mock_post.call_args.kwargs['json']
        self.assertEqual(payload['model'], 'llama3')
        self.assertFalse(payload['stream'])
        self.assertIn('say hello', payload['prompt'])
        self.assertIn(self.terminal.os_type, payload['prompt'])

    @patch('ghost.requests.post', side_effect=requests.exceptions.ConnectionError)
    def test_translate_connection_error(self, mock_post):
        out = io.StringIO()
        with redirect_stdout(out):
            code = self.terminal.translate_request("say hello")
        self.assertIsNone(code)
        self.assertIn('Could not connect to Ollama', out.getvalue())

    @patch('ghost.requests.post')
    def test_translate_model_not_found(self, mock_post):
        mock_post.return_value = FakeResponse(404, text="model not found")
        out = io.StringIO()
        with redirect_stdout(out):
            code = self.terminal.translate_request("say hello")
        self.assertIsNone(code)
        self.assertIn('ollama pull llama3', out.getvalue())

    @patch('ghost.requests.post')
    def test_translate_empty_response(self, mock_post):
        mock_post.return_value = FakeResponse(200, {"response": "   "})
        out = io.StringIO()
        with redirect_stdout(out):
            code = self.terminal.translate_request("say hello")
        self.assertIsNone(code)
        self.assertIn('empty response', out.getvalue())

    @patch('ghost.requests.post')
    def test_translate_invalid_json(self, mock_post):
        response = MagicMock()
        response.status_code = 200
        response.raise_for_status.return_value = None
        response.json.side_effect = ValueError("bad json")
        mock_post.return_value = response
        out = io.StringIO()
        with redirect_stdout(out):
            code = self.terminal.translate_request("say hello")
        self.assertIsNone(code)
        self.assertIn('invalid JSON', out.getvalue())

    def test_translate_empty_input(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertIsNone(self.terminal.translate_request("   "))
        self.assertIn('Empty request', out.getvalue())

    # --------------------------------------------------------------- models
    @patch('ghost.requests.get')
    def test_list_models(self, mock_get):
        mock_get.return_value = FakeResponse(
            200, {"models": [{"name": "llama3:latest"}, {"name": "codellama:7b"}]})
        self.assertEqual(self.terminal.list_models(), ['llama3:latest', 'codellama:7b'])

    @patch('ghost.requests.get', side_effect=requests.exceptions.ConnectionError)
    def test_list_models_connection_error(self, mock_get):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(self.terminal.list_models(), [])
        self.assertIn('Could not connect', out.getvalue())

    @patch('ghost.requests.get')
    def test_check_connection_ready(self, mock_get):
        mock_get.return_value = FakeResponse(200, {"models": [{"name": "llama3:latest"}]})
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertTrue(self.terminal.check_connection())
        self.assertIn("Model 'llama3' is ready", out.getvalue())

    @patch('ghost.requests.get')
    def test_check_connection_missing_model(self, mock_get):
        mock_get.return_value = FakeResponse(200, {"models": [{"name": "other:latest"}]})
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertTrue(self.terminal.check_connection())
        self.assertIn('is not installed', out.getvalue())

    @patch('ghost.requests.get', side_effect=requests.exceptions.ConnectionError)
    def test_check_connection_offline(self, mock_get):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertFalse(self.terminal.check_connection())
        self.assertIn('Could not connect', out.getvalue())

    # ---------------------------------------------------------- script typing
    def test_resolve_script_types(self):
        self.assertEqual(self.terminal._resolve_script_type("import os\nprint(1)"), 'python')
        self.assertEqual(self.terminal._resolve_script_type("#!/bin/bash\necho hi"), 'bash')

    def test_resolve_bash_on_windows_becomes_powershell(self):
        terminal = ghost.GhostTerminal()
        terminal.env.is_windows = True
        self.assertEqual(terminal._resolve_script_type("echo hello"), 'powershell')
        self.assertEqual(terminal._resolve_script_type("#!/bin/bash\necho hi"), 'bash')

    # -------------------------------------------------------------- execution
    @patch('ghost.subprocess.run')
    def test_execute_python_script_cleans_up_temp_file(self, mock_run):
        mock_run.return_value = subprocess.CompletedProcess(
            args=['python'], returncode=0, stdout='hello\n', stderr='')
        out = io.StringIO()
        with redirect_stdout(out):
            ok = self.terminal.execute_script("print('hello')", auto_confirm=True)
        self.assertTrue(ok)
        self.assertIn('hello', out.getvalue())
        self.assertIn('Temporary script deleted', out.getvalue())
        cmd = mock_run.call_args.args[0]
        temp_path = Path(cmd[1])
        self.assertFalse(temp_path.exists())
        self.assertEqual(temp_path.suffix, '.py')

    @patch('ghost.subprocess.run')
    def test_execute_nonzero_exit_returns_false(self, mock_run):
        mock_run.return_value = subprocess.CompletedProcess(
            args=['python'], returncode=2, stdout='', stderr='boom\n')
        out = io.StringIO()
        with redirect_stdout(out):
            ok = self.terminal.execute_script("print('x')", auto_confirm=True)
        self.assertFalse(ok)
        self.assertIn('boom', out.getvalue())
        self.assertIn('return code 2', out.getvalue())

    @patch('ghost.subprocess.run')
    def test_execute_timeout_returns_false(self, mock_run):
        mock_run.side_effect = subprocess.TimeoutExpired(cmd=['python'], timeout=1)
        out = io.StringIO()
        with redirect_stdout(out):
            ok = self.terminal.execute_script("import time\ntime.sleep(5)", auto_confirm=True)
        self.assertFalse(ok)
        self.assertIn('timed out', out.getvalue())

    @patch('ghost.subprocess.run')
    def test_execute_declined_does_not_run(self, mock_run):
        with patch('builtins.input', return_value='n'):
            out = io.StringIO()
            with redirect_stdout(out):
                ok = self.terminal.execute_script("print('hello')")
        self.assertFalse(ok)
        mock_run.assert_not_called()
        self.assertIn('cancelled', out.getvalue())

    @patch('ghost.subprocess.run')
    def test_dry_run_does_not_execute(self, mock_run):
        terminal = ghost.GhostTerminal(dry_run=True)
        out = io.StringIO()
        with redirect_stdout(out):
            ok = terminal.execute_script("print('hello')")
        self.assertTrue(ok)
        mock_run.assert_not_called()
        self.assertIn('DRY RUN', out.getvalue())

    @patch('ghost.subprocess.run')
    def test_empty_code_returns_false(self, mock_run):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertFalse(self.terminal.execute_script(None))
            self.assertFalse(self.terminal.execute_script("   "))
        mock_run.assert_not_called()

    @patch('ghost.subprocess.run')
    def test_missing_interpreter_returns_false(self, mock_run):
        mock_run.side_effect = FileNotFoundError("no such file")
        out = io.StringIO()
        with redirect_stdout(out):
            ok = self.terminal.execute_script("print('hi')", auto_confirm=True)
        self.assertFalse(ok)
        self.assertIn('interpreter was not found', out.getvalue())

    def test_strip_markdown_compat(self):
        self.assertEqual(
            self.terminal.strip_markdown("```python\nprint('x')\n```"),
            "print('x')",
        )

    # -------------------------------------------------------------------- CLI
    @patch('ghost.requests.get')
    def test_main_list_models(self, mock_get):
        mock_get.return_value = FakeResponse(200, {"models": [{"name": "llama3:latest"}]})
        out = io.StringIO()
        with redirect_stdout(out):
            code = ghost.main(["--list-models"])
        self.assertEqual(code, 0)
        self.assertIn('llama3:latest', out.getvalue())

    @patch('ghost.requests.get', side_effect=requests.exceptions.ConnectionError)
    def test_main_check_offline(self, mock_get):
        out = io.StringIO()
        with redirect_stdout(out):
            code = ghost.main(["--check"])
        self.assertEqual(code, 1)

    @patch('ghost.GhostTerminal.translate_request', return_value="print('hi')")
    @patch('ghost.GhostTerminal.execute_script', return_value=True)
    def test_main_single_command(self, mock_execute, mock_translate):
        out = io.StringIO()
        with redirect_stdout(out):
            code = ghost.main(["--dry-run", "say", "hi"])
        self.assertEqual(code, 0)
        mock_translate.assert_called_once_with("say hi")
        mock_execute.assert_called_once_with("print('hi')")


if __name__ == '__main__':
    unittest.main()
