# -*- coding: utf-8 -*-
"""Pagini HTML cu comutator RO / RU / EN (româna implicit, alegerea prin #ro / #ru / #en) din sursele Markdown
<NUME>_RO.md, <NUME>_RU.md, <NUME>_EN.md. Convertor Markdown minim (titluri, liste, tabele, cod, legături), fără biblioteci.

    python tools\\make_html.py PLAYBOOK PACKAGES
"""
import html
import os
import re
import sys

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HELP = 'https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral'
HELPT = {'ro': 'Ajutorul UNA', 'ru': 'Справка UNA', 'en': 'UNA help'}


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
    s = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', s)
    s = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', lambda m: '<a href="%s">%s</a>' % (
        m.group(2).replace('_RO.md', '.html#ro').replace('_RU.md', '.html#ru').replace('_EN.md', '.html#en'), m.group(1)), s)
    s = re.sub(r'(?<![">])(https?://[^\s<]+)', r'<a href="\1">\1</a>', s)
    return s


def md2html(md):
    out, lines, i = [], md.splitlines(), 0
    while i < len(lines):
        ln = lines[i]
        st = ln.strip()
        if st.startswith('```'):
            j = i + 1
            buf = []
            while j < len(lines) and not lines[j].strip().startswith('```'):
                buf.append(lines[j])
                j += 1
            out.append('<pre>%s</pre>' % html.escape('\n'.join(x.strip() for x in buf)))
            i = j + 1
            continue
        m = re.match(r'(#{1,4})\s+(.*)', st)
        if m:
            n = len(m.group(1))
            out.append('<h%d>%s</h%d>' % (n, inline(m.group(2)), n))
            i += 1
            continue
        if st.startswith('|'):
            rows = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                rows.append([c.strip() for c in lines[i].strip().strip('|').split('|')])
                i += 1
            t = ['<table><tr>' + ''.join('<th>%s</th>' % inline(c) for c in rows[0]) + '</tr>']
            for r in rows[2:]:
                t.append('<tr>' + ''.join('<td>%s</td>' % inline(c) for c in r) + '</tr>')
            out.append('<div class="tw">' + ''.join(t) + '</table></div>')
            continue
        if re.match(r'(\d+\.|-)\s', st):
            tag = 'ol' if st[0].isdigit() else 'ul'
            items = []
            while i < len(lines) and lines[i].strip():
                s2 = lines[i].strip()
                if re.match(r'(\d+\.|-)\s', s2) and (len(lines[i]) - len(lines[i].lstrip())) < 3:
                    items.append(re.sub(r'^(\d+\.|-)\s+', '', s2))
                elif s2.startswith('```'):
                    break
                else:
                    items[-1] += ' ' + s2
                i += 1
            out.append('<%s>%s</%s>' % (tag, ''.join('<li>%s</li>' % inline(x) for x in items), tag))
            continue
        if st:
            buf = [st]
            i += 1
            while i < len(lines) and lines[i].strip() and not re.match(r'(#|\||```|\d+\.\s|-\s)', lines[i].strip()):
                buf.append(lines[i].strip())
                i += 1
            out.append('<p>%s</p>' % inline(' '.join(buf)))
            continue
        i += 1
    return '\n'.join(out)


CSS = """:root{--bg:#fff;--fg:#1d2329;--mut:#5b6670;--ln:#d9dee3;--acc:#0b5cad;--code:#f2f4f6}
@media (prefers-color-scheme:dark){:root{--bg:#16191c;--fg:#e4e7ea;--mut:#9aa4ad;--ln:#2e353b;--acc:#6aa8ec;--code:#22272c}}
body{background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,Segoe UI,Arial,sans-serif;margin:0}
main{max-width:1100px;margin:0 auto;padding:16px}
nav{display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:8px 0;border-bottom:1px solid var(--ln)}
nav a.l{padding:3px 10px;border:1px solid var(--ln);border-radius:4px;text-decoration:none;color:var(--fg)}
nav a.l.on{background:var(--acc);color:#fff;border-color:var(--acc)}
nav .h{margin-left:auto;font-size:13px}
a{color:var(--acc)}code{background:var(--code);padding:1px 4px;border-radius:3px;font-size:13px}
pre{background:var(--code);padding:10px;overflow:auto;border-radius:4px}
.tw{overflow-x:auto}table{border-collapse:collapse;margin:8px 0;font-size:13.5px}
th,td{border:1px solid var(--ln);padding:4px 8px;vertical-align:top;text-align:left}th{background:var(--code)}
section{display:none}section.on{display:block}h1{font-size:24px}h2{font-size:19px;margin-top:28px}footer{color:var(--mut);font-size:13px;margin:24px 0}"""

JS = """function sh(){var l=(location.hash||'#ro').slice(1);if(['ro','ru','en'].indexOf(l)<0)l='ro';
document.querySelectorAll('section').forEach(function(s){s.classList.toggle('on',s.id===l)});
document.querySelectorAll('nav a.l').forEach(function(a){a.classList.toggle('on',a.getAttribute('href')==='#'+l)});
document.documentElement.lang=l;}window.addEventListener('hashchange',sh);sh();"""


def build(name):
    secs = []
    title = name
    for lg in ('ro', 'ru', 'en'):
        md = open(os.path.join(KIT, '%s_%s.md' % (name, lg.upper())), encoding='utf-8').read()
        md = '\n'.join(x for x in md.splitlines() if not x.startswith('[Română]('))
        if lg == 'ro':
            title = re.match(r'#\s+(.*)', md).group(1).split('—')[0].strip()
        secs.append('<section id="%s">%s<footer>%s: <a href="%s">%s</a></footer></section>' % (lg, md2html(md), HELPT[lg], HELP, HELP))
    page = ('<!doctype html><html lang="ro"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>%s</title><style>%s</style></head><body><main><nav><a class="l" href="#ro">Română</a>'
            '<a class="l" href="#ru">Русский</a><a class="l" href="#en">English</a>'
            '<span class="h"><a href="%s">UNA · Help</a></span></nav>%s</main><script>%s</script></body></html>') % (
        html.escape(title), CSS, HELP, '\n'.join(secs), JS)
    open(os.path.join(KIT, name + '.html'), 'w', encoding='utf-8').write(page)
    print(name + '.html')


if __name__ == '__main__':
    for n in sys.argv[1:] or ['PLAYBOOK', 'PACKAGES']:
        build(n)
