"""Trei limbi pentru instrumentul de actualizări UNA: ro (implicit), ru, en.
Limba scripturilor — variabila de mediu UNA_LANG; fereastra o schimbă din lista «Limba» și o păstrează în settings.json.
T('cheie', *args) întoarce textul în limba curentă.
"""
import os

LANGS = ('ro', 'ru', 'en')
NAMES = {'ro': 'Română', 'ru': 'Русский', 'en': 'English'}
_cur = [None]


def lang():
    if _cur[0]:
        return _cur[0]
    v = os.environ.get('UNA_LANG', 'ro').lower()[:2]
    return v if v in LANGS else 'ro'


def set_lang(v):
    _cur[0] = v if v in LANGS else 'ro'
    os.environ['UNA_LANG'] = _cur[0]


def T(key, *args):
    t = M.get(key)
    if t is None:
        s = key
    else:
        s = t[LANGS.index(lang())]
    return s % args if args else s


def pick(d):
    """Textul dintr-un dicționar {ro, ru, en} (manifestul pachetului) în limba curentă, cu româna ca rezervă."""
    if not isinstance(d, dict):
        return d or ''
    return d.get(lang()) or d.get('ro') or next(iter(d.values()), '')


M = {
    # fereastra
    'title': ('Actualizări UNA — transfer între configurații', 'Обновления UNA — перенос между конфигурациями',
              'UNA updates — transfer between configurations'),
    'lang': ('Limba', 'Язык', 'Language'),
    'src': ('Sursa', 'Источник', 'Source'),
    'dst': ('Ținta', 'Приёмник', 'Target'),
    'connect': ('Conectare', 'Подключить', 'Connect'),
    'version': ('Versiunea configurației: %s', 'Версия конфигурации: %s', 'Configuration version: %s'),
    'not_conn': ('neconectat', 'не подключено', 'not connected'),
    'tab_reg': ('Registrul actualizărilor', 'Реестр обновлений', 'Update registry'),
    'tab_pkg': ('Pachete', 'Пакеты', 'Packages'),
    'tab_exp': ('Pachet nou din sursă', 'Новый пакет из источника', 'New package from source'),
    'tab_diff': ('Ce e nou în sursă', 'Что нового в источнике', "What's new in the source"),
    'tab_log': ('Jurnal', 'Журнал', 'Log'),
    'tab_sch': ('Schemele rapoartelor', 'Схемы отчётов', 'Report schemas'),
    'c_report': ('Raportul [grupul]', 'Отчёт [группа]', 'Report [group]'),
    'c_schemes': ('Scheme', 'Схем', 'Schemas'),
    'c_scheme': ('Schema salvată', 'Сохранённая схема', 'Saved schema'),
    'c_docs': ('Documentație', 'Документация', 'Documentation'),
    'b_xlsx': ('Raportul în Excel', 'Отчёт в Excel', 'Report in Excel'),
    'b_pdf': ('Raportul în PDF', 'Отчёт в PDF', 'Report in PDF'),
    'b_shot': ('Captura schemei', 'Скриншот схемы', 'Schema screenshot'),
    'o_schema': ('Schema aleasă în client', 'Схема, выбранная в клиенте', 'Schema selected in the client'),
    'o_report': ('Exemplul raportului', 'Пример отчёта', 'Report example'),
    'm_nodoc': ('fără documentație pentru această schemă', 'для этой схемы нет документации', 'no documentation for this schema'),
    'c_id': ('Cod', 'Код', 'Code'),
    'c_ver': ('Versiunea', 'Версия', 'Version'),
    'c_title': ('Denumirea', 'Название', 'Title'),
    'c_kind': ('Tipul', 'Тип', 'Kind'),
    'c_status': ('Starea', 'Состояние', 'Status'),
    'c_date': ('Aplicat', 'Применено', 'Applied'),
    'c_git': ('Commit git', 'Коммит git', 'Git commit'),
    'c_legal': ('Temeiul', 'Основание', 'Legal basis'),
    'c_eff': ('În vigoare din', 'Действует с', 'Effective from'),
    'c_items': ('Elemente', 'Элементы', 'Items'),
    'c_applied': ('În țintă', 'В приёмнике', 'In target'),
    'c_modified': ('Modificat', 'Изменён', 'Modified'),
    'c_path': ('Locul în arbore', 'Место в дереве', 'Tree path'),
    'c_state': ('Față de țintă', 'Относительно приёмника', 'Against target'),
    'b_refresh': ('Reîmprospătează', 'Обновить', 'Refresh'),
    'b_rollback': ('Anulează actualizarea', 'Откатить обновление', 'Roll back update'),
    'b_plan': ('Plan (comparare cu ținta)', 'План (сравнение с приёмником)', 'Plan (compare with target)'),
    'b_apply': ('Aplică în țintă', 'Применить в приёмнике', 'Apply to target'),
    'b_folder': ('Folderul pachetelor…', 'Папка пакетов…', 'Packages folder…'),
    'b_export': ('Creează pachetul', 'Создать пакет', 'Create package'),
    'b_scan': ('Caută noutățile', 'Найти новое', 'Find what is new'),
    'b_add': ('Adaugă în pachet', 'Добавить в пакет', 'Add to package'),
    'b_report': ('Registrul în HTML', 'Реестр в HTML', 'Registry as HTML'),
    'b_gitopen': ('Deschide depozitul git', 'Открыть репозиторий git', 'Open git repository'),
    'o_git': ('Commit în git-ul configurației', 'Коммит в git конфигурации', 'Commit to the configuration git'),
    'o_push': ('push (GitHub)', 'push (GitHub)', 'push (GitHub)'),
    'o_replace': ('Înlocuiește nodurile existente', 'Заменять существующие узлы', 'Replace existing nodes'),
    'o_deps': ('Adaugă obiectele DB care lipsesc în țintă', 'Добавить объекты БД, которых нет в приёмнике',
               'Add DB objects missing in the target'),
    'since': ('Modificate după', 'Изменены после', 'Modified after'),
    'f_id': ('Codul pachetului', 'Код пакета', 'Package code'),
    'f_title': ('Denumirea (ro / ru / en)', 'Название (ro / ru / en)', 'Title (ro / ru / en)'),
    'f_legal': ('Temeiul legal', 'Правовое основание', 'Legal basis'),
    'f_kind': ('Tipul', 'Тип', 'Kind'),
    'f_status': ('Statutul normei', 'Статус нормы', 'Rule status'),
    'f_eff': ('În vigoare din (AAAA-LL-ZZ)', 'Действует с (ГГГГ-ММ-ДД)', 'Effective from (YYYY-MM-DD)'),
    'f_roots': ('Noduri de configurație (OBJ_ID sau SECTION, câte unul pe rând)',
                'Узлы конфигурации (OBJ_ID или SECTION, по одному в строке)',
                'Configuration nodes (OBJ_ID or SECTION, one per line)'),
    'f_ddl': ('Obiecte DB (NUME sau TIP:NUME)', 'Объекты БД (ИМЯ или ТИП:ИМЯ)', 'DB objects (NAME or TYPE:NAME)'),
    'f_rows': ('Rânduri de date (TABEL | cheie | condiție)', 'Строки данных (ТАБЛИЦА | ключ | условие)',
               'Data rows (TABLE | key | condition)'),
    'k_legal': ('legislativ', 'законодательное', 'legislative'),
    'k_func': ('funcțional', 'функциональное', 'functional'),
    'k_fix': ('corecție', 'исправление', 'fix'),
    'k_hist': ('istoric', 'история', 'history'),
    's_law': ('lege în vigoare', 'действующая норма', 'law in force'),
    's_draft': ('proiect', 'проект', 'draft'),
    'st_APLICAT': ('aplicat', 'применено', 'applied'),
    'st_ANULAT': ('anulat', 'откачено', 'rolled back'),
    'st_PROIECT': ('aplicat (proiect de lege)', 'применено (проект закона)', 'applied (draft law)'),
    'st_ISTORIC': ('aplicat înainte de registru', 'применено до реестра', 'applied before the registry'),
    'yes': ('da', 'да', 'yes'),
    'no': ('nu', 'нет', 'no'),
    # mesaje
    'm_conn': ('conectat: %s (baza %s, schema %s)', 'подключено: %s (база %s, схема %s)', 'connected: %s (database %s, schema %s)'),
    'm_protected': ('baza %s este protejată (numai citire): nu poate fi țintă', 'база %s защищена (только чтение): не может быть приёмником',
                    'database %s is protected (read only): it cannot be a target'),
    'm_same': ('sursa și ținta sunt aceeași schemă', 'источник и приёмник — одна и та же схема', 'source and target are the same schema'),
    'm_reg_new': ('registrul actualizărilor creat în %s', 'реестр обновлений создан в %s', 'update registry created in %s'),
    'm_exported': ('pachetul %s scris în %s: %d noduri, %d obiecte DB, %d rânduri',
                   'пакет %s записан в %s: %d узлов, %d объектов БД, %d строк',
                   'package %s written to %s: %d nodes, %d DB objects, %d rows'),
    'm_root_missing': ('nodul %s nu există în sursă', 'узла %s нет в источнике', 'node %s does not exist in the source'),
    'm_already': ('actualizarea %s este deja aplicată (versiunea %s)', 'обновление %s уже применено (версия %s)',
                  'update %s is already applied (version %s)'),
    'm_applied': ('actualizarea %s aplicată: versiunea %s', 'обновление %s применено: версия %s', 'update %s applied: version %s'),
    'm_rolled': ('actualizarea %s anulată: versiunea %s', 'обновление %s откачено: версия %s', 'update %s rolled back: version %s'),
    'm_not_applied': ('actualizarea %s nu este aplicată', 'обновление %s не применено', 'update %s is not applied'),
    'm_sha': ('suma de control a pachetului nu corespunde: %s', 'контрольная сумма пакета не совпадает: %s',
              'package checksum mismatch: %s'),
    'm_git': ('git: %s', 'git: %s', 'git: %s'),
    'm_git_none': ('ținta nu are depozit git în profil', 'у приёмника нет репозитория git в профиле',
                   'the target has no git repository in its profile'),
    'm_invalid': ('obiecte invalide după aplicare: %s', 'невалидные объекты после применения: %s', 'invalid objects after apply: %s'),
    'm_kept_rows': ('rânduri noi rămase (regula: nu se șterge): %s', 'оставлены новые строки (правило: ничего не удалять): %s',
                    'new rows kept (rule: nothing is deleted): %s'),
    'm_kept_obj': ('obiecte DB noi rămase (nu se șterg): %s', 'оставлены новые объекты БД (не удаляются): %s',
                   'new DB objects kept (not deleted): %s'),
    'm_need_conn': ('conectați întâi sursa și ținta', 'сначала подключите источник и приёмник', 'connect the source and the target first'),
    'm_pick': ('alegeți un rând', 'выберите строку', 'select a row'),
    'q_apply': ('Aplic actualizarea %s în %s?', 'Применить обновление %s в %s?', 'Apply update %s to %s?'),
    'q_rollback': ('Anulez actualizarea %s în %s?', 'Откатить обновление %s в %s?', 'Roll back update %s in %s?'),
    'm_done': ('Gata', 'Готово', 'Done'),
    'm_err': ('Eroare: %s', 'Ошибка: %s', 'Error: %s'),
    'm_busy': ('o operație încă rulează', 'операция ещё выполняется', 'an operation is still running'),
    'm_scan': ('noutăți în sursă după %s: %d noduri', 'нового в источнике после %s: %d узлов', 'new in the source after %s: %d nodes'),
    'm_report': ('registrul scris în %s', 'реестр записан в %s', 'registry written to %s'),
    # planul
    'p_head': ('Planul pachetului %s pentru %s', 'План пакета %s для %s', 'Plan of package %s for %s'),
    'p_cfg_new': ('configurație: nod nou «%s» (%d noduri) sub «%s»', 'конфигурация: новый узел «%s» (%d узлов) под «%s»',
                  'configuration: new node «%s» (%d nodes) under «%s»'),
    'p_cfg_repl': ('configurație: înlocuiește «%s» (vechiul se dezactivează), %d noduri',
                   'конфигурация: заменяет «%s» (старый отключается), %d узлов',
                   'configuration: replaces «%s» (the old one is deactivated), %d nodes'),
    'p_cfg_coll': ('configurație: «%s» există deja în țintă — se adaugă cu sufix', 'конфигурация: «%s» уже есть в приёмнике — добавится с суффиксом',
                   'configuration: «%s» already exists in the target — added with a suffix'),
    'p_ddl': ('obiect DB %s %s: %s', 'объект БД %s %s: %s', 'DB object %s %s: %s'),
    'p_new': ('nou', 'новый', 'new'),
    'p_same': ('identic, se sare', 'совпадает, пропуск', 'identical, skipped'),
    'p_diff': ('diferă, se înlocuiește (copie de rezervă)', 'отличается, заменяется (резервная копия)', 'differs, replaced (backup kept)'),
    'p_keep': ('există, se păstrează', 'есть, сохраняется', 'exists, kept'),
    'p_rows': ('date %s: %d noi, %d modificate, %d identice', 'данные %s: %d новых, %d изменённых, %d совпадают',
               'data %s: %d new, %d changed, %d identical'),
    'p_sql': ('script %s', 'скрипт %s', 'script %s'),
    'p_refs': ('obiecte DB pomenite care lipsesc în țintă: %s', 'упомянутые объекты БД, которых нет в приёмнике: %s',
               'referenced DB objects missing in the target: %s'),
    'p_applied': ('starea în registru: %s', 'состояние в реестре: %s', 'registry status: %s'),
}
