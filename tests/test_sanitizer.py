import unittest

from utils.sanitizer import CodeSanitizer, sanitize_code


class TestCodeSanitizer(unittest.TestCase):
    def setUp(self):
        self.sanitizer = CodeSanitizer()

    # ------------------------------------------------------------- markdown
    def test_extracts_fenced_python_block_and_drops_prose(self):
        raw = (
            "Sure, here is the code:\n"
            "```python\n"
            "import os\n"
            "print(os.getcwd())\n"
            "```\n"
            "This script prints the current directory."
        )
        cleaned = self.sanitizer.sanitize(raw, 'python')
        self.assertEqual(cleaned, "import os\nprint(os.getcwd())")

    def test_extracts_generic_fence(self):
        raw = "```\nprint('hello')\n```"
        self.assertEqual(self.sanitizer.sanitize(raw), "print('hello')")

    def test_prefers_fence_matching_script_type(self):
        raw = (
            "```bash\n"
            "echo shell\n"
            "```\n"
            "```python\n"
            "print('python')\n"
            "```"
        )
        cleaned = self.sanitizer.sanitize(raw, 'python')
        self.assertEqual(cleaned, "print('python')")

    def test_unclosed_fence_is_recovered(self):
        raw = "Here is the script:\n```python\nprint('recovered')\n"
        cleaned = self.sanitizer.sanitize(raw, 'python')
        self.assertEqual(cleaned, "print('recovered')")

    def test_removes_stray_inline_backticks(self):
        raw = "```python print('inline')```"
        cleaned = self.sanitizer.sanitize(raw, 'python')
        self.assertNotIn('```', cleaned)
        self.assertIn("print('inline')", cleaned)

    # ---------------------------------------------------------------- prose
    def test_removes_leading_and_trailing_explanatory_lines(self):
        raw = (
            "Here is the code you requested:\n"
            "x = 1\n"
            "print(x)\n"
            "I hope this helps!\n"
            "Let me know if you need anything else."
        )
        cleaned = self.sanitizer.sanitize(raw, 'python')
        self.assertEqual(cleaned, "x = 1\nprint(x)")

    def test_preserves_blank_lines_and_indentation(self):
        raw = "def f():\n    x = 1\n\n    return x\n"
        cleaned = self.sanitizer.sanitize(raw, 'python')
        self.assertEqual(cleaned, "def f():\n    x = 1\n\n    return x")

    # ------------------------------------------------------------- validation
    def test_empty_code_raises(self):
        with self.assertRaises(ValueError):
            self.sanitizer.sanitize("   \n  ")

    def test_code_only_prose_raises(self):
        with self.assertRaises(ValueError):
            self.sanitizer.sanitize("```python\n\n```", 'python')

    def test_truncates_and_warns_when_too_long(self):
        sanitizer = CodeSanitizer(max_length=10)
        cleaned = sanitizer.sanitize("x = 123456789012345", 'python')
        self.assertLessEqual(len(cleaned), 10)
        self.assertTrue(any('maximum length' in w for w in sanitizer.get_warnings()))

    def test_python_syntax_error_warns_but_returns_code(self):
        cleaned = self.sanitizer.sanitize("def broken(:\n    pass", 'python')
        self.assertIn('def broken(:', cleaned)
        self.assertTrue(any('syntax error' in w for w in self.sanitizer.get_warnings()))

    def test_warnings_reset_between_runs(self):
        self.sanitizer.sanitize("def broken(:\n    pass", 'python')
        self.assertTrue(self.sanitizer.get_warnings())
        self.sanitizer.sanitize("print('ok')", 'python')
        self.assertEqual(self.sanitizer.get_warnings(), [])

    # --------------------------------------------------------------- detection
    def test_detect_python(self):
        code = "#!/usr/bin/env python3\nimport os\ndef main():\n    print(os.getcwd())\n"
        self.assertEqual(self.sanitizer.detect_script_type(code), 'python')

    def test_detect_powershell(self):
        code = "Get-ChildItem -Path . | ForEach-Object { Write-Host $_.Name }"
        self.assertEqual(self.sanitizer.detect_script_type(code), 'powershell')

    def test_detect_bash(self):
        code = "#!/bin/bash\necho hello\nls -la | grep txt"
        self.assertEqual(self.sanitizer.detect_script_type(code), 'bash')

    def test_detect_bash_simple_commands(self):
        self.assertEqual(self.sanitizer.detect_script_type("echo hello\necho world"), 'bash')

    def test_detect_defaults_to_python(self):
        self.assertEqual(self.sanitizer.detect_script_type("unknown gibberish"), 'python')

    def test_convenience_function(self):
        code, warnings = sanitize_code("```python\nprint(1)\n```", 'python')
        self.assertEqual(code, "print(1)")
        self.assertEqual(warnings, [])


if __name__ == '__main__':
    unittest.main()
