"""Adversarial tests for the db-hygiene-audit hook and installer."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HOOK = REPO / 'hooks' / 'pre-push-audit.sh'
INSTALL = REPO / 'install.sh'


def env_for(root: Path) -> dict[str, str]:
    env = os.environ.copy()
    env['TMPDIR'] = str(root / 'tmp')
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    (root / 'tmp').mkdir(parents=True, exist_ok=True)
    return env


def run_cmd(args: list[str], cwd: Path, env: dict[str, str] | None = None):
    return subprocess.run(args, cwd=str(cwd), env=env, capture_output=True, text=True, timeout=30)


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        self.env = env_for(self.root)
        subprocess.run(['git', 'init', '-q', str(self.repo)], check=True, env=self.env)
        self.addCleanup(self.tmp.cleanup)

    def run_install(self, *args: str, script: Path | None = None):
        return run_cmd(['bash', str(script or INSTALL), *args], self.repo, env=self.env)

    def test_install_and_status_in_temp_repo(self):
        result = self.run_install('install')
        combined = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, combined)
        hook = self.repo / '.git' / 'hooks' / 'pre-push'
        self.assertTrue(hook.is_file())
        self.assertTrue(os.access(hook, os.X_OK))
        self.assertEqual(hook.read_bytes(), HOOK.read_bytes())
        leftovers = [p.name for p in (self.repo / '.git' / 'hooks').iterdir() if p.name.startswith('.pre-push.')]
        self.assertEqual(leftovers, [])
        status = self.run_install('status')
        self.assertEqual(status.returncode, 0, status.stdout + status.stderr)
        self.assertIn('installed:', status.stdout)

    def test_install_refuses_symlink_hook_without_touching_target(self):
        outside = self.root / 'outside'
        outside.mkdir()
        victim = outside / 'victim'
        victim.write_text('KEEP_ME\n', encoding='utf-8')
        hooks = self.repo / '.git' / 'hooks'
        hooks.mkdir(parents=True, exist_ok=True)
        hook = hooks / 'pre-push'
        if hook.exists() or hook.is_symlink():
            hook.unlink()
        hook.symlink_to(victim)
        result = self.run_install('install')
        combined = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, combined)
        self.assertNotIn('Traceback', combined)
        self.assertIn('symbolic link', combined)
        self.assertEqual(victim.read_text(encoding='utf-8'), 'KEEP_ME\n')
        self.assertTrue(hook.is_symlink())
        self.assertEqual(list(hooks.glob('pre-push.backup.*')), [])

    def test_install_refuses_symlink_hooks_directory(self):
        outside = self.root / 'outside-hooks'
        outside.mkdir()
        hooks = self.repo / '.git' / 'hooks'
        if hooks.is_symlink() or hooks.is_file():
            hooks.unlink()
        elif hooks.is_dir():
            for child in hooks.iterdir():
                child.unlink()
            hooks.rmdir()
        hooks.symlink_to(outside, target_is_directory=True)
        result = self.run_install('install')
        combined = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, combined)
        self.assertNotIn('Traceback', combined)
        self.assertIn('symbolic link', combined)
        self.assertFalse((outside / 'pre-push').exists())

    def test_install_rejects_extra_argument(self):
        result = self.run_install('install', 'extra')
        combined = result.stdout + result.stderr
        self.assertEqual(result.returncode, 2, combined)
        self.assertIn('usage:', combined)
        self.assertNotIn('Traceback', combined)
        self.assertFalse((self.repo / '.git' / 'hooks' / 'pre-push').exists())

    def test_missing_source_error_does_not_echo_local_path(self):
        tool = self.root / 'tool'
        tool.mkdir()
        copied = tool / 'install.sh'
        copied.write_text(INSTALL.read_text(encoding='utf-8'), encoding='utf-8')
        result = self.run_install('install', script=copied)
        combined = result.stdout + result.stderr
        self.assertEqual(result.returncode, 1, combined)
        self.assertIn('not found', combined)
        self.assertNotIn(str(self.root), combined)
        self.assertNotIn('Traceback', combined)

    def test_uninstall_does_not_restore_symlink_backup(self):
        hooks = self.repo / '.git' / 'hooks'
        hooks.mkdir(parents=True, exist_ok=True)
        (hooks / 'pre-push').write_text('# old hook\n', encoding='utf-8')
        outside = self.root / 'outside'
        outside.mkdir()
        victim = outside / 'victim'
        victim.write_text('EVIL_BACKUP\n', encoding='utf-8')
        (hooks / 'pre-push.backup.20260101000000').symlink_to(victim)
        result = self.run_install('uninstall')
        combined = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, combined)
        self.assertFalse((hooks / 'pre-push').exists())
        self.assertEqual(victim.read_text(encoding='utf-8'), 'EVIL_BACKUP\n')


class HookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        self.env = env_for(self.root)
        subprocess.run(['git', 'init', '-q', str(self.repo)], check=True, env=self.env)
        subprocess.run(
            ['git', '-C', str(self.repo), '-c', 'user.name=Test', '-c', 'user.email=test@example.com',
             'commit', '--allow-empty', '-q', '-m', 'init'],
            check=True, env=self.env,
        )
        self.addCleanup(self.tmp.cleanup)

    def run_hook(self, *args: str, env: dict[str, str] | None = None):
        return run_cmd(['bash', str(HOOK), *args], self.repo, env=env or self.env)

    def test_unknown_argument_refused_plainly(self):
        result = self.run_hook('--bogus-SECRET=1')
        combined = result.stdout + result.stderr
        self.assertEqual(result.returncode, 2, combined)
        self.assertTrue(combined.strip().startswith('Error:'), combined)
        self.assertEqual(len(combined.strip().splitlines()), 1, combined)
        self.assertIn('usage:', combined)
        self.assertNotIn('SECRET', combined)
        self.assertNotIn('audit summary', combined)
        self.assertNotIn('Traceback', combined)

    def test_log_symlink_not_written(self):
        outside = self.root / 'outside'
        outside.mkdir()
        victim = outside / 'victim'
        victim.write_text('KEEP_LOG\n', encoding='utf-8')
        log_link = self.repo / '.git' / 'pre-push-audit.log'
        log_link.symlink_to(victim)
        env = dict(self.env)
        env['PRE_PUSH_AUDIT_SKIP_TESTS'] = '1'
        env['PRE_PUSH_AUDIT_SKIP_LINT'] = '1'
        result = self.run_hook('--check', env=env)
        combined = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, combined)
        self.assertIn('symbolic link', combined)
        self.assertEqual(victim.read_text(encoding='utf-8'), 'KEEP_LOG\n')
        self.assertNotIn('Traceback', combined)

    def test_bad_tmpdir_gives_plain_error(self):
        env = dict(self.env)
        env['TMPDIR'] = str(self.root / 'missing-tmp')
        env['PRE_PUSH_AUDIT_SKIP_TESTS'] = '1'
        env['PRE_PUSH_AUDIT_SKIP_LINT'] = '1'
        result = self.run_hook('--check', env=env)
        combined = result.stdout + result.stderr
        self.assertEqual(result.returncode, 1, combined)
        self.assertEqual(len(combined.strip().splitlines()), 1, combined)
        self.assertTrue(combined.strip().startswith('Error:'), combined)
        self.assertNotIn('mktemp', combined)
        self.assertNotIn('Traceback', combined)
        self.assertNotIn('audit summary', combined)

    def test_symlinked_config_not_sourced(self):
        outside = self.root / 'outside'
        outside.mkdir()
        victim = self.root / 'config-ran'
        script = outside / 'config.sh'
        script.write_text(f'touch "{victim}"\n', encoding='utf-8')
        script.chmod(0o644)
        (self.repo / '.pre-push-audit.conf').symlink_to(script)
        env = dict(self.env)
        env['PRE_PUSH_AUDIT_SKIP_TESTS'] = '1'
        env['PRE_PUSH_AUDIT_SKIP_LINT'] = '1'
        result = self.run_hook('--check', env=env)
        combined = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, combined)
        self.assertFalse(victim.exists())
        self.assertIn('world-writable', combined)


if __name__ == '__main__':
    unittest.main()
