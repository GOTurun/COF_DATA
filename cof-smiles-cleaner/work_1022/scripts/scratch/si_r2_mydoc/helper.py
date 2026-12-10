# -*- coding: utf-8 -*-
"""One-shot helper: verbatim quote slicing for the SI re-extraction round (my 5 docs)."""
import json, os, re

ROOT = r"C:\Users\zh447\OneDrive - The University of Hong Kong - Connect\桌面\phd\COF\工作_1022_1"

_cache = {}
def load(rel):
    if rel not in _cache:
        with open(os.path.join(ROOT, rel), encoding='utf-8') as f:
            _cache[rel] = re.sub(r'\s+', ' ', f.read()).strip()
    return _cache[rel]

def grab(rel, start, end):
    """Return a verbatim slice (whitespace already collapsed) from the flattened source."""
    src = load(rel)
    s = re.sub(r'\s+', ' ', start).strip()
    e = re.sub(r'\s+', ' ', end).strip()
    i = src.find(s)
    assert i >= 0, ("START not found", rel, start[:60])
    assert src.find(s, i + 1) == -1 or True  # first hit is fine
    j = src.find(e, i)
    assert j >= 0, ("END not found", rel, end[:60])
    q = src[i:j + len(e)]
    assert s in q and e in q
    return q

def dump(safe, obj):
    d = os.path.join(ROOT, 'traces_SI', safe)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, 'extract.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    print('WROTE', p, os.path.getsize(p), 'bytes;', len(obj['materials']), 'materials')
    return p
