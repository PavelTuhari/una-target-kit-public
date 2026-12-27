# -*- coding: utf-8 -*-
"""Rulează check_secrets.py pe tot complectul în procese paralele (aceleași fișiere, aceleași reguli) și compilează .py.

    python tools\\check_all.py <complect> <listă.txt cu căile fișierelor secrete, una pe rând>
Codul de ieșire: 0 = curat, 1 = găsit ceva.
"""
import os
import subprocess
import sys

PARTS = max(2, min(6, (os.cpu_count() or 4) - 1))
HERE = os.path.dirname(os.path.abspath(__file__))


def part(i, n, kit, files):
    """Partea i din n: check_secrets vede numai fișierele cu indicele ≡ i (mod n)."""
    sys.path.insert(0, HERE)
    import check_secrets as cs
    real, k = os.walk, [0]

    def walk(top):
        for r, d, f in real(top):
            keep = []
            for x in sorted(f):
                if k[0] % n == i:
                    keep.append(x)
                k[0] += 1
            d.sort()
            yield r, d, keep
    cs.os.walk = walk
    sys.argv = ['check_secrets.py', kit] + files
    cs.main()


def main():
    if sys.argv[1] == '--part':
        files = [x.strip() for x in open(sys.argv[5], encoding='utf-8') if x.strip()]
        return part(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], files)
    kit, lst = os.path.abspath(sys.argv[1]), sys.argv[2]
    ps = [subprocess.Popen([sys.executable, os.path.abspath(__file__), '--part', str(i), str(PARTS), kit, lst],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', errors='replace',
                           env=dict(os.environ, PYTHONIOENCODING='utf-8')) for i in range(PARTS)]
    bad = 0
    for i, p in enumerate(ps):
        out = p.communicate()[0]
        bad += p.returncode != 0
        print('[%d/%d] cod %d\n%s' % (i + 1, PARTS, p.returncode, out.strip()))
    n = err = 0
    for r, d, f in os.walk(kit):
        d[:] = [x for x in d if x != '.git']
        for x in f:
            if x.endswith('.py'):
                n += 1
                try:
                    compile(open(os.path.join(r, x), encoding='utf-8-sig').read(), x, 'exec')
                except SyntaxError as e:
                    err += 1
                    print('SINTAXA', os.path.relpath(os.path.join(r, x), kit), e)
    print('.py: %d compilate, %d erori' % (n, err))
    print('TOTAL: %s' % ('CURAT' if not bad and not err else 'PROBLEME'))
    sys.exit(1 if bad or err else 0)


if __name__ == '__main__':
    main()
