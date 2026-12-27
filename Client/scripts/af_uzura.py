"""Proba calculului uzurii în modulul vechi de mijloace fixe al CLIENT (copia de test) după actualizarea pachetului PKG_AFX:
acțiunea «Calcularea uzurii» a documentului «09.Расчет износа ОС и НМА» (tip 5101), exact cu textul din configurație
(nodul 569, SQL1), într-o sesiune ca a clientului. Compară totalul cu lunile precedente.

    python af_uzura.py <cod document>          # ex. 637496 (30.09.2026, necalculat)
    python af_uzura.py new 31.10.2026          # document nou pentru luna dată + calcul
"""
import sys

import chain
import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def totals(c, doc):
    c.execute("select dtnrcm, count(*), round(sum(suma), 2) from tmdb_cm where nrdoc = :d and sptype = 0 group by dtnrcm order by 1", d=doc)
    return c.fetchall()


def run(con, doc):
    c = con.cursor()
    c.execute("select to_char(datamanual, 'DD.MM.YYYY'), nvl(nrset, 0) from tmdb_docs where cod = :d and sysfid = 5101", d=doc)
    datadoc, nrset = c.fetchone()
    c.execute("select lvalue from a$adp where obj_id = 569 and key = 'SQL1'")
    sql = c.fetchone()[0].read().replace('\r', '').strip()
    cs = chain.session(con)
    cs.execute("alter session set nls_date_format = 'DD.MM.YYYY'")
    cs.execute("begin envun4.envsetvalue('UN$NRDOC', :n); envun4.envsetvalue('UN$SYSFID', '5101'); envun4.envsetvalue('UN$DATADOC', :d); "
               "envun4.envsetvalue('UN$DOCNRSET', :r); end;", n=str(doc), d=datadoc, r=str(nrset))
    # filtrul seturilor ca în client la «Sub SET» = 1 + 3 (contabil + comun): acțiunea verifică asta (CHECK_NRSET_F)
    cs.execute('select id from xnrset')
    print('XNRSET la intrare:', [r[0] for r in cs])
    cs.execute('delete from xnrset')
    cs.execute('insert into xnrset (id) select 1 from dual union all select 3 from dual')
    print('înainte:', totals(c, doc))
    try:
        cs.execute(sql.replace(':NRDOC', ':nrdoc'), nrdoc=doc)
    except Exception as e:  # noqa: BLE001
        con.rollback()
        print('EROARE:', ' | '.join(str(e).splitlines()[:5])[:700])
        return False
    chain.log(cs, 'af_uzura', 'document %s (5101, %s): acțiunea «Calcularea uzurii» (nod 569)' % (doc, datadoc))
    con.commit()
    print('după:   ', totals(c, doc))
    return True


if __name__ == '__main__':
    con = hdb.dev()
    if sys.argv[1] == 'new':
        c = chain.session(con)
        c.execute("select cod from tmdb_docs where sysfid = 5101 and trunc(datamanual) = to_date(:d, 'DD.MM.YYYY')", d=sys.argv[2])
        r = c.fetchone()
        if r:
            doc = r[0]
            print('există documentul', doc)
        else:
            v = c.var(int)
            c.execute("insert into vmdb_docs (cod, tip, sysfid, datamanual, valuta, isgfc, nrset, codf) values (ID_TMDB_DOCS.nextval, 'F', 5101, "
                      "to_date(:d, 'DD.MM.YYYY'), 'LEI', 1, 1, 0) returning cod into :c", d=sys.argv[2], c=v)
            doc = v.getvalue()[0]
            chain.log(c, 'af_uzura', 'document nou %s tip 5101 din %s' % (doc, sys.argv[2]))
            con.commit()
            print('document nou', doc)
    else:
        doc = int(sys.argv[1])
    run(con, doc)
