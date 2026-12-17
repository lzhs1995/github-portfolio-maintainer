"""Replace a local skill from a trusted, unpacked release. Python 3.11+, macOS/Linux.

Use one dedicated state directory on the target filesystem, outside the skill.
The expected manifest must come from the previously verified installation.
Keep this program available outside the target to support rollback. The caller
is responsible for validating release authenticity before invoking install().
"""
import argparse
from contextlib import contextmanager
import ctypes
import fcntl
from hashlib import file_digest
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile


def _require(ok, message):
    if not ok:
        raise RuntimeError(message)


def _directory(path, *, existing=True):
    path = Path(path).absolute()
    _require(not path.is_symlink() and '..' not in path.parts, f'Unsafe directory {path}')
    canonical = path.resolve(strict=existing)
    _require(canonical.parent != canonical and (not existing or canonical.is_dir()),
             f'Expected a directory at {path}')
    return canonical


def _separate(*paths):
    for i, first in enumerate(paths):
        for second in paths[i+1:]:
            _require(not first.is_relative_to(second) and not second.is_relative_to(first),
                     'Source, target and state must be separate directories')


def _snapshot(root):
    """Hash regular files and include permissions and empty directories for drift checks."""
    _require(root.is_dir() and root.resolve() == root, f'Unsafe tree {root}')
    modes, hashes = {}, {}
    for current, dirs, files in os.walk(root, onerror=_propagate):
        for leaf in [*dirs, *files]:
            path = Path(current, leaf)
            key = path.relative_to(root).as_posix()
            info = path.lstat()
            mode = info.st_mode
            _require(leaf.casefold() != '.git' and not mode & (stat.S_ISUID | stat.S_ISGID),
                     f'Unexpected repository metadata or mode at {key}')
            _require(stat.S_ISDIR(mode) if leaf in dirs else stat.S_ISREG(mode) and info.st_nlink == 1,
                     f'Expected plain files and directories at {key}')
            modes[key] = mode
            if stat.S_ISREG(mode):
                with path.open('rb') as stream:
                    hashes[key] = file_digest(stream, 'sha256').hexdigest()
    _require('SKILL.md' in hashes and (root/'SKILL.md').stat().st_size > 0, 'Missing SKILL.md')
    _require(len(set(k.casefold() for k in modes)) == len(modes), 'Ambiguous file names')
    return dict(files=hashes, modes=modes, root_mode=root.stat().st_mode)


def _propagate(error):
    raise error


def _exchange(first, second):
    """Both names must exist. Fail closed on filesystems without atomic exchange."""
    libc = ctypes.CDLL(None, use_errno=True)
    if sys.platform == 'darwin' and hasattr(libc, 'renamex_np'):
        fn = libc.renamex_np
        fn.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
        args = (os.fsencode(first), os.fsencode(second), 2)  # RENAME_SWAP
    elif sys.platform.startswith('linux') and hasattr(libc, 'renameat2'):
        fn = libc.renameat2
        fn.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
        args = (-100, os.fsencode(first), -100, os.fsencode(second), 2)  # AT_FDCWD, RENAME_EXCHANGE
    else:
        raise RuntimeError('Atomic directory exchange is unavailable')
    fn.restype = ctypes.c_int
    if fn(*args) != 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code))


def _save(state, value):
    with tempfile.NamedTemporaryFile(mode='w', dir=state, encoding='utf-8', delete=False) as out:
        json.dump(value, out, sort_keys=True, ensure_ascii=False, indent=2)
        out.write('\n')
        out.flush()
        os.fsync(out.fileno())
    os.replace(out.name, state/'history.json')


def _identity(path):
    _require(path.is_dir() and path.resolve(strict=True) == path, 'Unexpected directory identity')
    info = path.stat()
    return [info.st_dev, info.st_ino]


def _backup(state, name):
    _require(isinstance(name, str) and re.fullmatch('version-[a-z0-9_]+', name), 'Invalid backup name')
    return state/name/'backup'


def _recover(target, state, history):
    """Undo an interrupted exchange before any subsequent operation."""
    pending = history.get('pending')
    if pending is None:
        return
    stage = _backup(state, pending['name'])
    ids = [_identity(target), _identity(stage)]
    prior = pending['identities']
    if ids == prior[::-1]:
        _require(_snapshot(target) == pending['after'], 'Installed tree changed during recovery. Inspect both trees.')
        _exchange(target, stage)
    _require([_identity(target), _identity(stage)] == prior, 'Recovery requires inspection of both trees')
    history.pop('pending')
    _save(state, history)


