"""Registrul actualizărilor unei configurații ca pagină HTML cu comutator RO / RU / EN (română implicit)."""
import html

HELP = 'https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral'
L = {
    'ro': {'t': 'Registrul actualizărilor', 'v': 'Versiunea curentă', 'h': ('Versiunea', 'Cod', 'Denumirea', 'Tipul', 'Starea',
           'Temeiul', 'În vigoare din', 'Aplicat', 'Anulat', 'Commit git'), 'help': 'Ajutor UNA'},
    'ru': {'t': 'Реестр обновлений', 'v': 'Текущая версия', 'h': ('Версия', 'Код', 'Название', 'Тип', 'Состояние', 'Основание',
           'Действует с', 'Применено', 'Откачено', 'Коммит git'), 'help': 'Справка UNA'},
    'en': {'t': 'Update registry', 'v': 'Current version', 'h': ('Version', 'Code', 'Title', 'Kind', 'Status', 'Legal basis',
           'Effective from', 'Applied', 'Rolled back', 'Git commit'), 'help': 'UNA help'},
}
ST = {'APLICAT': ('aplicat', 'применено', 'applied'), 'ANULAT': ('anulat', 'откачено', 'rolled back'),
      'PROIECT': ('proiect de lege', 'проект закона', 'draft law'), 'ISTORIC': ('înainte de registru', 'до реестра', 'before the registry'),
      'EROARE': ('eroare', 'ошибка', 'error'), 'IN_CURS': ('în curs', 'выполняется', 'in progress')}


def d(v, f='%Y-%m-%d %H:%M'):
    return v.strftime(f) if v else ''


def registry_html(label, hist, version):
    parts = []
    for i, lg in enumerate(('ro', 'ru', 'en')):
        x = L[lg]
        rows = []
        for r in reversed(hist):
            st = ST.get(r['status'], (r['status'],) * 3)[i]
            rows.append('<tr class="%s"><td>%s</td><td><code>%s</code></td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td>'
                        '<td>%s</td><td>%s</td><td><code>%s</code></td></tr>' % (
                            (r['status'] or '').lower(), html.escape(r['version'] or ''), html.escape(r['upd_id']),
                            html.escape(r['title_' + lg] or r['title_ro'] or ''), html.escape(r['kind'] or ''), st,
                            html.escape(r['legal'] or ''), d(r['effective'], '%Y-%m-%d'), d(r['applied_at']), d(r['rolled_back_at']),
                            html.escape(r['git_commit'] or '')))
        parts.append('<section lang="%s" id="s-%s"><h1>%s — %s</h1><p class="v">%s: <b>%s</b> · <a href="%s">%s</a></p>'
                     '<div class="tw"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div></section>' % (
                         lg, lg, x['t'], html.escape(label), x['v'], html.escape(version), HELP, x['help'],
                         ''.join('<th>%s</th>' % h for h in x['h']), ''.join(rows)))
    return PAGE.replace('{T}', '%s %s' % (L['ro']['t'], label)).replace('{BODY}', '\n'.join(parts)).replace('{HELP}', HELP)


PAGE = """<!doctype html><html lang="ro"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{T}</title><style>
:root{--bg:#fbfaf7;--fg:#1d1c19;--mut:#6b6860;--line:#e2ded4;--acc:#1f5f8b;--ok:#2f7d4f;--warn:#a26b00;--bad:#a4312b}
@media (prefers-color-scheme:dark){:root{--bg:#161614;--fg:#ebe8e0;--mut:#9d998f;--line:#33312c;--acc:#7cb6df;--ok:#7fc79a;--warn:#e3b456;--bad:#ef8a83}}
body{background:var(--bg);color:var(--fg);font:15px/1.5 "Segoe UI",Roboto,Arial,sans-serif;margin:0;padding:24px max(16px,env(safe-area-inset-left))}
nav{display:flex;gap:6px;margin-bottom:12px}nav a{border:1px solid var(--line);padding:3px 10px;border-radius:4px;color:var(--fg);text-decoration:none}
nav a.on{background:var(--acc);color:var(--bg);border-color:var(--acc)}
h1{font:600 22px/1.25 Georgia,serif;margin:0 0 4px}.v{color:var(--mut);margin:0 0 14px}a{color:var(--acc)}
.tw{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13.5px}th,td{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}
th{font-weight:600;color:var(--mut);white-space:nowrap}code{font:12.5px Consolas,monospace}
tr.anulat td{color:var(--mut);text-decoration:line-through}tr.proiect td:nth-child(5){color:var(--warn)}tr.eroare td:nth-child(5){color:var(--bad)}
tr.aplicat td:nth-child(5){color:var(--ok)}section{display:none}section.on{display:block}footer{margin-top:18px;color:var(--mut);font-size:13px}
</style></head><body><nav><a href="#ro" data-l="ro">RO</a><a href="#ru" data-l="ru">RU</a><a href="#en" data-l="en">EN</a></nav>
{BODY}
<footer><a href="{HELP}">{HELP}</a></footer>
<script>function sh(){var l=(location.hash||'#ro').slice(1);if(['ro','ru','en'].indexOf(l)<0)l='ro';
document.querySelectorAll('section').forEach(function(s){s.classList.toggle('on',s.id=='s-'+l)});
document.querySelectorAll('nav a').forEach(function(a){a.classList.toggle('on',a.dataset.l==l)});document.documentElement.lang=l}
addEventListener('hashchange',sh);sh();</script></body></html>
"""
