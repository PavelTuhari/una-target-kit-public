r"""Registrul actualizărilor în CLIENT@test: istoricul lucrărilor din 12–13.11.2026 (din H24_SETUP_LOG) și corespondențele
OBJ_ID MODEL -> CLIENT ale modulului de salarii (din H24_ADM_MAP), ca actualizările viitoare din MODEL să înlocuiască
nodurile deja aduse, nu să le dubleze. Idempotent: ce există deja în registru se sare.

    python upd_seed.py
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import os
import sys

sys.path.insert(0, kitcfg.P('project_root', r'una_upd'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import conn  # noqa: E402
import core  # noqa: E402

# (cod, pașii din H24_SETUP_LOG pentru dată, tip, ro, ru, en, notă)
HIST = [
    ('CLIENT-2026.11-B00', None, 'istoric', 'Copia CLIENT@test din arhiva nocturnă 12.11.2026 (baza)',
     'Копия CLIENT@test из ночного архива 12.11.2026 (база)', 'CLIENT@test copy from the 12.11.2026 nightly archive (base)',
     '521 tabele, 38 516 336 rânduri = jurnalul exportului'),
    ('CLIENT-2026.11-M01', ('mod_install.apply',), 'functional', 'Modulul de salarii din MODEL: configurația (903 noduri)',
     'Модуль зарплаты из MODEL: конфигурация (903 узла)', 'Payroll module from MODEL: configuration (903 nodes)',
     '81 documente, 206 rapoarte, 18 forme, 3 jurnale; mod_install.py'),
    ('CLIENT-2026.11-M02', ('db_port.import', 'db_port.columns'), 'functional', 'Modulul de salarii: 346 obiecte DB și 54 coloane noi',
     'Модуль зарплаты: 346 объектов БД и 54 новые колонки', 'Payroll module: 346 DB objects and 54 new columns', 'db_port.py'),
    ('CLIENT-2026.11-M03', ('upd_src.apply', 'upd_src.newtables', 'upd_src.trgalign', 'upd_src.patch', 'upd_src.copyrows'), 'functional',
     'Codul existent adus la versiunea MODEL (18 pachete, 29 view-uri, 42 triggere)',
     'Существующий код поднят до версии MODEL (18 пакетов, 29 вьюх, 42 триггера)',
     'Existing code brought to the MODEL version (18 packages, 29 views, 42 triggers)', 'upd_src.py; copii în H24_SRC_BAK'),
    ('CLIENT-2026.11-L04', ('sal_setup.tarif', 'sal_setup.calendar', 'sal_setup.linkm'), 'legislativ',
     'Parametrii fiscali 2020–2026, calendarul 2026, CAS 24 % / CNAM 9 % din 01.01.2026',
     'Налоговые параметры 2020–2026, календарь 2026, СФ 24 % / медстрах 9 % с 01.01.2026',
     'Tax parameters 2020–2026, 2026 calendar, social 24 % / health 9 % from 01.01.2026', 'sal_setup.py'),
    ('CLIENT-2026.11-C05', ('cfg_adapt', 'cfg_adapt2'), 'corectie', 'Codurile CLIENT în acțiunile documentelor 335, 307, 303',
     'Коды CLIENT в действиях документов 335, 307, 303', 'CLIENT codes in the actions of documents 335, 307, 303', 'cfg_adapt.py, cfg_adapt2.py'),
    ('CLIENT-2026.11-C06', ('fk_cmp',), 'corectie', '361 chei externe ale producției (dublarea sumelor în documentul 308)',
     '361 внешний ключ прода (удвоение сумм в документе 308)', '361 production foreign keys (doubled sums in document 308)', 'fk_cmp.py apply'),
    ('CLIENT-2026.11-D07', ('cfg_docs',), 'functional', 'Documentația contabilă în configurație (A$LOB tip 20)',
     'Учётная документация в конфигурации (A$LOB тип 20)', 'Accounting documentation in the configuration (A$LOB type 20)',
     '207 fișiere md pe 22 noduri; cfg_docs.py'),
    ('CLIENT-2026.11-L08', ('bring_h24', 'tva_adapt'), 'legislativ', 'Formele TVA (declarația TVA, anexele TVAFACT / TVALIVR) pe codurile CLIENT',
     'Формы НДС (декларация, приложения TVAFACT / TVALIVR) на кодах CLIENT', 'VAT forms (VAT return, TVAFACT / TVALIVR annexes) on CLIENT codes',
     'bring_h24.py, tva_adapt.py, tva_adapt_pkg.py; verificat pe 10.2026'),
]


def main():
    env = conn.Env('CLIENT@test')
    core.ensure_registry(env)
    c = env.cur()
    have = {r['upd_id'] for r in core.history(env)}
    c.execute("select step, min(ts) from H24_SETUP_LOG group by step")
    first = dict(c.fetchall())
    import datetime as dt
    for code, steps, kind, ro, ru, en, note in HIST:
        if code in have:
            continue
        ts = min(first[s] for s in steps if s in first) if steps else dt.datetime(2026, 11, 13, 12, 0)
        nr, ver = core.register(env, code, {'ro': ro, 'ru': ru, 'en': en}, kind, 'ISTORIC', source='MODEL@PROD' if steps else 'CLIENT@PROD',
                                note=note, applied_at=ts)
        print('%s %s %s' % (ver, code, ro))
    # corespondențele modulului de salarii
    c.execute("select count(*) from UNA_UPD_MAP where src = 'MODEL@PROD'")
    if c.fetchone()[0] == 0:
        c.execute("select nr from UNA_UPD_REG where upd_id = 'CLIENT-2026.11-M01'")
        rn = c.fetchone()[0]
        c.execute("insert into UNA_UPD_MAP (src, src_id, dst_id, reg_nr) select 'MODEL@PROD', src_id, dst_id, :r from H24_ADM_MAP", r=rn)
        print('UNA_UPD_MAP: +%d (din H24_ADM_MAP)' % c.rowcount)
    env.con.commit()
    # româna în registru fără diacritice (coloane VARCHAR2 în CP1251): rândurile scrise înainte de regulă se corectează din surse
    src = {h[0]: ({'ro': h[3], 'ru': h[4], 'en': h[5]}, None, h[6]) for h in HIST}
    for p in core.list_packages(env.cfg['packages_dir']):
        src[p.id] = (p.m.get('title', {}), p.m.get('legal', {}), None)
    n = 0
    c.execute("select nr, upd_id from UNA_UPD_REG")
    for nr, uid in c.fetchall():
        base = uid.split(':')[0]
        if base not in src:
            continue
        t, legal, note = src[base]
        if uid.endswith(':anulare'):
            continue
        c.execute("update UNA_UPD_REG set title_ro = :t, title_ru = :r, title_en = :e, legal = nvl(:l, legal), note = nvl(:n, note) where nr = :nr",
                  t=core.pick_lang(t, 'ro'), r=core.pick_lang(t, 'ru'), e=core.pick_lang(t, 'en'),
                  l=core.pick_lang(legal, 'ro') if legal else None, n=core.plain(note) if note else None, nr=nr)
        n += 1
    env.con.commit()
    print('titluri corectate: %d' % n)
    print('versiunea: %s' % core.current_version(env))


if __name__ == '__main__':
    main()
