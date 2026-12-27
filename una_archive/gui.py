"""Окно управления архивами UNA (tkinter, стандартная библиотека)."""
import json
import os
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import config as C
from . import dpump as D
from . import logparse as L
from . import packager as P


class App(tk.Tk):
    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.title('Архивы схем UNA')
        self.geometry('1180x760')
        self.minsize(900, 560)
        style = ttk.Style(self)
        try:
            style.theme_use('vista')
        except tk.TclError:
            pass
        style.configure('Treeview', rowheight=22)
        self.status = tk.StringVar(value='Готово')
        nb = self.nb = ttk.Notebook(self)
        nb.pack(fill='both', expand=True, padx=8, pady=(8, 0))
        self._jobs_tab(nb)
        self._log_tab(nb)
        self._arch_tab(nb)
        self._cfg_tab(nb)
        ttk.Label(self, textvariable=self.status, anchor='w').pack(fill='x', padx=10, pady=4)
        self.after(300, self.refresh_jobs)
        self.after(400, self.refresh_archives)

    # ---------- фоновые операции ----------
    def bg(self, title, func, done=None):
        self.status.set(title + '…')
        self.config(cursor='watch')

        def work():
            try:
                res, err = func(), None
            except Exception as e:  # показать ошибку в окне, не ронять GUI
                res, err = None, e
            self.after(0, finish, res, err)

        def finish(res, err):
            self.config(cursor='')
            if err:
                self.status.set('Ошибка: %s' % err)
                messagebox.showerror(title, str(err))
            else:
                self.status.set(title + ': готово')
                if done:
                    done(res)
        threading.Thread(target=work, daemon=True).start()

    @staticmethod
    def tree(parent, cols, widths):
        frame = ttk.Frame(parent)
        tv = ttk.Treeview(frame, columns=cols, show='headings', selectmode='browse')
        for c, w in zip(cols, widths):
            tv.heading(c, text=c, command=lambda c=c, tv=tv: App.sort(tv, c, False))
            tv.column(c, width=w, anchor='e' if c in ('строк', 'размер', 'таблиц') else 'w')
        sb = ttk.Scrollbar(frame, orient='vertical', command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        tv.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        return frame, tv

    @staticmethod
    def sort(tv, col, rev):
        items = [(tv.set(k, col), k) for k in tv.get_children('')]

        def key(v):
            s = v[0].replace(' ', '')
            try:
                return (0, float(s))
            except ValueError:
                return (1, v[0].lower())
        items.sort(key=key, reverse=rev)
        for i, (_v, k) in enumerate(items):
            tv.move(k, '', i)
        tv.heading(col, command=lambda: App.sort(tv, col, not rev))

    # ---------- Задания ----------
    def _jobs_tab(self, nb):
        f = ttk.Frame(nb, padding=8)
        nb.add(f, text='Задания архивации')
        bar = ttk.Frame(f)
        bar.pack(fill='x')
        self.ours = tk.BooleanVar(value=True)
        self.auto = tk.BooleanVar(value=False)
        ttk.Button(bar, text='Обновить', command=self.refresh_jobs).pack(side='left')
        ttk.Checkbutton(bar, text='Только свои (UNAARCH_*, TC01_*)', variable=self.ours,
                        command=self.refresh_jobs).pack(side='left', padx=8)
        ttk.Checkbutton(bar, text='Автообновление 30 с', variable=self.auto, command=self._autotick).pack(side='left')
        ttk.Separator(bar, orient='vertical').pack(side='left', fill='y', padx=10)
        ttk.Label(bar, text='Профиль').pack(side='left')
        self.profile = tk.StringVar(value=next(iter(self.cfg['profiles'])))
        ttk.Combobox(bar, textvariable=self.profile, values=list(self.cfg['profiles']), width=12,
                     state='readonly').pack(side='left', padx=4)
        self.part = tk.StringVar(value='both')
        ttk.Combobox(bar, textvariable=self.part, values=['both', 'main', 'aux'], width=6,
                     state='readonly').pack(side='left')
        ttk.Button(bar, text='Запустить выгрузку', command=self.start_export).pack(side='left', padx=6)
        ttk.Button(bar, text='Остановить выбранное', command=self.stop_job).pack(side='right')
        ttk.Button(bar, text='Лог выбранного', command=self.open_selected_log).pack(side='right', padx=6)
        pw = ttk.PanedWindow(f, orient='vertical')
        pw.pack(fill='both', expand=True, pady=8)
        fr, self.jobs_tv = self.tree(pw, ('владелец', 'задание', 'операция', 'режим', 'состояние'),
                                     (120, 300, 90, 90, 140))
        pw.add(fr, weight=3)
        fr2 = ttk.LabelFrame(pw, text='Файлы архивации на сервере и ход выбранного задания', padding=4)
        self.remote_txt = tk.Text(fr2, height=10, font=('Consolas', 9), wrap='none')
        self.remote_txt.pack(fill='both', expand=True)
        pw.add(fr2, weight=2)
        self.jobs_tv.bind('<<TreeviewSelect>>', lambda e: self.show_progress())

    def _autotick(self):
        if self.auto.get():
            self.refresh_jobs()
            self.after(30000, self._autotick)

    def refresh_jobs(self):
        def done(res):
            jobs, files = res
            self.jobs_tv.delete(*self.jobs_tv.get_children())
            for j in jobs:
                self.jobs_tv.insert('', 'end', values=(j['owner'], j['job'], j['operation'], j['mode'], j['state']))
            # законченные свои задания (только файлы .state) — тоже в список
            known = {j['job'] for j in jobs}
            for line in files:
                name = line.split()[-1].rsplit('/', 1)[-1]
                if name.endswith('.state') and name[:-6] not in known:
                    self.jobs_tv.insert('', 'end', values=('SYS', name[:-6], 'EXPORT', 'SCHEMA', 'завершено (файлы)'))
            self.remote_txt.delete('1.0', 'end')
            self.remote_txt.insert('end', '\n'.join(files) or '(файлов нет)')
        self.bg('Задания на сервере', lambda: (D.jobs(self.cfg, self.ours.get()), D.list_remote(self.cfg)), done)

    def selected_job(self):
        sel = self.jobs_tv.selection()
        return self.jobs_tv.item(sel[0])['values'][1] if sel else None

    def show_progress(self):
        tag = self.selected_job()
        if not tag or not D.is_ours(self.cfg, str(tag)):
            return

        def done(pr):
            self.remote_txt.delete('1.0', 'end')
            self.remote_txt.insert('end', pr['state'] + '\n' + '\n'.join('ход: ' + l for l in pr['longops']))
        self.bg('Ход %s' % tag, lambda: D.progress(self.cfg, str(tag)), done)

    def start_export(self):
        prof, part = self.profile.get(), self.part.get()
        p = self.cfg['profiles'][prof]
        sch = (p['schemas'] if part in ('main', 'both') else []) + (p.get('aux', []) if part in ('aux', 'both') else [])
        if not messagebox.askyesno('Выгрузка', 'Запустить на сервере выгрузку Data Pump схем:\n%s ?\n\n'
                                   'Задание идёт фоном; файлы остаются в каталоге %s.' % (', '.join(sch), self.cfg['remote_dir'])):
            return
        parts = ['main', 'aux'] if part == 'both' else [part]
        self.bg('Запуск выгрузки', lambda: [D.start_export(self.cfg, prof, x) for x in parts
                                             if x == 'main' or p.get('aux')],
                lambda tags: (messagebox.showinfo('Выгрузка', 'Запущено:\n' + '\n'.join(tags)), self.refresh_jobs()))

    def stop_job(self):
        tag = self.selected_job()
        if not tag:
            return
        if not D.is_ours(self.cfg, str(tag)):
            messagebox.showwarning('Остановка', 'Чужие задания не останавливаются.')
            return
        if messagebox.askyesno('Остановка', 'Остановить задание %s? Файлы дампа будут неполными.' % tag):
            self.bg('Остановка', lambda: D.stop(self.cfg, str(tag)), lambda r: self.refresh_jobs())

    def open_selected_log(self):
        tag = self.selected_job()
        if tag:
            self.log_src.set(str(tag))
            self.nb_select(1)
            self.load_log()

    def nb_select(self, i):
        self.nb.select(i)

    # ---------- Логи ----------
    def _log_tab(self, nb):
        f = ttk.Frame(nb, padding=8)
        nb.add(f, text='Логи')
        bar = ttk.Frame(f)
        bar.pack(fill='x')
        ttk.Label(bar, text='Задание на сервере или файл:').pack(side='left')
        self.log_src = tk.StringVar()
        ttk.Entry(bar, textvariable=self.log_src, width=48).pack(side='left', padx=4)
        ttk.Button(bar, text='Загрузить', command=self.load_log).pack(side='left')
        ttk.Button(bar, text='Файл…', command=self.pick_log).pack(side='left', padx=4)
        self.follow = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text='Следить (15 с)', variable=self.follow, command=self._follow).pack(side='left', padx=8)
        ttk.Label(bar, text='Фильтр таблиц').pack(side='left', padx=(16, 2))
        self.flt = tk.StringVar()
        self.flt.trace_add('write', lambda *a: self.fill_tables())
        ttk.Entry(bar, textvariable=self.flt, width=18).pack(side='left')
        self.summary = tk.Text(f, height=6, font=('Consolas', 10), wrap='none')
        self.summary.pack(fill='x', pady=6)
        pw = ttk.PanedWindow(f, orient='horizontal')
        pw.pack(fill='both', expand=True)
        fr, self.tab_tv = self.tree(pw, ('схема', 'таблица', 'строк', 'размер'), (120, 280, 90, 90))
        pw.add(fr, weight=2)
        right = ttk.Notebook(pw)
        pw.add(right, weight=3)
        self.err_txt = tk.Text(right, font=('Consolas', 9), wrap='none', foreground='#a33')
        self.raw_txt = tk.Text(right, font=('Consolas', 9), wrap='none')
        right.add(self.err_txt, text='Ошибки ORA-')
        right.add(self.raw_txt, text='Лог целиком')
        sbar = ttk.Frame(f)
        sbar.pack(fill='x', pady=(4, 0))
        ttk.Label(sbar, text='Поиск в логе').pack(side='left')
        self.find = tk.StringVar()
        ttk.Entry(sbar, textvariable=self.find, width=30).pack(side='left', padx=4)
        ttk.Button(sbar, text='Найти', command=self.find_next).pack(side='left')
        self.parsed = None

    def pick_log(self):
        p = filedialog.askopenfilename(title='Лог Data Pump', initialdir=self.cfg['local_root'],
                                       filetypes=[('Логи', '*.log'), ('Все', '*.*')])
        if p:
            self.log_src.set(p)
            self.load_log()

    def load_log(self):
        src = self.log_src.get().strip()
        if not src:
            return
        if os.path.exists(src):
            get = lambda: L.read_log(src)
        else:
            get = lambda: D.fetch_log(self.cfg, src.upper())

        def done(text):
            self.parsed = L.parse(text)
            self.summary.delete('1.0', 'end')
            self.summary.insert('end', L.summary_text(self.parsed).split('\nОшибок')[0] +
                                '\nОшибок/предупреждений ORA-: %d   строк лога: %d' % (len(self.parsed['errors']), self.parsed['lines']))
            self.err_txt.delete('1.0', 'end')
            self.err_txt.insert('end', '\n'.join('стр.%d: %s' % e for e in self.parsed['errors']) or 'ошибок нет')
            self.raw_txt.delete('1.0', 'end')
            self.raw_txt.insert('end', text)
            self.raw_txt.see('end')
            self.fill_tables()
        self.bg('Лог %s' % os.path.basename(src), get, done)

    def fill_tables(self):
        if not self.parsed:
            return
        q = self.flt.get().strip().upper()
        self.tab_tv.delete(*self.tab_tv.get_children())
        for t in sorted(self.parsed['tables'], key=lambda t: -t['rows']):
            if q and q not in t['table'].upper() and q not in t['owner'].upper():
                continue
            self.tab_tv.insert('', 'end', values=(t['owner'], t['table'] + (':' + t['part'] if t['part'] else ''),
                                                  t['rows'], t['size']))

    def _follow(self):
        if self.follow.get():
            self.load_log()
            self.after(15000, self._follow)

    def find_next(self):
        s = self.find.get()
        if not s:
            return
        start = self.raw_txt.index('insert +1c')
        pos = self.raw_txt.search(s, start, nocase=True, stopindex='end') or self.raw_txt.search(s, '1.0', nocase=True)
        if pos:
            self.raw_txt.tag_remove('hit', '1.0', 'end')
            self.raw_txt.tag_add('hit', pos, '%s+%dc' % (pos, len(s)))
            self.raw_txt.tag_config('hit', background='#ffe08a')
            self.raw_txt.mark_set('insert', pos)
            self.raw_txt.see(pos)

    # ---------- Архивы ----------
    def _arch_tab(self, nb):
        f = ttk.Frame(nb, padding=8)
        nb.add(f, text='Архивы')
        bar = ttk.Frame(f)
        bar.pack(fill='x')
        ttk.Button(bar, text='Обновить', command=self.refresh_archives).pack(side='left')
        ttk.Button(bar, text='Проверить', command=self.verify_archive).pack(side='left', padx=4)
        ttk.Button(bar, text='Открыть папку', command=self.open_archive).pack(side='left')
        ttk.Separator(bar, orient='vertical').pack(side='left', fill='y', padx=10)
        ttk.Label(bar, text='Собрать: тег main').pack(side='left')
        self.tag_main = tk.StringVar()
        ttk.Entry(bar, textvariable=self.tag_main, width=30).pack(side='left', padx=2)
        ttk.Label(bar, text='aux').pack(side='left')
        self.tag_aux = tk.StringVar()
        ttk.Entry(bar, textvariable=self.tag_aux, width=30).pack(side='left', padx=2)
        ttk.Button(bar, text='Собрать архив', command=self.build_archive).pack(side='left', padx=4)
        pw = ttk.PanedWindow(f, orient='vertical')
        pw.pack(fill='both', expand=True, pady=8)
        fr, self.arch_tv = self.tree(pw, ('имя', 'вид', 'размер', 'изменён', 'заголовок'), (330, 60, 90, 130, 420))
        pw.add(fr, weight=1)
        self.readme = tk.Text(pw, font=('Consolas', 9), wrap='word')
        pw.add(self.readme, weight=3)
        self.arch_tv.bind('<<TreeviewSelect>>', lambda e: self.show_readme())

    def refresh_archives(self):
        self.arch_tv.delete(*self.arch_tv.get_children())
        for a in P.list_local(self.cfg):
            self.arch_tv.insert('', 'end', iid=a['path'], values=(a['name'], a['kind'], L.human(a['size']),
                                                                  a['mtime'], a['title']))

    def sel_archive(self):
        sel = self.arch_tv.selection()
        return sel[0] if sel else None

    def show_readme(self):
        p = self.sel_archive()
        self.readme.delete('1.0', 'end')
        if p and os.path.isdir(p):
            self.readme.insert('end', open(os.path.join(p, 'README.md'), encoding='utf-8').read())

    def verify_archive(self):
        p = self.sel_archive()
        if p and os.path.isdir(p):
            self.bg('Проверка', lambda: P.verify(p, self.cfg),
                    lambda r: messagebox.showinfo('Проверка: %s' % ('OK' if r[0] else 'ОШИБКИ'), '\n'.join(r[1][-25:])))

    def open_archive(self):
        p = self.sel_archive()
        if p:
            subprocess.Popen(['explorer', p if os.path.isdir(p) else os.path.dirname(p)])

    def build_archive(self):
        tags = {'main': self.tag_main.get().strip().upper()}
        if self.tag_aux.get().strip():
            tags['aux'] = self.tag_aux.get().strip().upper()
        if not tags['main']:
            messagebox.showwarning('Сборка', 'Укажите тег завершённой выгрузки основных схем.')
            return
        self.bg('Сборка архива', lambda: P.build(self.cfg, self.profile.get(), tags),
                lambda r: (self.refresh_archives(), messagebox.showinfo('Сборка', 'Готово:\n%s' % r[1])))

    # ---------- Настройки ----------
    def _cfg_tab(self, nb):
        f = ttk.Frame(nb, padding=8)
        nb.add(f, text='Настройки')
        ttk.Label(f, text='Файл: %s  (адрес сервера и ключ — локальные данные, в git не кладутся)'
                  % self.cfg['_path']).pack(anchor='w')
        self.cfg_txt = tk.Text(f, font=('Consolas', 10))
        self.cfg_txt.pack(fill='both', expand=True, pady=6)
        self.cfg_txt.insert('end', json.dumps({k: v for k, v in self.cfg.items() if not k.startswith('_')},
                                              ensure_ascii=False, indent=2))
        ttk.Button(f, text='Сохранить', command=self.save_cfg).pack(anchor='e')

    def save_cfg(self):
        try:
            data = json.loads(self.cfg_txt.get('1.0', 'end'))
        except ValueError as e:
            messagebox.showerror('Настройки', 'Ошибка JSON: %s' % e)
            return
        data['_path'] = self.cfg['_path']
        self.cfg = data
        self.status.set('Сохранено: %s' % C.save(data))


def run(cfg):
    App(cfg).mainloop()
    return 0
