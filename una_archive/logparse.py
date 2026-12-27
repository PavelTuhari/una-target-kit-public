"""Разбор логов Data Pump (expdp/impdp): таблицы и строки, ошибки, итог — для удобного просмотра."""
import re

# английские и русские сообщения Data Pump (на сервере NLS_LANG пользователя oracle может быть русским)
ROW_RE = re.compile(r'^\. +\. (?:exported|imported|экспортировано|импортировано) "(?P<owner>[^"]+)"\."(?P<table>[^"]+)"'
                    r'(?::"(?P<part>[^"]+)")?\s+(?P<size>[\d.]+\s*[KMGT]?B)\s+(?P<rows>\d+) (?:rows|строк\w*)')
ORA_RE = re.compile(r'(ORA|UDE|LRM|KUP)-\d{5}')
DONE_RE = re.compile(r'(?:Job|Задание) "(?P<owner>[^"]+)"\."(?P<job>[^"]+)" (?P<result>successfully completed|'
                     r'completed with (?P<n>\d+) error\w*|stopped|успешно завершено|завершено с (?P<n2>\d+) ошиб\w*|'
                     r'остановлено\w*)')
TIME_RE = re.compile(r'elapsed (?P<elapsed>[\d :]+)')


def read_log(path):
    """Лог Data Pump: UTF-8, иначе CP1251 (русские сообщения сервера)."""
    raw = open(path, 'rb').read()
    try:
        return raw.decode('utf-8')
    except UnicodeDecodeError:
        return raw.decode('cp1251', 'replace')
SIZE_MUL = {'B': 1, 'KB': 1024, 'MB': 1024 ** 2, 'GB': 1024 ** 3, 'TB': 1024 ** 4}


def _bytes(s):
    m = re.match(r'([\d.]+)\s*([KMGT]?B)', s)
    return int(float(m.group(1)) * SIZE_MUL[m.group(2)]) if m else 0


def parse(text):
    """-> dict(tables=[{owner,table,part,size,bytes,rows}], errors=[(line_no, line)], result, elapsed,
    by_owner={owner: {tables, rows, bytes}}, files=[dump file lines], scn)"""
    tables, errors, files = [], [], []
    result, elapsed, scn = None, None, None
    lines = text.splitlines()
    for i, line in enumerate(lines, 1):
        m = ROW_RE.match(line.strip())
        if m:
            d = m.groupdict()
            d['rows'] = int(d['rows'])
            d['bytes'] = _bytes(d['size'])
            tables.append(d)
            continue
        if ORA_RE.search(line):
            errors.append((i, line.rstrip()))
        m = DONE_RE.search(line)
        if m:
            result = m.group('result')
            t = TIME_RE.search(line[m.end():])
            if t:
                elapsed = t.group('elapsed').strip()
        if 'flashback_scn' in line.lower():
            s = re.search(r'flashback_scn\s*=\s*(\d+)', line, re.I)
            scn = s.group(1) if s else scn
        s = line.strip()
        if s.endswith('.dmp') and (s.startswith('/') or re.match(r'^[A-Za-z]:\\', s)):
            files.append(s)
    by_owner = {}
    for t in tables:
        o = by_owner.setdefault(t['owner'], {'tables': 0, 'rows': 0, 'bytes': 0})
        o['tables'] += 1
        o['rows'] += t['rows']
        o['bytes'] += t['bytes']
    return {'tables': tables, 'errors': errors, 'result': result, 'elapsed': elapsed,
            'by_owner': by_owner, 'files': files, 'scn': scn, 'lines': len(lines)}


def human(n):
    for u in ('B', 'KB', 'MB', 'GB', 'TB'):
        if n < 1024 or u == 'TB':
            return ('%.0f %s' if u == 'B' else '%.1f %s') % (n, u)
        n /= 1024.0


def summary_text(p):
    out = ['Итог: %s%s' % (p['result'] or 'задание ещё не завершено / итога в логе нет',
                           (' за %s' % p['elapsed']) if p['elapsed'] else '')]
    for o, v in sorted(p['by_owner'].items()):
        out.append('  %-16s таблиц %5d  строк %10d  объём %s' % (o, v['tables'], v['rows'], human(v['bytes'])))
    out.append('Ошибок/предупреждений ORA-: %d' % len(p['errors']))
    for i, l in p['errors'][:30]:
        out.append('  стр.%d: %s' % (i, l[:200]))
    if len(p['errors']) > 30:
        out.append('  … ещё %d' % (len(p['errors']) - 30))
    return '\n'.join(out)
