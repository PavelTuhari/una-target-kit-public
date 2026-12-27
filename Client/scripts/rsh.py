"""Comandă de shell pe serverul bazei (ca oracle), numai pentru citire: python rsh.py "ls -la /cale" """
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import sys
sys.path.insert(0, kitcfg.P('project_root'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from una_archive import config as C, remote as R

cfg = C.load()
cmd = sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read()
print(R.run_script_as_oracle(cfg, cmd + '\n', 'client_rsh.sh', timeout=900))
