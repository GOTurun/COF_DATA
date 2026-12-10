# -*- coding: utf-8 -*-
"""
add_smiles.py - COF database cleaning: attach SMILES to every named entity.

Pipeline (run stages separately, results cached to disk):
    python add_smiles.py extract   -> unique_names.json  (all distinct names, by role)
    python add_smiles.py lookup    -> smiles_map.json    (name -> smiles, via dict + PubChem)
    python add_smiles.py apply     -> cof_data_smiles.json (smiles field added back)

Roles: ligand / solvent / catalyst / other (any other dict carrying a 'name').
"""
import json
import os
import re
import sys
import time
import unicodedata

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, 'cof_data.json')
UNIQUE_F = os.path.join(BASE, 'unique_names.json')
MAP_F = os.path.join(BASE, 'smiles_map.json')
CACHE_F = os.path.join(BASE, 'pubchem_cache.json')
OPSIN_CACHE_F = os.path.join(BASE, 'opsin_cache.json')
OUT_F = os.path.join(BASE, 'cof_data_smiles.json')


# ---------------------------------------------------------------- utilities
def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def dump(obj, path, indent=2):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=indent)


def find_named(obj, role=None, out=None):
    """Recursively collect (role, name) for every dict that has a 'name' key.

    role is inferred from the JSON path to help prioritise lookups.
    """
    if out is None:
        out = []
    if isinstance(obj, dict):
        if 'name' in obj and obj['name'] is not None and isinstance(obj['name'], str):
            out.append((role or 'other', obj['name'].strip()))
        for k, v in obj.items():
            r = role
            if role is None:
                if k == 'ligands':
                    r = 'ligand'
                elif k == 'solvents':
                    r = 'solvent'
                elif k == 'catalyst':
                    r = 'catalyst'
            find_named(v, r, out)
    elif isinstance(obj, list):
        for v in obj:
            find_named(v, role, out)
    return out


# ---------------------------------------------------------------- stage 1
def stage_extract():
    data = load(SRC)
    names = {'ligand': {}, 'solvent': {}, 'catalyst': {}, 'other': {}}
    counts = {'ligand': 0, 'solvent': 0, 'catalyst': 0, 'other': 0}
    total = 0
    for entry in data:
        for role, name in find_named(entry):
            total += 1
            counts[role] = counts.get(role, 0) + 1
            names[role].setdefault(name, 0)
            names[role][name] += 1
    dump({'_counts': {'total_name_fields': total, 'by_role': counts},
          'names': names}, UNIQUE_F)
    print('total name fields:', total, '| by role:', counts)
    for role in names:
        print('%-8s unique: %d' % (role, len(names[role])))
    print('wrote', UNIQUE_F)


# ---------------------------------------------------------------- stage 2 helpers
def norm(s):
    """Aggressive normalisation used for dictionary matching only."""
    t = s.lower().strip()
    t = unicodedata.normalize('NFKD', t)
    t = t.replace('−', '-').replace('–', '-').replace('’', "'")
    t = re.sub(r'\s+', ' ', t)
    return t


def opsin_query(name, ocache, opener, retries=1):
    """Resolve an IUPAC systematic name via OPSIN (Cambridge). Cached.

    Only definitive answers are cached; transient errors are not.
    """
    if name in ocache:
        return ocache[name]
    import urllib.parse
    url = ('https://opsin.ch.cam.ac.uk/opsin/%s.json'
           % urllib.parse.quote(name))
    for attempt in range(retries + 1):
        try:
            with opener.open(url, timeout=20) as r:
                js = json.loads(r.read().decode('utf-8'))
                if js.get('status') == 'SUCCESS':
                    smi = js.get('smiles')
                    ocache[name] = smi if smi else None
                    return smi
                ocache[name] = None
                return None
        except Exception:
            time.sleep(1.0 * (attempt + 1))
    ocache[name] = None
    return None


# ---------------------------------------------------------------- stage 2
def pubchem_query(name, cache, opener, retries=2):
    """Query PubChem for one name (with local cache). Returns SMILES or None.

    Transient errors (HTTP 503 rate limit, timeouts) are retried with
    backoff and are NOT cached as 'not found' -- only definitive
    'no such compound' responses write None to the cache.
    """
    if name in cache:
        return cache[name]
    import urllib.error
    import urllib.parse
    q = urllib.parse.quote(name)
    url = ('https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/'
           '%s/property/CanonicalSMILES,ConnectivitySMILES/JSON' % q)
    smi = None
    for attempt in range(retries + 1):
        try:
            with opener.open(url, timeout=20) as r:
                js = json.loads(r.read().decode('utf-8'))
                props = js.get('PropertyTable', {}).get('Properties', [])
                if props:
                    smi = (props[0].get('CanonicalSMILES')
                           or props[0].get('ConnectivitySMILES'))
                cache[name] = smi  # definitive answer (may be None)
                return smi
        except urllib.error.HTTPError as e:
            if e.code in (503, 502, 500, 408):  # transient
                time.sleep(1.0 * (attempt + 1))
                continue
            # 404 etc: definitively not found
            cache[name] = None
            return None
        except Exception:
            # network glitch: retry, don't cache
            time.sleep(1.0 * (attempt + 1))
    cache[name] = None  # give up after retries
    return None


