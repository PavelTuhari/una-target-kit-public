"""Сервер базы по SSH: команды оболочки и SQL только на чтение (sqlplus / as sysdba под пользователем oracle)."""
import base64
import re
import subprocess

READONLY_BAD = ('insert', 'update', 'delete', 'merge', 'drop', 'create', 'alter', 'grant', 'revoke',
                'truncate', 'begin', 'declare', 'execute', 'exec', 'call', 'lock', 'rename', 'comment')


class RemoteError(RuntimeError):
    pass


def _ssh_args(cfg):
    if not cfg.get('ssh_host'):
        raise RemoteError('не задан ssh_host в %s' % cfg.get('_path'))
    return [cfg['ssh_exe'], '-i', cfg['ssh_key'], '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15',
            '-o', 'HostKeyAlgorithms=+ssh-rsa', '-o', 'PubkeyAcceptedAlgorithms=+ssh-rsa',
            '%s@%s' % (cfg['ssh_user'], cfg['ssh_host'])]


def run(cfg, command, timeout=600, stdin=None):
    """Команда оболочки на сервере; возвращает stdout (UTF-8). Ошибка -> RemoteError."""
    p = subprocess.run(_ssh_args(cfg) + [command], input=stdin, capture_output=True, timeout=timeout)
    try:
        out = p.stdout.decode('utf-8')
    except UnicodeDecodeError:          # логи Data Pump с русскими сообщениями — CP1251
        out = p.stdout.decode('cp1251', 'replace')
    if p.returncode != 0:
        raise RemoteError('ssh %s: %s' % (p.returncode, (p.stderr.decode('utf-8', 'replace') or out)[-800:]))
    return out


def run_script_as_oracle(cfg, script, name, timeout=600):
    """Скрипт bash кладётся в /tmp (base64, без кавычечных проблем) и выполняется под oracle."""
    if not re.match(r'^[A-Za-z0-9_.-]+$', name):
        raise RemoteError('bad script name')
    b64 = base64.b64encode(script.replace('\r\n', '\n').encode('utf-8')).decode()
    cmd = ('echo %s | base64 -d > /tmp/%s && chown %s /tmp/%s && su - %s -c "bash /tmp/%s"'
           % (b64, name, cfg['oracle_os_user'], name, cfg['oracle_os_user'], name))
    return run(cfg, cmd, timeout=timeout)


def check_readonly(sql):
    low = sql.lower()
    for w in READONLY_BAD:
        if re.search(r'(?<![\w$])%s(?![\w$])' % w, low):
            if w == 'alter' and re.search(r'alter\s+session\s+set\s+nls', low):
                continue
            raise RemoteError('SQL не только на чтение: %s' % w)


def query(cfg, sql, timeout=300):
    """SELECT на сервере; строки вывода как список. Разделитель колонок — '|' (собирать в самом SQL)."""
    check_readonly(sql)
    body = ('set pagesize 0 linesize 4000 feedback off heading off trimspool on long 20000\n'
            + sql.strip().rstrip(';') + ';\nexit\n')
    script = "sqlplus -s / as sysdba <<'SQL'\n" + body + "SQL\n"
    out = run_script_as_oracle(cfg, "export NLS_LANG=AMERICAN_AMERICA.AL32UTF8\n" + script,
                               'una_archive_q.sh', timeout=timeout)
    return [l for l in out.splitlines() if l.strip() and not l.startswith('Session altered')]


def scp_get(cfg, remote_path, local_dir, timeout=7200):
    if not re.match(r'^[A-Za-z0-9_./-]+$', remote_path):
        raise RemoteError('bad remote path')
    args = [cfg['scp_exe'], '-i', cfg['ssh_key'], '-o', 'BatchMode=yes', '-o', 'HostKeyAlgorithms=+ssh-rsa',
            '-o', 'PubkeyAcceptedAlgorithms=+ssh-rsa',
            '%s@%s:%s' % (cfg['ssh_user'], cfg['ssh_host'], remote_path), local_dir]
    p = subprocess.run(args, capture_output=True, timeout=timeout)
    if p.returncode != 0:
        raise RemoteError('scp: %s' % p.stderr.decode('utf-8', 'replace')[-500:])
