"""Compare the standalone program's stdout with an independent arithmetic check."""
import subprocess
import sys
from pathlib import Path

p = subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('mean.py'))],
                   capture_output=True, text=True, timeout=10)
values = (2, 4, 6, 8)
expected = f'N={len(values)} mean={sum(values)/len(values):g}'
if (p.returncode, p.stdout, p.stderr) != (0, expected + chr(10), ''):
    raise SystemExit('Unexpected output or exit code')
print('PASS', expected)
