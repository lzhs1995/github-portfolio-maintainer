"""Use only isolated directories. Exercise the native exchange on supported hosts."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import portfolio_install as mod


def tree(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file()}


@unittest.skipUnless(sys.platform == 'darwin' or sys.platform.startswith('linux'), 'macOS or Linux')
class InstallTests(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.target = self.work/'active'
        self.state = self.work/'private history'
        self.release = self.work/'version 甲'
        for i, folder in enumerate((self.target, self.release)):
            folder.mkdir()
            (folder/'SKILL.md').write_text(f'# Example {i}\n', encoding='utf-8')
            (folder/'scripts').mkdir()
            (folder/'scripts/run.py').write_text('print(1)\n', encoding='utf-8')
            (folder/'scripts/run.py').chmod(0o755)
        (self.target/'old').write_bytes(b'archived')
        (self.release/'new').write_bytes(b'new')
        self.expected = tree(self.target)
        self.after = tree(self.release)
        self.client = self.work/'agent'
        self.client.symlink_to(self.target, target_is_directory=True)
        self.link = self.client.lstat().st_ino

    def install(self):
        return mod.install(self.release, self.target, self.state, self.expected)

    def rollback(self):
        return mod.rollback(self.target, self.state)

    def check(self, wanted):
        self.assertEqual(self.client.lstat().st_ino, self.link)
        self.assertEqual(self.client.resolve(), self.target)
        self.assertEqual(tree(self.client), wanted)
        self.assertEqual(tree(self.target), wanted)
        self.assertEqual((self.target/'scripts/run.py').stat().st_mode & 0o777, 0o755)

    def test_install_and_rollback_keep_client_and_original_directory(self):
        inode = self.target.stat().st_ino
        first = self.install()
        self.check(self.after)
        self.assertEqual(first['active'], self.after)
        backup = Path(first['backup'])
        self.assertTrue(backup.is_relative_to(self.state))
        self.assertEqual(tree(backup), self.expected)
        self.assertEqual(backup.stat().st_ino, inode)
        restored = self.rollback()
        self.assertEqual(restored['active'], self.expected)
        self.assertEqual(restored['depth'], 0)
        self.assertEqual(self.target.stat().st_ino, inode)
        self.check(self.expected)
        self.assertEqual(tree(backup), self.after)
        with self.assertRaises(RuntimeError):
            self.rollback()

    def test_ordered_rollbacks_and_repeat_install(self):
        self.install()
        with self.assertRaises(RuntimeError):
            mod.install(self.release, self.target, self.state, self.after)
        (self.release/'SKILL.md').write_bytes(b'# next')
        follow = mod.install(self.release, self.target, self.state, self.after)
        self.assertEqual(follow['depth'], 2)
        self.check(tree(self.release))
        self.rollback()
        self.check(self.after)
        self.rollback()
        self.check(self.expected)

    def test_install_refuses_modified_input_or_current_version(self):
        (self.target/'old').write_bytes(b'edit')
        with self.assertRaises(RuntimeError):
            self.install()
        self.assertEqual((self.target/'old').read_bytes(), b'edit')
        (self.target/'old').write_bytes(b'archived')
        real = mod.shutil.copytree
        def changing(*args, **kwargs):
            result = real(*args, **kwargs)
            (self.release/'new').write_bytes(b'changed')
            return result
        with patch.object(mod.shutil, 'copytree', side_effect=changing), self.assertRaises(RuntimeError):
            self.install()
        self.check(self.expected)

    def test_rollback_refuses_backup_or_active_drift(self):
        first = self.install()
        backup = Path(first['backup'])
        (backup/'old').write_bytes(b'edited')
        with self.assertRaises(RuntimeError):
            self.rollback()
        self.check(self.after)
        (backup/'old').write_bytes(b'archived')
        (self.target/'scripts/run.py').chmod(0o644)
        with self.assertRaises(RuntimeError):
            self.rollback()
        (self.target/'scripts/run.py').chmod(0o755)
        (self.target/'additional').write_bytes(b'edit')
        with self.assertRaises(RuntimeError):
            self.rollback()
        self.assertEqual((self.target/'additional').read_bytes(), b'edit')

    def test_reject_repository_metadata_symlinks_and_overlapping_paths(self):
        for source, target, state in [(self.release, self.client, self.state),
                                      (self.release, self.target, self.target/'state'),
                                      (self.target, self.target, self.state),
                                      (self.release, self.target, self.release/'state')]:
            with self.assertRaises(RuntimeError):
                mod.install(source, target, state, self.expected)
        link = self.release/'link'
        link.symlink_to(self.target)
        with self.assertRaises(RuntimeError):
            self.install()
        link.unlink()
        (self.release/'.git').mkdir()
        with self.assertRaises(RuntimeError):
            self.install()
        self.check(self.expected)

    def test_lock_and_unavailable_exchange(self):
        with mod._locked(self.target, self.state), self.assertRaises(BlockingIOError):
            self.install()
        with patch.object(mod.sys, 'platform', 'unsupported'), self.assertRaises(RuntimeError):
            self.install()
        self.check(self.expected)
        self.install()
        self.check(self.after)

    def test_interrupted_swap_in_both_directions(self):
        real = mod._exchange
        def interrupt(a, b):
            real(a, b)
            mod._exchange = real
            raise KeyboardInterrupt()
        for operation, expected in [(self.install, self.expected), (self.rollback, self.after)]:
            with patch.object(mod, '_exchange', interrupt), self.assertRaises(KeyboardInterrupt):
                operation()
            self.check(expected)
            operation()
        self.check(self.expected)

    def test_process_exit_between_swap_and_receipt(self):
        code = '''import os,sys
from pathlib import Path
import portfolio_install as m
source,target,state = map(Path,sys.argv[1:])
real = m._exchange
def interrupt(a,b):
    real(a,b)
    os._exit(77)
m._exchange = interrupt
m.install(source,target,state,m._snapshot(target)['files'])'''
        result = subprocess.run([sys.executable, '-B', '-c', code, self.release, self.target, self.state],
                                cwd=Path(mod.__file__).parent, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 77, result.stderr)
        self.check(self.after)
        self.install()
        self.check(self.after)
        self.rollback()
        self.check(self.expected)

    def test_cli_reads_active_receipt(self):
        receipt = self.work/'receipt.json'
        receipt.write_text(json.dumps({'active': self.expected}), encoding='utf-8')
        for action, extra, wanted in [('install', ['--source', self.release, '--expected', receipt], self.after),
                                      ('rollback', [], self.expected)]:
            result = subprocess.run([sys.executable, '-B', mod.__file__, action, '--target', self.target,
                                     '--state', self.state, *extra], capture_output=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)['active'], wanted)
            self.check(wanted)


if __name__ == '__main__':
    unittest.main()
