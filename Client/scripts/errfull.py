"""Erorile clientului UNA v6 care conțin un text, întregi (pe rânduri).  python errfull.py <text> [câte, de la sfârșit]"""
import sys

import doc_try

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
hit = [x for x in doc_try.errlog() if sys.argv[1] in x]
for l in hit[-(int(sys.argv[2]) if len(sys.argv) > 2 else 1):]:
    print(l.replace(' | ', '\n'))
    print('=' * 40)
