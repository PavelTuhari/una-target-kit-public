r"""Analiza arborilor UN4SYS_DATA (format tip INI: [secțiune], .Parent=, .BasedOn=, .Caption=, cheie=valoare).

    python sysdata_ini.py tree <fisier> [adancime]   # arborele secțiunilor cu Caption / DocName
    python sysdata_ini.py objs <fisier>              # numele de obiecte DB pomenite (V*/T*/pachete) în valori
"""
import re
import sys
from collections import OrderedDict, defaultdict

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def parse(path):
    """-> OrderedDict(secțiune -> listă (cheie, valoare)); valorile pe mai multe rânduri rămân lipite de cheia lor."""
    secs = OrderedDict()
    cur = None
    with open(path, encoding='utf-8', newline='') as fh:
        text = fh.read()
    for line in text.replace('\r\n', '\n').split('\n'):
        m = re.match(r'^\[(.+)\]\s*$', line)
        if m:
            cur = secs.setdefault(m.group(1), [])
            continue
        if cur is None:
            continue
        if '=' in line:
            k, v = line.split('=', 1)
            cur.append((k, v))
        elif cur:
            cur[-1] = (cur[-1][0], cur[-1][1] + '\n' + line)
    return secs


def get(kv, key, default=''):
    for k, v in kv:
        if k == key:
            return v
    return default


def tree(path, depth=99):
    secs = parse(path)
    kids = defaultdict(list)
    for name, kv in secs.items():
        kids[get(kv, '.Parent')].append(name)
    roots = [n for n, kv in secs.items() if get(kv, '.Parent') not in secs]

    def walk(n, lvl):
        kv = secs[n]
        if lvl <= depth:
            print('%s[%s] %s | based=%s doc=%s dll=%s db=%s' % ('  ' * lvl, n, get(kv, '.Caption') or get(kv, 'Caption'),
                                                                  get(kv, '.BasedOn'), get(kv, 'DocName'), get(kv, 'DLL ID'),
                                                                  get(kv, 'DB ID')))
        for c in kids.get(n, []):
            walk(c, lvl + 1)
    for r in roots:
        walk(r, 0)
    print('sections=%d roots=%d' % (len(secs), len(roots)))


def objs(path):
    secs = parse(path)
    names = defaultdict(int)
    for kv in secs.values():
        for k, v in kv:
            for w in re.findall(r'\b[A-Za-z][A-Za-z0-9_$#]{4,29}\b', v):
                u = w.upper()
                if re.match(r'^(V|T|Y|UN\$|CR_|SL_|M1|BG_|X|A\$|PKG|F_|P_)', u) and ('_' in u or '$' in u):
                    names[u] += 1
    for n in sorted(names):
        print(n, names[n])


if __name__ == '__main__':
    if sys.argv[1] == 'tree':
        tree(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 99)
    else:
        objs(sys.argv[2])