def stage_lookup():
    uniq = load(UNIQUE_F)['names']
    cache = load(CACHE_F) if os.path.exists(CACHE_F) else {}

    from smiles_dict import (SMILES_DICT, ALIAS_DICT, clean_query,
                             dict_keys, is_valid_complete_smiles)  # curated
    import urllib.request

    all_names = set()
    for role in uniq.values():
        all_names.update(role.keys())

    result = {}
    todo = []
    for name in sorted(all_names):
        # trusted-dictionary pass: every normalised variant of the name
        hit = None
        for k in dict_keys(name):
            if k in SMILES_DICT:
                hit = SMILES_DICT[k]
                break
            if k in ALIAS_DICT:
                hit = ALIAS_DICT[k]
                break
        if hit is not None:
            result[name] = hit  # curated: trusted, no gate needed
        elif name in cache and cache[name] is not None:
            smi = cache[name]
            if is_valid_complete_smiles(smi)[0]:
                result[name] = smi
            else:
                # poisoned cache entry (substituent fragment) -> re-query
                todo.append(name)
        else:
            todo.append(name)

    print('resolved from curated dict/cache: %d | to query: %d'
          % (len(result), len(todo)))

    # PubChem online lookup for the remainder
    opener = urllib.request.build_opener()
    ok = fail = 0
    for i, name in enumerate(todo):
        smi = None
        if '/' in name or '+' in name.split('(')[0]:
            # mixture: query each component, join with '.'
            parts_smi = []
            all_ok = True
            for p in re.split(r'\s*/\s*|\s*\+\s*', name):
                p = p.strip()
                if not p:
                    continue
                cands, _ = clean_query(p)
                ps = None
                for c in cands:
                    ps = pubchem_query(c, cache, opener)
                    if ps and is_valid_complete_smiles(ps)[0]:
                        break
                    ps = None  # fragment/invalid: keep trying next candidate
                    time.sleep(0.2)
                if ps:
                    parts_smi.append(ps)
                else:
                    all_ok = False
            smi = '.'.join(parts_smi) if all_ok and parts_smi else None
        else:
            cands, _ = clean_query(name)
            for c in cands:
                smi = pubchem_query(c, cache, opener)
                if smi and is_valid_complete_smiles(smi)[0]:
                    break
                smi = None
                time.sleep(0.2)
        result[name] = smi
        if smi:
            ok += 1
        else:
            fail += 1
        if (i + 1) % 25 == 0:
            print('  queried %d/%d (ok=%d fail=%d)' % (i + 1, len(todo), ok, fail))
            dump(cache, CACHE_F)
        time.sleep(0.35)  # stay under PubChem's 5 req/s limit
    dump(cache, CACHE_F)
    print('PubChem: ok=%d fail=%d' % (ok, fail))

    # --- OPSIN fallback for names PubChem missed (systematic IUPAC names) ---
    ocache = load(OPSIN_CACHE_F) if os.path.exists(OPSIN_CACHE_F) else {}
    unresolved = [n for n, v in result.items() if not v]
    o_ok = 0
    for i, name in enumerate(unresolved):
        smi = None
        cands, _ = clean_query(name)
        for c in cands:
            smi = opsin_query(c, ocache, opener)
            if smi and is_valid_complete_smiles(smi)[0]:
                break
            smi = None
            time.sleep(0.3)
        if smi:
            result[name] = smi
            o_ok += 1
        if (i + 1) % 25 == 0:
            print('  opsin %d/%d (newly resolved=%d)' % (i + 1, len(unresolved), o_ok))
            dump(ocache, OPSIN_CACHE_F)
        time.sleep(0.3)
    dump(ocache, OPSIN_CACHE_F)
    print('OPSIN fallback: resolved %d of %d' % (o_ok, len(unresolved)))

    dump(result, MAP_F)
    print('wrote', MAP_F, '| total mapped:', len(result))


# ---------------------------------------------------------------- stage 3
def stage_apply():
    data = load(SRC)
    smap = load(MAP_F)
    n_filled = n_null = n_missing = 0

    def walk(obj):
        nonlocal n_filled, n_null, n_missing
        if isinstance(obj, dict):
            if 'name' in obj and isinstance(obj['name'], str):
                key = obj['name'].strip()
                if key in smap and smap[key]:
                    obj['smiles'] = smap[key]
                    n_filled += 1
                elif key in smap:
                    obj['smiles'] = None
                    n_null += 1
                else:
                    obj['smiles'] = None
                    n_missing += 1
            for v in obj.values():
                walk(v)
        elif isinstance(obj, list):
            for v in obj:
                walk(v)

    walk(data)
    dump(data, OUT_F)
    print('fields filled: %d | null (no structure found): %d | missing: %d'
          % (n_filled, n_null, n_missing))
    print('wrote', OUT_F)


if __name__ == '__main__':
    stage = sys.argv[1] if len(sys.argv) > 1 else ''
    if stage == 'extract':
        stage_extract()
    elif stage == 'lookup':
        stage_lookup()
    elif stage == 'apply':
        stage_apply()
    else:
        print(__doc__)
