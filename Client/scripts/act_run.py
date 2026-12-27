r"""Execută o acțiune a unui document exact cum este scrisă în configurație (A$ADP: SQL1, SQL2, …), într-o sesiune
inițializată ca a clientului UNA. Parametrii :nrdoc, :datadoc și :ini_<proprietate> (întâi din nodul acțiunii, apoi din
nodul documentului) se leagă ca în client. Folosit când acțiunea nu se poate porni din interfață (clientul e ocupat).

    python act_run.py <cod document> "<început de denumire a acțiunii sau ID>"     # ex.: python act_run.py 640520 "Заполнение"
    python act_run.py <cod document> --list
"""
import re
import sys

import chain
import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def run(con, doc, what, quiet=False, date_bind=False):
    """date_bind=True: :datadoc se leagă ca DATE (ca în client: comparațiile de tipul :datadoc < '15.01.2021' sunt comparații de date)."""
    c = con.cursor()
    c.execute("select sysfid, to_char(datamanual, 'DD.MM.YYYY'), nvl(nrset, 0) from tmdb_docs where cod = :d", d=doc)
    sysfid, datadoc, nrset = c.fetchone()
    c.execute("select m.obj_id from a$adm m where m.obj_type = 1 and m.obj_subtype = 0 and m.obj_id in (select dst_id from H24_ADM_MAP) "
              "and exists (select 1 from a$adp$v p where p.obj_id = m.obj_id and p.key = 'DB ID' and p.value = to_char(:s))", s=sysfid)
    node = c.fetchone()[0]
    c.execute("select obj_id, name0, (select value from a$adp$v where obj_id = a.obj_id and key = 'ID') from a$adm a where parent_id = :n and obj_subtype = 2 "
              "order by nrord, obj_id", n=node)
    acts = c.fetchall()
    if what == '--list':
        for a in acts:
            print('  ', a)
        return
    hit = [a for a in acts if str(a[0]) == what or (a[1] or '').lower().startswith(what.lower()) or str(a[2]) == what]
    if not hit:
        raise SystemExit('acțiunea «%s» nu există: %s' % (what, [a[1] for a in acts]))
    aid, aname, _ = hit[0]

    def props(oid):
        c.execute("select key, nvl(svalue, nvl(to_char(ivalue), bvalue)), lvalue from a$adp where obj_id = :o", o=oid)
        return {k: (lv.read() if lv is not None else v) for k, v, lv in c}
    pa, pd = props(aid), props(node)
    cs = chain.session(con)
    cs.execute("alter session set nls_date_format = 'DD.MM.YYYY'")
    cs.execute("begin envun4.envsetvalue('UN$NRDOC', :n); envun4.envsetvalue('UN$SYSFID', :s); envun4.envsetvalue('UN$DATADOC', :d); "
               "envun4.envsetvalue('UN$DOCNRSET', :r); end;", n=str(doc), s=str(sysfid), d=datadoc, r=str(nrset))
    # ca în client: acțiunea cu «DeleteALLFCFromCM» = 1 scoate întâi formulele contabile ale documentului
    if str(pa.get('DELETEALLFCFROMCM') or '').strip() in ('1', 'true', 'True'):
        cs.execute("delete from vmdb_cmi where nrdoc = :d", d=doc)
        if not quiet and cs.rowcount:
            print('  (DeleteALLFCFromCM: scoase %d formule contabile)' % cs.rowcount)
    sqls = sorted((k for k in pa if re.match(r'^SQL\d+$', k) and (pa[k] or '').strip()), key=lambda k: int(k[3:]))
    for k in sqls:
        sql = re.sub(r'\n/\s*$', '', pa[k].replace('\r', '').strip())      # numai un «/» singur pe ultimul rând
        if not re.match(r'^(begin|declare)\b', sql, re.I):
            sql = sql.rstrip(';')
        binds = {}
        bare = re.sub(r"'[^']*'", "''", sql)                      # fără literali
        bare = re.sub(r'/\*.*?\*/', ' ', bare, flags=re.S)        # fără comentarii: variabilele din comentarii nu se leagă
        bare = re.sub(r'--[^\n]*', ' ', bare)
        for b in set(re.findall(r':(\w+)', bare)):
            u = b.upper()
            if u == 'NRDOC':
                binds[b] = doc
            elif u == 'DATADOC':
                binds[b] = __import__('datetime').datetime.strptime(datadoc, '%d.%m.%Y') if date_bind else datadoc
            elif u.startswith('INI_'):
                binds[b] = pa.get(u[4:], pd.get(u[4:]))
        # Oracle leagă după nume fără deosebire de majuscule: un singur nume pentru fiecare variantă de scriere
        seen = {}
        for b in list(binds):
            if b.upper() in seen:
                sql = re.sub(r':%s\b' % b, ':' + seen[b.upper()], sql)
                del binds[b]
            else:
                seen[b.upper()] = b
        try:
            cs.execute(sql, binds)
            if not quiet:
                print('  %s OK (%s)' % (k, ', '.join('%s=%s' % x for x in binds.items())[:150]))
        except Exception as e:  # noqa: BLE001
            con.rollback()
            print('  %s EROARE: %s' % (k, ' | '.join(str(e).splitlines()[:4])[:600]))
            return False
    chain.log(cs, 'action', 'document %s (tip %s): acțiunea «%s» (obj %s), %s' % (doc, sysfid, aname, aid, ', '.join(sqls)))
    con.commit()
    print('acțiunea «%s»: gata' % aname)
    return True


if __name__ == '__main__':
    run(hdb.dev(), int(sys.argv[1]), sys.argv[2])