@contextmanager
def _locked(target, state):
    _separate(target, state)
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    _require(state.resolve() == state and state.stat().st_dev == target.stat().st_dev,
             'State and target must share a filesystem')
    _require(state.stat().st_uid == os.geteuid() and not state.stat().st_mode & 0o022,
             'Use an owner-controlled state directory')
    fd = os.open(state/'install.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'r+b') as lock:
        info = os.fstat(fd)
        _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'Invalid lock file')
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        path = state/'history.json'
        _require(not path.is_symlink(), 'Unexpected history link')
        if path.exists():
            _require(path.is_file(), 'Expected a regular history file')
            history = json.loads(path.read_text(encoding='utf-8'))
            _require(history['target'] == str(target) and history['format'] == 1, 'State belongs to another target')
            _recover(target, state, history)
        else:
            _require(all(p.name == 'install.lock' for p in state.iterdir()), 'Use a new dedicated state folder')
            history = dict(format=1, target=str(target), stack=[])
        yield history


def _apply(target, state, history, entry, undo=False):
    stage = _backup(state, entry['name'])
    before, after = entry['before'], entry['after']
    if undo:
        before, after = after, before
    identities = [_identity(target), _identity(stage)]
    pending = dict(name=entry['name'], after=after, identities=identities)
    _save(state, dict(history, pending=pending))
    stack = history['stack'][:-1] if undo else [*history['stack'], entry]
    final = dict(history, stack=stack, current=after)
    try:
        _require(_snapshot(stage) == after and _snapshot(target) == before, 'Tree changed before exchange')
        _require([_identity(target), _identity(stage)] == identities, 'Directory replaced before exchange')
        _exchange(target, stage)
        _require([_identity(target), _identity(stage)] == identities[::-1], 'Directory replaced during exchange')
        _require(_snapshot(stage) == before and _snapshot(target) == after, 'Tree changed during exchange')
        _save(state, final)
    except BaseException:
        # A signal may arrive after either atomic rename, including the history update.
        _recover(target, state, json.loads((state/'history.json').read_text(encoding='utf-8')))
        raise
    return dict(status='PASS', action='rollback' if undo else 'install', target=str(target),
                state=str(state), backup=str(stage), before=before['files'], active=after['files'], depth=len(stack))


def install(source: Path, target: Path, state: Path, expected: dict[str, str]) -> dict:
    """Install one release. expected describes all files of the CURRENT target."""
    source, target, state = _directory(source), _directory(target), _directory(state, existing=False)
    _separate(source, target, state)
    with _locked(target, state) as history:
        before = _snapshot(target)
        _require(before['files'] == expected and history.get('current', before) == before,
                 'Current installation differs from its verified manifest')
        after = _snapshot(source)
        _require(before != after, 'Release already installed')
        if not (state/'history.json').exists():
            _save(state, dict(history, current=before))
        version = Path(tempfile.mkdtemp(prefix='version-', dir=state))
        stage = version/'backup'
        shutil.copytree(source, stage, symlinks=True)
        _require(_snapshot(stage) == after == _snapshot(source), 'Source changed during staging')
        return _apply(target, state, history, dict(name=version.name, before=before, after=after))


def rollback(target: Path, state: Path) -> dict:
    """Restore the last verified tree. Keep the superseded release in the same archive slot."""
    target, state = _directory(target), _directory(state)
    with _locked(target, state) as history:
        _require(history['stack'], 'No installed version to roll back')
        entry = history['stack'][-1]
        _require(history.get('current') == entry['after'], 'Unexpected version history')
        return _apply(target, state, history, entry, undo=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='action', required=True)
    for op in ['install', 'rollback']:
        p = subs.add_parser(op)
        p.add_argument('--target', type=Path, required=True)
        p.add_argument('--state', type=Path, required=True)
        if op == 'install':
            p.add_argument('--source', type=Path, required=True)
            p.add_argument('--expected', type=Path, required=True, help='Current file SHA-256 map or active receipt')
    args = parser.parse_args()
    if args.action == 'install':
        manifest = json.loads(args.expected.read_text(encoding='utf-8'))
        result = install(args.source, args.target, args.state, manifest.get('active', manifest))
    else:
        result = rollback(args.target, args.state)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
