# -*- coding: utf-8 -*-
"""Configurația locală a complectului una_kit: căile și numele conexiunilor, în afara codului.

Fișierul se caută așa: variabila de mediu UNA_KIT_CONFIG, apoi kit_config.json în directorul scriptului și în
directoarele de deasupra lui. Modelul: kit_config.example.json (fără parole; parolele stau numai în fișierul
proprietarului, numit de cheia «pwfile», și se citesc în momentul conectării).

    kitcfg.get('oracle_home')                 # valoarea cheii
    kitcfg.P('project_root', r'Client\\work')    # calea: valoarea cheii + restul
"""
import json
import os

_CFG = None


def _find():
    p = os.environ.get('UNA_KIT_CONFIG')
    if p:
        return p
    d = os.path.dirname(os.path.abspath(__file__))
    while True:
        f = os.path.join(d, 'kit_config.json')
        if os.path.exists(f):
            return f
        up = os.path.dirname(d)
        if up == d:
            raise SystemExit('kit_config.json lipsește: copiați kit_config.example.json în kit_config.json și completați-l')
        d = up


def load():
    global _CFG
    if _CFG is None:
        path = _find()
        with open(path, encoding='utf-8-sig') as fh:
            _CFG = json.load(fh)
        root = os.path.dirname(os.path.abspath(path))
        if not _CFG.get('project_root') or _CFG['project_root'].startswith('<'):
            _CFG['project_root'] = root                     # implicit: rădăcina complectului
    return _CFG


def get(key, default=None):
    v = load().get(key, default)
    if v is None:
        raise SystemExit('kit_config.json: lipsește cheia «%s»' % key)
    return v


def P(key, rest=''):
    base = get(key)
    return os.path.join(base, rest) if rest else base
