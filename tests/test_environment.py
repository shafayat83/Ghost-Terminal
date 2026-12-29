import sys
import unittest

from utils.environment import EnvironmentDetector, get_environment


class TestEnvironmentDetector(unittest.TestCase):
    def setUp(self):
        self.env = EnvironmentDetector()

    def test_os_type_is_recognised(self):
        self.assertIn(self.env.os_type, ('WINDOWS', 'WSL', 'LINUX', 'MACOS', 'UNKNOWN'))

    def test_flags_are_mutually_exclusive(self):
        flags = [self.env.is_wsl, self.env.is_windows, self.env.is_linux, self.env.is_macos]
        self.assertLessEqual(sum(flags), 1)

    def test_script_extensions(self):
        self.assertEqual(self.env.get_script_extension('python'), '.py')
        self.assertEqual(self.env.get_script_extension('bash'), '.sh')
        self.assertEqual(self.env.get_script_extension('powershell'), '.ps1')
        expected_batch = '.bat' if self.env.is_windows else '.sh'
        self.assertEqual(self.env.get_script_extension('batch'), expected_batch)

    def test_windows_path_conversion_to_wsl(self):
        env = EnvironmentDetector()
        env.is_wsl = True
        env.is_windows = False
        self.assertEqual(
            env.convert_path_for_environment(r'C:\Users\alice\file.txt'),
            '/mnt/c/Users/alice/file.txt',
        )

    def test_wsl_path_conversion_to_windows(self):
        env = EnvironmentDetector()
        env.is_wsl = False
        env.is_windows = True
        self.assertEqual(
            env.convert_path_for_environment('/mnt/c/Users/alice/file.txt'),
            'C:\\Users\\alice\\file.txt',
        )

    def test_unix_path_unchanged_on_posix(self):
        env = EnvironmentDetector()
        env.is_wsl = False
        env.is_windows = False
        self.assertEqual(env.convert_path_for_environment('/home/alice/x'), '/home/alice/x')

    def test_build_python_command(self):
        cmd = self.env.build_execution_command('/tmp/script.py', 'python')
        self.assertEqual(cmd[0], sys.executable)
        self.assertEqual(cmd[1], '/tmp/script.py')
        self.assertEqual(len(cmd), 2)

    def test_build_powershell_command(self):
        cmd = self.env.build_execution_command('/tmp/script.ps1', 'powershell')
        self.assertIn('-ExecutionPolicy', cmd)
        self.assertIn('Bypass', cmd)
        self.assertEqual(cmd[-1], '/tmp/script.ps1')

    def test_build_bash_command(self):
        cmd = self.env.build_execution_command('/tmp/script.sh', 'bash')
        self.assertEqual(cmd[-1], '/tmp/script.sh')
        self.assertEqual(len(cmd), 2)

    def test_describe_environment(self):
        description = self.env.describe_environment()
        self.assertIn('Environment:', description)
        self.assertIn('Python:', description)

    def test_get_temp_dir_exists(self):
        temp_dir = self.env.get_temp_dir()
        self.assertTrue(temp_dir.exists())
        self.assertTrue(temp_dir.is_dir())

    def test_convenience_factory(self):
        self.assertIsInstance(get_environment(), EnvironmentDetector)


if __name__ == '__main__':
    unittest.main()
