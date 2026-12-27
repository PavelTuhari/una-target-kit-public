r"""Fereastra instrumentului de actualizări UNA: registrul și versiunea configurației țintă, pachetele (plan, aplicare, anulare,
commit în git-ul configurației), pachet nou din orice configurație sursă, căutarea noutăților din sursă.
Lista «Limba» (Română / Русский / English), româna implicit; alegerea se păstrează în settings.json.

    python gui.py
    python gui.py --lang ru --tab pkg --select CLIENT-2026.11-L09 --plan --shot fisier.png     # captură automată (pentru articol)
"""
import datetime as dt
import json
import os
import queue
import sys
import threading
import traceback
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import conn  # noqa: E402
import core  # noqa: E402
import i18n  # noqa: E402
import report  # noqa: E402
from i18n import T, pick  # noqa: E402

import tkinter as tk  # noqa: E402
from tkinter import messagebox, ttk  # noqa: E402

SETTINGS = os.path.join(HERE, 'settings.json')


def load_settings():
    try:
        with open(SETTINGS, encoding='utf-8') as fh:
            return json.load(fh)
    except Exception:  # noqa: BLE001
        return {}


def save_settings(s):
    try:
        with open(SETTINGS, 'w', encoding='utf-8') as fh:
            json.dump(s, fh, ensure_ascii=False, indent=1)
    except Exception:  # noqa: BLE001
        pass


