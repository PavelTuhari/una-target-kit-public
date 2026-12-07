"""Ultimele N erori din jurnalul clientului UNA v6 (work\\una6_log\\*.errors.log).  python errtail.py [N]"""
import sys

import doc_try

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
for l in [x for x in doc_try.errlog() if 'ClientArchive' not in x][-n:]:
    print(l[:1800])
    print('---')