class App:
    def __init__(self, root, args):
        self.root, self.args = root, args
        self.cfg = conn.load()
        self.st = load_settings()
        i18n.set_lang(args.get('lang') or self.st.get('lang', 'ro'))
        self.src = self.dst = None
        self.q = queue.Queue()
        self.busy = False
        self.pkgs = []
        root.geometry(args.get('geometry') or self.st.get('geometry', '1340x740'))
        root.minsize(980, 600)
        self.build()
        root.after(100, self.pump)
        root.protocol('WM_DELETE_WINDOW', self.close)

    # ------------------------------------------------------------------ interfața
    def build(self):
        for w in self.root.winfo_children():
            w.destroy()
        self.root.title(T('title'))
        st = ttk.Style()
        st.configure('Treeview', rowheight=22)
        st.configure('H.TLabel', font=('Segoe UI', 10, 'bold'))
        top = ttk.Frame(self.root, padding=(10, 8, 10, 4))
        top.pack(fill='x')
        profs = list(self.cfg['profiles'])
        ttk.Label(top, text=T('src')).grid(row=0, column=0, sticky='w')
        self.v_src = tk.StringVar(value=self.st.get('src', profs[0]))
        ttk.Combobox(top, textvariable=self.v_src, values=profs, width=22, state='readonly').grid(row=0, column=1, padx=(4, 14))
        ttk.Label(top, text=T('dst')).grid(row=0, column=2, sticky='w')
        tg = [p for p in profs if self.cfg['profiles'][p].get('role') == 'target'] or profs
        self.v_dst = tk.StringVar(value=self.st.get('dst', tg[0]))
        ttk.Combobox(top, textvariable=self.v_dst, values=tg, width=22, state='readonly').grid(row=0, column=3, padx=(4, 14))
        ttk.Button(top, text=T('connect'), command=self.connect).grid(row=0, column=4)
        self.l_ver = ttk.Label(top, text=T('version', T('not_conn')), style='H.TLabel')
        self.l_ver.grid(row=0, column=5, padx=18, sticky='w')
        top.columnconfigure(5, weight=1)
        ttk.Label(top, text=T('lang')).grid(row=0, column=6, sticky='e')
        self.v_lang = tk.StringVar(value=i18n.NAMES[i18n.lang()])
        cb = ttk.Combobox(top, textvariable=self.v_lang, values=[i18n.NAMES[x] for x in i18n.LANGS], width=10, state='readonly')
        cb.grid(row=0, column=7, padx=(4, 0))
        cb.bind('<<ComboboxSelected>>', self.on_lang)

        self.nb = ttk.Notebook(self.root)
        self.nb.pack(fill='both', expand=True, padx=10, pady=(4, 0))
        self.tab_reg = ttk.Frame(self.nb, padding=8)
        self.tab_pkg = ttk.Frame(self.nb, padding=8)
        self.tab_exp = ttk.Frame(self.nb, padding=8)
        self.tab_diff = ttk.Frame(self.nb, padding=8)
        self.tab_log = ttk.Frame(self.nb, padding=8)
        self.tab_sch = ttk.Frame(self.nb, padding=8)
        for f, k in ((self.tab_reg, 'tab_reg'), (self.tab_pkg, 'tab_pkg'), (self.tab_diff, 'tab_diff'), (self.tab_exp, 'tab_exp'),
                     (self.tab_sch, 'tab_sch'), (self.tab_log, 'tab_log')):
            self.nb.add(f, text=T(k))
        self.build_reg()
        self.build_pkg()
        self.build_diff()
        self.build_exp()
        self.build_sch()
        self.build_log()
        self.status = ttk.Label(self.root, text='', anchor='w', padding=(10, 3))
        self.status.pack(fill='x')
        self.load_packages()
        if self.dst is not None:
            self.refresh()

    def tree(self, parent, cols, widths, height=12):
        fr = ttk.Frame(parent)
        tv = ttk.Treeview(fr, columns=cols, show='headings', height=height, selectmode='browse')
        for c, w in zip(cols, widths):
            tv.heading(c, text=T(c))
            tv.column(c, width=w, stretch=c in ('c_title', 'c_path'), anchor='w')
        sb = ttk.Scrollbar(fr, orient='vertical', command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        tv.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        return fr, tv

    def build_reg(self):
        f = self.tab_reg
        bar = ttk.Frame(f)
        bar.pack(fill='x', pady=(0, 6))
        ttk.Button(bar, text=T('b_refresh'), command=self.refresh).pack(side='left')
        ttk.Button(bar, text=T('b_rollback'), command=self.do_rollback).pack(side='left', padx=6)
        ttk.Button(bar, text=T('b_report'), command=self.do_report).pack(side='left')
        ttk.Button(bar, text=T('b_gitopen'), command=self.open_git).pack(side='left', padx=6)
        fr, self.tv_reg = self.tree(f, ('c_ver', 'c_id', 'c_title', 'c_kind', 'c_status', 'c_date', 'c_git'),
                                    (100, 175, 455, 80, 150, 115, 70), 18)
        fr.pack(fill='both', expand=True)
        for st, col in (('ANULAT', '#8a8a8a'), ('PROIECT', '#9a6400'), ('EROARE', '#b3261e'), ('ISTORIC', '#3a5a78')):
            self.tv_reg.tag_configure(st, foreground=col)

    def build_pkg(self):
        f = self.tab_pkg
        bar = ttk.Frame(f)
        bar.pack(fill='x', pady=(0, 6))
        ttk.Button(bar, text=T('b_refresh'), command=self.load_packages).pack(side='left')
        ttk.Button(bar, text=T('b_plan'), command=self.do_plan).pack(side='left', padx=6)
        ttk.Button(bar, text=T('b_apply'), command=self.do_apply).pack(side='left')
        self.v_git = tk.BooleanVar(value=self.st.get('git', True))
        self.v_push = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text=T('o_git'), variable=self.v_git).pack(side='left', padx=(16, 4))
        ttk.Checkbutton(bar, text=T('o_push'), variable=self.v_push).pack(side='left')
        ttk.Button(bar, text=T('b_folder'), command=lambda: os.startfile(self.cfg['packages_dir'])).pack(side='right')
        pw = ttk.PanedWindow(f, orient='vertical')
        pw.pack(fill='both', expand=True)
        fr, self.tv_pkg = self.tree(pw, ('c_id', 'c_title', 'c_kind', 'c_status', 'c_eff', 'c_items', 'c_applied'),
                                    (150, 520, 100, 110, 100, 70, 110), 7)
        self.tv_pkg.bind('<<TreeviewSelect>>', self.on_pkg)
        pw.add(fr, weight=1)
        self.t_note = tk.Text(pw, height=12, wrap='word', font=('Segoe UI', 10), padx=8, pady=6, relief='flat',
                              background='#fbfaf7')
        pw.add(self.t_note, weight=1)

    def build_diff(self):
        f = self.tab_diff
        bar = ttk.Frame(f)
        bar.pack(fill='x', pady=(0, 6))
        ttk.Label(bar, text=T('since')).pack(side='left')
        self.v_since = tk.StringVar(value=self.st.get('since', '2025-06-01'))
        ttk.Entry(bar, textvariable=self.v_since, width=12).pack(side='left', padx=4)
        ttk.Button(bar, text=T('b_scan'), command=self.do_scan).pack(side='left', padx=6)
        ttk.Button(bar, text=T('b_add'), command=self.add_roots).pack(side='left')
        fr, self.tv_diff = self.tree(f, ('c_modified', 'c_kind', 'c_state', 'c_id', 'c_path'), (100, 60, 110, 70, 700), 18)
        self.tv_diff.configure(selectmode='extended')
        fr.pack(fill='both', expand=True)
        self.tv_diff.tag_configure('LIPSESTE', foreground='#b3261e')
        self.tv_diff.tag_configure('MAI_NOU', foreground='#9a6400')
        self.tv_diff.tag_configure('LA_ZI', foreground='#5f6f5f')

    def build_exp(self):
        f = self.tab_exp
        g = ttk.Frame(f)
        g.pack(fill='both', expand=True)
        self.e = {}
        r = 0
        for key, w in (('f_id', 30), ('f_eff', 14)):
            ttk.Label(g, text=T(key)).grid(row=r, column=0, sticky='w', pady=2)
            self.e[key] = tk.StringVar()
            ttk.Entry(g, textvariable=self.e[key], width=w).grid(row=r, column=1, sticky='w', pady=2)
            r += 1
        ttk.Label(g, text=T('f_title')).grid(row=r, column=0, sticky='w')
        fr = ttk.Frame(g)
        fr.grid(row=r, column=1, sticky='we')
        self.e_title = {}
        for lg in ('ro', 'ru', 'en'):
            self.e_title[lg] = tk.StringVar()
            ttk.Entry(fr, textvariable=self.e_title[lg], width=40).pack(side='left', padx=(0, 4))
        r += 1
        ttk.Label(g, text=T('f_legal')).grid(row=r, column=0, sticky='w')
        self.e['f_legal'] = tk.StringVar()
        ttk.Entry(g, textvariable=self.e['f_legal'], width=100).grid(row=r, column=1, sticky='w', pady=2)
        r += 1
        ttk.Label(g, text=T('f_kind')).grid(row=r, column=0, sticky='w')
        fr = ttk.Frame(g)
        fr.grid(row=r, column=1, sticky='w')
        self.v_kind = tk.StringVar(value='legislativ')
        for k, lab in (('legislativ', 'k_legal'), ('functional', 'k_func'), ('corectie', 'k_fix')):
            ttk.Radiobutton(fr, text=T(lab), value=k, variable=self.v_kind).pack(side='left', padx=(0, 10))
        ttk.Label(fr, text='   ' + T('f_status')).pack(side='left')
        self.v_stat = tk.StringVar(value='lege')
        for k, lab in (('lege', 's_law'), ('proiect', 's_draft')):
            ttk.Radiobutton(fr, text=T(lab), value=k, variable=self.v_stat).pack(side='left', padx=(6, 0))
        r += 1
        self.txt = {}
        for key, h in (('f_roots', 5), ('f_ddl', 3), ('f_rows', 3)):
            ttk.Label(g, text=T(key)).grid(row=r, column=0, sticky='nw', pady=(6, 0))
            self.txt[key] = tk.Text(g, height=h, width=100, font=('Consolas', 10))
            self.txt[key].grid(row=r, column=1, sticky='we', pady=(6, 0))
            r += 1
        self.v_deps = tk.BooleanVar(value=True)
        ttk.Checkbutton(g, text=T('o_deps'), variable=self.v_deps).grid(row=r, column=1, sticky='w', pady=6)
        r += 1
        ttk.Button(g, text=T('b_export'), command=self.do_export).grid(row=r, column=1, sticky='w')
        g.columnconfigure(1, weight=1)

    # ------------------------------------------------------------------ schemele rapoartelor
    def build_sch(self):
        """Rapoartele țintei cu scheme salvate (A$LOB tip 5): schemele, descrierea (A$LOB tip 20 «md:univ/…»), captura schemei alese
        și imaginea raportului (A$LOB tip 21 «doc:<schema>/…»), deschiderea raportului în Excel / PDF."""
        f = self.tab_sch
        bar = ttk.Frame(f)
        bar.pack(fill='x', pady=(0, 6))
        ttk.Button(bar, text=T('b_refresh'), command=self.load_sch).pack(side='left')
        for kind, key in (('raport.xlsx', 'b_xlsx'), ('raport.pdf', 'b_pdf'), ('schema.jpg', 'b_shot')):
            ttk.Button(bar, text=T(key), command=lambda k=kind: self.open_doc(k)).pack(side='left', padx=(6, 0))
        pw = ttk.PanedWindow(f, orient='horizontal')
        pw.pack(fill='both', expand=True)
        left = ttk.Frame(pw)
        self.tv_rep = ttk.Treeview(left, columns=('n',), show='tree headings', height=8, selectmode='browse')
        self.tv_rep.heading('#0', text=T('c_report'))
        self.tv_rep.heading('n', text=T('c_schemes'))
        self.tv_rep.column('#0', width=330)
        self.tv_rep.column('n', width=60, anchor='e')
        self.tv_rep.pack(fill='both', expand=True)
        self.tv_rep.bind('<<TreeviewSelect>>', self.on_rep)
        self.tv_sch = ttk.Treeview(left, columns=('d', 'f'), show='headings', height=12, selectmode='browse')
        self.tv_sch.heading('d', text=T('c_scheme'))
        self.tv_sch.heading('f', text=T('c_docs'))
        self.tv_sch.column('d', width=250)
        self.tv_sch.column('f', width=140)
        self.tv_sch.pack(fill='both', expand=True, pady=(6, 0))
        self.tv_sch.bind('<<TreeviewSelect>>', self.on_sch)
        pw.add(left, weight=1)
        right = ttk.Frame(pw)
        self.t_sch = tk.Text(right, height=7, wrap='word', font=('Segoe UI', 10), relief='flat', background='#fbfaf7')
        self.t_sch.pack(fill='x')
        self.l_img = ttk.Label(right)
        self.l_img.pack(fill='both', expand=True, pady=(6, 0))
        self.v_img = tk.StringVar(value='raport.png')
        ib = ttk.Frame(right)
        ib.pack(fill='x')
        for kind, key in (('schema.jpg', 'o_schema'), ('raport.png', 'o_report')):
            ttk.Radiobutton(ib, text=T(key), value=kind, variable=self.v_img, command=self.on_sch).pack(side='left', padx=(0, 12))
        pw.add(right, weight=2)
        self.docs = {}

    def load_sch(self):
        if not self.need():
            return

        def work():
            c = self.dst.cur()
            c.execute("select a.obj_id, a.name0, (select p.name0 from A$ADM p where p.obj_id = a.parent_id), count(*) from A$ADM a "
                      "join A$LOB l on l.obj_id = a.obj_id and l.lob_type = 5 where a.obj_type = 3 and nvl(a.date_final, sysdate + 1) > sysdate "
                      "group by a.obj_id, a.name0, a.parent_id order by 4 desc")
            reps = c.fetchall()
            c.execute("select obj_id, lob_type, lob_name from A$LOB where lob_type in (20, 21) and (lob_name like 'doc:%' or lob_name like 'md:univ/%')")
            docs = {}
            for oid, lt, ln in c:
                docs.setdefault(oid, set()).add(ln)
            return reps, docs

        def done(r):
            reps, self.docs = r
            self.tv_rep.delete(*self.tv_rep.get_children())
            for oid, n, p, k in reps:
                self.tv_rep.insert('', 'end', iid=str(oid), text='%s  [%s]' % (n, p or ''), values=(k,))
        self.run(work, done)

    def on_rep(self, _=None):
        s = self.tv_rep.selection()
        if not s:
            return
        oid = int(s[0])
        c = self.dst.cur()
        c.execute("select lob_name, to_char(time_stamp, 'YYYY-MM-DD') from A$LOB where obj_id = :o and lob_type = 5 order by time_stamp desc", o=oid)
        self.tv_sch.delete(*self.tv_sch.get_children())
        have = self.docs.get(oid, set())
        for n, ts in c:
            k = sum(1 for d in have if d.startswith('doc:%s/' % n))
            self.tv_sch.insert('', 'end', iid=n, values=(n, ('%d · %s' % (k, ts)) if k else ts))

    def lob(self, oid, lt, name):
        c = self.dst.cur()
        c.execute("select lob_value from A$LOB where obj_id = :o and user_id = 0 and lob_type = :t and lob_name = :n", o=oid, t=lt, n=name)
        r = c.fetchone()
        return r[0].read() if r and r[0] is not None else None

    def on_sch(self, _=None):
        rs, ss = self.tv_rep.selection(), self.tv_sch.selection()
        if not rs or not ss:
            return
        oid, name = int(rs[0]), ss[0]
        self.t_sch.delete('1.0', 'end')
        md = self.lob(oid, 20, 'md:univ/%s.md' % name)
        if md:
            txt = md.decode('utf-8', 'replace')
            lg = {'ro': '## RO', 'ru': '## RU', 'en': '## EN'}[i18n.lang()]
            part = txt.split(lg, 1)[1].split('\n## ', 1)[0] if lg in txt else txt
            self.t_sch.insert('end', name + '\n' + part.strip())
        else:
            self.t_sch.insert('end', name + '\n' + T('m_nodoc'))
        img = self.lob(oid, 21, 'doc:%s/%s' % (name, self.v_img.get()))
        if img:
            import io
            from PIL import Image, ImageTk
            im = Image.open(io.BytesIO(img))
            w = max(self.l_img.winfo_width(), 600)
            im.thumbnail((w, int(w * 0.75)))
            self._ph = ImageTk.PhotoImage(im)
            self.l_img.configure(image=self._ph, text='')
        else:
            self.l_img.configure(image='', text=T('m_nodoc'))

    def open_doc(self, kind):
        import tempfile
        rs, ss = self.tv_rep.selection(), self.tv_sch.selection()
        if not rs or not ss:
            messagebox.showinfo(T('title'), T('m_pick'))
            return
        data = self.lob(int(rs[0]), 21, 'doc:%s/%s' % (ss[0], kind))
        if not data:
            messagebox.showinfo(T('title'), T('m_nodoc'))
            return
        fn = os.path.join(tempfile.gettempdir(), 'una_%s_%s' % (core.safe(ss[0]), kind))
        with open(fn, 'wb') as fh:
            fh.write(data)
        os.startfile(fn)

    def build_log(self):
        self.t_log = tk.Text(self.tab_log, wrap='none', font=('Consolas', 10), background='#1e1e1e', foreground='#e0e0e0')
        self.t_log.pack(fill='both', expand=True)

    # ------------------------------------------------------------------ utilitare
    def log(self, msg):
        self.q.put(('log', msg))

    def pump(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == 'log':
                    self.t_log.insert('end', val + '\n')
                    self.t_log.see('end')
                    self.status.configure(text=val[:160])
                elif kind == 'call':
                    val()
        except queue.Empty:
            pass
        self.root.after(100, self.pump)

    def run(self, fn, done=None):
        if self.busy:
            messagebox.showinfo(T('title'), T('m_busy'))
            return
        self.busy = True
        self.root.configure(cursor='watch')

        def work():
            try:
                res = fn()
                if done:
                    self.q.put(('call', lambda: done(res)))
            except Exception as e:  # noqa: BLE001
                self.log(T('m_err', e))
                self.log(traceback.format_exc().splitlines()[-1])
                self.q.put(('call', lambda: messagebox.showerror(T('title'), T('m_err', e))))
            finally:
                self.busy = False
                self.q.put(('call', lambda: self.root.configure(cursor='')))
        threading.Thread(target=work, daemon=True).start()

    def need(self, src=False):
        if self.dst is None or (src and self.src is None):
            messagebox.showinfo(T('title'), T('m_need_conn'))
            return False
        return True

    # ------------------------------------------------------------------ acțiuni
    def on_lang(self, _=None):
        lg = {v: k for k, v in i18n.NAMES.items()}[self.v_lang.get()]
        i18n.set_lang(lg)
        self.st['lang'] = lg
        save_settings(self.st)
        self.build()

    def connect(self, then=None):
        s, d = self.v_src.get(), self.v_dst.get()
        self.st.update(src=s, dst=d)
        save_settings(self.st)

        def work():
            if s == d:
                raise RuntimeError(T('m_same'))
            dst = conn.Env(d, self.cfg)
            core.ensure_registry(dst, self.log)
            src = conn.Env(s, self.cfg)
            self.log(T('m_conn', s, src.db, src.owner))
            self.log(T('m_conn', d, dst.db, dst.owner))
            return src, dst

        def done(r):
            self.src, self.dst = r
            self.refresh()
            if then:
                then()
        self.run(work, done)

    def refresh(self):
        if self.dst is None:
            return
        hist = core.history(self.dst)
        self.hist = hist
        self.tv_reg.delete(*self.tv_reg.get_children())
        lg = i18n.lang()
        for r in reversed(hist):
            st = T('st_' + r['status']) if ('st_' + (r['status'] or '')) in i18n.M else r['status']
            self.tv_reg.insert('', 'end', iid=str(r['nr']), tags=(r['status'],), values=(
                r['version'], r['upd_id'], r['title_' + lg] or r['title_ro'], r['kind'], st,
                r['applied_at'].strftime('%Y-%m-%d %H:%M') if r['applied_at'] else '', r['git_commit'] or ''))
        self.l_ver.configure(text=T('version', core.current_version(self.dst)) + '   ·   ' + self.dst.label)
        self.load_packages()

    def load_packages(self):
        self.pkgs = core.list_packages(self.cfg['packages_dir'])
        self.tv_pkg.delete(*self.tv_pkg.get_children())
        act = {}
        if self.dst is not None:
            for r in getattr(self, 'hist', []):
                if r['status'] in ('APLICAT', 'PROIECT') and not r['rolled_back_at']:
                    act[r['upd_id']] = r['version']
        for p in self.pkgs:
            m = p.m
            kind = {'legislativ': T('k_legal'), 'functional': T('k_func'), 'corectie': T('k_fix')}.get(m.get('kind'), m.get('kind'))
            stat = T('s_draft') if m.get('status') == 'proiect' else T('s_law')
            self.tv_pkg.insert('', 'end', iid=p.id, values=(p.id, pick(m.get('title')), kind, stat, m.get('effective') or '',
                                                            len(m['items']), act.get(p.id, '—')))

    def sel_pkg(self):
        s = self.tv_pkg.selection()
        if not s:
            messagebox.showinfo(T('title'), T('m_pick'))
            return None
        return next(p for p in self.pkgs if p.id == s[0])

    def on_pkg(self, _=None):
        s = self.tv_pkg.selection()
        if not s:
            return
        p = next(x for x in self.pkgs if x.id == s[0])
        m = p.m
        self.t_note.delete('1.0', 'end')
        self.t_note.insert('end', pick(m.get('title')) + '\n', 'h')
        self.t_note.insert('end', '%s: %s\n' % (T('c_legal'), pick(m.get('legal'))))
        self.t_note.insert('end', '%s: %s   ·   %s: %s\n\n' % (T('src'), m['source']['label'], T('c_eff'), m.get('effective') or '-'))
        self.t_note.insert('end', p.note(i18n.lang()) + '\n')
        for it in m['items']:
            if it['type'] == 'cfg':
                line = 'cfg   %s  (%d)  %s' % (it['section'], it['nodes'], it['path'])
            elif it['type'] == 'ddl':
                line = 'ddl   %s %s  [%s]' % (it['otype'], it['name'], it['mode'])
            elif it['type'] == 'rows':
                line = 'data  %s  %d  [%s]' % (it['table'], it['count'], it['mode'])
            else:
                line = 'sql   %s' % it['name']
            self.t_note.insert('end', line + '\n', 'mono')
        self.t_note.tag_configure('h', font=('Segoe UI', 12, 'bold'))
        self.t_note.tag_configure('mono', font=('Consolas', 10), foreground='#444')

    def do_plan(self, then=None):
        p = self.sel_pkg()
        if not p or not self.need():
            return

        def done(lines):
            self.t_note.delete('1.0', 'end')
            self.t_note.insert('end', lines[0] + '\n', 'h')
            for line in lines[1:]:
                self.t_note.insert('end', '•  ' + line + '\n')
            self.t_note.tag_configure('h', font=('Segoe UI', 12, 'bold'))
            if then:
                then()
        self.run(lambda: core.plan(p, self.dst, self.log), done)

    def do_apply(self):
        p = self.sel_pkg()
        if not p or not self.need():
            return
        if not messagebox.askyesno(T('title'), T('q_apply', p.id, self.dst.label)):
            return
        self.st['git'] = self.v_git.get()
        save_settings(self.st)
        o = {'git': self.v_git.get(), 'push': self.v_push.get()}
        self.run(lambda: core.apply(p, self.dst, o, self.log), lambda v: (self.refresh(), self.nb.select(self.tab_reg)))

    def do_rollback(self):
        s = self.tv_reg.selection()
        if not s or not self.need():
            messagebox.showinfo(T('title'), T('m_pick'))
            return
        r = next(x for x in self.hist if str(x['nr']) == s[0])
        if not messagebox.askyesno(T('title'), T('q_rollback', r['upd_id'], self.dst.label)):
            return
        pdir = os.path.join(self.cfg['packages_dir'], core.safe(r['upd_id']))
        o = {'git': self.v_git.get(), 'push': self.v_push.get(), 'pkg_dir': pdir if os.path.isdir(pdir) else None}
        self.run(lambda: core.rollback(self.dst, r['upd_id'], o, self.log), lambda v: self.refresh())

    def do_report(self):
        if not self.need():
            return
        fn = os.path.join(HERE, 'reports', 'registru_%s_%s.html' % (self.dst.owner, self.dst.db.lower()))
        os.makedirs(os.path.dirname(fn), exist_ok=True)
        with open(fn, 'w', encoding='utf-8') as fh:
            fh.write(report.registry_html(self.dst.label, core.history(self.dst), core.current_version(self.dst)))
        self.log(T('m_report', fn))
        webbrowser.open('file:///' + fn.replace('\\', '/') + '#' + i18n.lang())

    def open_git(self):
        repo = self.cfg['profiles'][self.v_dst.get()].get('git')
        if repo and os.path.isdir(repo):
            os.startfile(repo)
        else:
            messagebox.showinfo(T('title'), T('m_git_none'))

    def do_scan(self, then=None):
        if not self.need(True):
            return
        since = dt.datetime.fromisoformat(self.v_since.get().strip())
        self.st['since'] = self.v_since.get().strip()
        save_settings(self.st)

        def done(rows):
            self.tv_diff.delete(*self.tv_diff.get_children())
            for r in rows:
                st = {'LIPSESTE': T('p_new'), 'MAI_NOU': T('c_modified'), 'LA_ZI': '='}.get(r['state'], r['state'])
                self.tv_diff.insert('', 'end', iid=str(r['id']), tags=(r['state'],),
                                    values=(r['modified'].strftime('%Y-%m-%d'), r['type'], st, r['id'], r['path']))
            self.log(T('m_scan', since.date(), len(rows)))
            if then:
                then()
        self.run(lambda: core.scan_new(self.src, self.dst, since), done)

    def add_roots(self):
        ids = self.tv_diff.selection()
        if ids:
            self.txt['f_roots'].insert('end', '\n'.join(ids) + '\n')
            self.nb.select(self.tab_exp)

    def do_export(self):
        if not self.need(True):
            return
        pid = self.e['f_id'].get().strip()
        if not pid:
            messagebox.showinfo(T('title'), T('f_id'))
            return
        spec = {'id': pid, 'kind': self.v_kind.get(), 'status': self.v_stat.get(), 'effective': self.e['f_eff'].get().strip() or None,
                'title': {lg: v.get().strip() for lg, v in self.e_title.items() if v.get().strip()},
                'legal': {'ro': self.e['f_legal'].get().strip()},
                'roots': [{'key': x.strip()} for x in self.txt['f_roots'].get('1.0', 'end').splitlines() if x.strip()],
                'ddl': [], 'rows': []}
        for x in self.txt['f_ddl'].get('1.0', 'end').replace(',', '\n').splitlines():
            x = x.strip()
            if x:
                t, _, n = x.rpartition(':')
                spec['ddl'].append({'name': n, 'type': t or None})
        for x in self.txt['f_rows'].get('1.0', 'end').splitlines():
            if x.strip():
                parts = [y.strip() for y in x.split('|')]
                spec['rows'].append({'table': parts[0], 'key': [k.strip() for k in parts[1].split(',')], 'where': parts[2] if len(parts) > 2 else ''})
        tgt = self.dst if self.v_deps.get() else None
        self.run(lambda: core.export_package(self.src, spec, self.cfg['packages_dir'], tgt, self.log),
                 lambda p: (self.load_packages(), self.nb.select(self.tab_pkg)))

    def close(self):
        self.st['geometry'] = self.root.geometry()
        save_settings(self.st)
        self.root.destroy()

    # ------------------------------------------------------------------ captură automată
    def shot(self, fn):
        import ctypes
        from ctypes import wintypes
        from PIL import ImageGrab
        self.root.attributes('-topmost', True)
        self.root.update()
        rc = wintypes.RECT()
        hwnd = int(self.root.wm_frame(), 16)
        ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rc))
        ImageGrab.grab(bbox=(rc.left + 7, rc.top, rc.right - 7, rc.bottom - 7), all_screens=True).save(fn)
        self.log('captură: %s' % fn)


def parse(argv):
    a = {}
    i = 0
    while i < len(argv):
        k = argv[i].lstrip('-')
        if k in ('plan', 'scan', 'apply_noconfirm'):
            a[k] = True
            i += 1
        else:
            a[k] = argv[i + 1]
            i += 2
    return a


def main():
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001
        pass
    args = parse(sys.argv[1:])
    root = tk.Tk()
    app = App(root, args)
    if args.get('shot'):
        tabs = {'reg': app.tab_reg, 'pkg': app.tab_pkg, 'diff': app.tab_diff, 'exp': app.tab_exp, 'log': app.tab_log, 'sch': app.tab_sch}

        def finish():
            def grab():
                try:
                    app.shot(args['shot'])
                except Exception as e:  # noqa: BLE001
                    print('captură eșuată: %s' % e)
                finally:
                    root.after(300, root.destroy)
            root.after(1200, grab)
        root.after(90000, root.destroy)          # plasă de siguranță pentru rularea automată

        def after_conn():
            app.nb.select(tabs[args.get('tab', 'reg')])
            if args.get('select'):
                app.tv_pkg.selection_set(args['select'])
                app.tv_pkg.see(args['select'])
                app.on_pkg()
            if args.get('tab') == 'sch':                 # captura filei «Schemele rapoartelor»: raportul și schema date
                def pick():
                    app.tv_rep.selection_set(args.get('rep', '754'))
                    app.tv_rep.see(args.get('rep', '754'))
                    app.root.update()
                    app.on_rep()
                    app.root.update()
                    if args.get('schema'):
                        app.v_img.set(args.get('img', 'raport.png'))
                        app.tv_sch.selection_set(args['schema'])
                        app.tv_sch.see(args['schema'])
                        app.root.update()
                        app.on_sch()
                    finish()
                app.load_sch()
                root.after(6000, pick)
                return
            if args.get('plan'):
                app.do_plan(finish)
            elif args.get('scan'):
                app.do_scan(finish)
            else:
                if args.get('tab') == 'exp' and args.get('demo'):
                    d = json.loads(args['demo'])
                    app.e['f_id'].set(d.get('id', ''))
                    app.e['f_eff'].set(d.get('eff', ''))
                    for lg in ('ro', 'ru', 'en'):
                        app.e_title[lg].set(d.get(lg, ''))
                    app.e['f_legal'].set(d.get('legal', ''))
                    app.txt['f_roots'].insert('end', d.get('roots', ''))
                    app.txt['f_rows'].insert('end', d.get('rows', ''))
                finish()
        root.after(300, lambda: app.connect(after_conn))
    root.mainloop()


if __name__ == '__main__':
    main()
