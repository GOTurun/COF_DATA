"""Locate the verbatim synthesis paragraph for every queued row that already
has a body on disk.

Reads 工作_si_main/text_body/<stem>_mu.txt (falls back to the repo .txt) and
writes 数据文件/_audit_body_candidates.json. No database writes.

A row is `auto` only when one sentence carries the COF name, a synthesis verb
and at least two of the row's own condition values, plus one ligand token.
Everything weaker is `review`; nothing found is `none`.
"""
import glob
import json
import os
import re
import sys

QUEUE = '数据文件/_si_queue_20261027.json'
DB = '数据文件/cof_data_smiles_dois.json'
TEXT = '工作_si_main/text_body'
REPO = '_repo/cof-smiles-cleaner/papers'
OUT = '数据文件/_audit_body_candidates.json'

VERB = re.compile(r'\b(synthesi[sz]ed|synthesi[sz]e|prepared|obtained|carried out|'
                  r'condens|solvothermal|sealed|heated)\b', re.I)
COND = re.compile(r'(°C|℃|\d+\s*(?:mL|ml|mmol|mg|equiv|eq\.?|days?|h\b|hours?|M\b)|'
                  r'acetic acid|dioxane|mesitylene|\bDMF\b|\bDMAc\b|\bo-DCB\b|'
                  r'dichlorobenzene|butanol|ethanol|deionized water)', re.I)
SEC = re.compile(r'(experimental|methods|synthesis of|materials and)', re.I)
BAD = re.compile(r'(soxhlet|degass|evacuat|soaked|immersed|dispersed in|ion.exchange|'
                 r'quaterniz|post.?synthetic|activated at|activation)', re.I)
# Figure/table captions state conditions in passing; they are not synthesis paragraphs.
CAPTION = re.compile(r'(?:Figure|Fig\.|Scheme|Table)\s*S?\d+\s*[.|:]', re.I)
# A COF used as a catalyst is described by the catalytic run's conditions,
# not by its own synthesis recipe.
CATALYSIS = re.compile(r'(isolated by column chromatography|catalyst was recovered|'
                       r'catalytic (run|reaction)|recyclability|after the reaction was cooled|'
                       r'typical procedures? for|under CO2 atmosphere|\(balloon\)|'
                       r'the (amounted )?catalyst were added)', re.I)
DEFER = re.compile(r'(according to (a |the )?previous|according to (the )?(literature|report|method|procedure)|'
                   r'previously (reported|described|synthesi[sz]ed|prepared)|reported (method|procedure|literature)|'
                   r'literature procedure|following the (previous|reported|literature)|'
                   r'referred to the report|as reported (previously|elsewhere)|'
                   r'according to (the )?reference|to the reference \[|'
                   r'(synthesi[sz]ed|prepared) as (previously )?(reported|described))', re.I)
AMOUNT = re.compile(r'\d+(?:\.\d+)?\s*(?:mg|mmol|µL|μL|mL|ml)\b', re.I)
MICRO = re.compile(r'microwave', re.I)


def clean(text):
    for k, v in {'ﬁ': 'fi', 'ﬂ': 'fl', 'ﬀ': 'ff', 'ﬃ': 'ffi', 'ﬄ': 'ffl',
                 '−': '-', '‐': '-', '‑': '-', '–': '-', '—': '-',
                 '˚': '°', 'º': '°', 'ᵒ': '°',
                 '₀': '0', '₁': '1', '₂': '2', '₃': '3', '₄': '4',
                 '₅': '5', '₆': '6', '₇': '7', '₈': '8', '₉': '9',
                 '\u2019': "'", '′': "'"}.items():
        text = text.replace(k, v)
    return text


def flat(text):
    return re.sub(r'\s+', ' ', clean(text))


def load_text(stem):
    p = os.path.join(TEXT, stem + '_mu.txt')
    if os.path.exists(p):
        return open(p, encoding='utf-8', errors='ignore').read()
    hits = glob.glob(os.path.join(REPO, stem + '.txt'))
    if not hits:
        hits = [x for x in glob.glob(os.path.join(REPO, '*.txt'))
                if os.path.basename(x).lower().startswith(stem.lower())]
    return open(hits[0], encoding='utf-8', errors='ignore').read() if hits else ''


def name_patterns(name):
    base = name.split(' (')[0].strip()
    if len(base) < 3:
        return [], ''
    parts = [re.escape(p) for p in re.split(r'[-\s]+', base) if p]
    core = r'[-\s]?'.join(parts)
    # A name must not be matched inside a longer hyphenated name (DPPT-Py-COF
    # is not Py-COF) nor as a prefix of a longer alphabetic token.
    pats = [re.compile(r'(?<![A-Za-z0-9-])' + core + r's?(?![A-Za-z])', re.I)]
    loose = re.sub(r'[-\s]', '', base)
    if len(loose) >= 4:
        pats.append(re.compile(r'(?<![A-Za-z0-9-])' + re.escape(loose) + r's?(?![A-Za-z0-9-])', re.I))
    return pats, core


def ligand_tokens(row):
    toks = []
    for lig in row.get('ligands') or []:
        nm = (lig.get('name') or '').strip()
        m = re.search(r'\(([^)]{2,12})\)', nm)
        if m:
            toks.append(m.group(1))
        else:
            head = nm.split(',')[0].strip()
            if 2 <= len(head) <= 14:
                toks.append(head)
    return [t for t in toks if t]


def cond_probe(row):
    sc = row.get('synthesis_conditions') or {}
    probes = []
    for s in sc.get('solvents') or []:
        if isinstance(s, dict) and s.get('name'):
            probes.append(('solvent', s['name'].split('(')[0].strip()))
    t = sc.get('temperature') or {}
    if isinstance(t, dict) and t.get('value') is not None:
        probes.append(('temperature', str(t['value'])))
    tm = sc.get('time') or {}
    if isinstance(tm, dict) and tm.get('value') is not None:
        probes.append(('time', str(tm['value'])))
    cat = sc.get('catalyst') or {}
    if isinstance(cat, dict) and cat.get('name'):
        probes.append(('catalyst', cat['name'].split('(')[0].strip()))
    return probes


def sentences(text):
    out, start = [], 0
    for m in re.finditer(r'(?<=[.!?])\s+(?=[A-Z0-9(\[])', text):
        out.append((start, m.end()))
        start = m.end()
    out.append((start, len(text)))
    return out


TEMP_RE = re.compile(r'(\d{2,3})\s*(?:°\s*C|℃|degrees?\s*C|\b[uµ]C\b|\bo\s*C\b|\bC\b)')
KELVIN = re.compile(r'(\d{3})\s*K\b')
# "3D"/"2D" must not read as 3 days: a day unit needs a space.
TIME_H = re.compile(r'(?P<n>\d+(?:\.\d+)?)(?:\s*(?P<u>h|hrs?|hours?)\b|'
                    r'\s+(?P<ud>d|days?)\b)', re.I)
# Papers write "heated for three days" as often as "for 3 days".
WORD_NUM = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7,
            'eight': 8, 'nine': 9, 'ten': 10, 'eleven': 11, 'twelve': 12, 'fourteen': 14,
            'sixteen': 16, 'eighteen': 18, 'twenty-four': 24, 'thirty-six': 36,
            'forty-eight': 48, 'seventy-two': 72}
TIME_W = re.compile(r'\b(?P<w>' + '|'.join(sorted(WORD_NUM, key=len, reverse=True))
                    + r')\s+(?P<u2>d|days?|h|hrs?|hours?)\b', re.I)


def time_marks(text):
    """[(offset, hours)] for every numeric or spelled-out duration."""
    out = []
    for m in TIME_H.finditer(text):
        v = float(m.group('n'))
        unit = (m.group('u') or m.group('ud') or '').lower()
        out.append((m.start(), round(v * 24) if unit.startswith('d') else round(v)))
    for m in TIME_W.finditer(text):
        v = WORD_NUM[m.group('w').lower()]
        unit = m.group('u2').lower()
        out.append((m.start(), v * 24 if unit.startswith('d') else v))
    out.sort()
    return out

STOP = {'the', 'a', 'an', 'this', 'these', 'that', 'of', 'and', 'to', 'in', 'for',
        'via', 'by', 'from', 'crystalline', 'resulting', 'final', 'pure', 'pristine',
        'targeted', 'desired', 'obtained', 'prepared', 'synthesized', 'synthesised',
        'dried', 'washed', 'yielding', 'labeled', 'labelled', 'termed', 'denoted',
        'as-synthesized', 'assynthesized', 'is', 'was', 'were', 'another', 'second'}


def binds_ok(window, anchor, base):
    """If another COF name sits between ours and the reaction conditions, the
    conditions belong to that other material and must not be attributed here."""
    rest = window[anchor:]
    starts = [m.start() for rx in (TEMP_RE, KELVIN)
              for m in rx.finditer(rest)]
    starts += [p for p, _ in time_marks(rest)]
    if not starts:
        return True
    pre = window[anchor:anchor + min(starts)]
    hits = [m.start() for m in re.finditer(r'COF', pre)]
    ours = re.sub(r'[^a-z0-9]', '', base.lower())
    for i in reversed(hits):
        parts = pre[max(0, i - 40):i].split()
        word = parts[-1] if parts else ''
        if not word or word.lower() in STOP:
            continue
        found = re.sub(r'[^a-z0-9]', '', (word + 'COF').lower())
        return ours in found or found in ours
    return True


def values_in(sent):
    temps = {int(x) for x in TEMP_RE.findall(sent)}
    kelvins = {int(x) for x in KELVIN.findall(sent)}
    times = {h for _, h in time_marks(sent)}
    return temps, kelvins, times


def row_values(row):
    sc = row.get('synthesis_conditions') or {}
    t = sc.get('temperature') or {}
    tm = sc.get('time') or {}
    tv = t.get('value') if isinstance(t, dict) else None
    mv = tm.get('value') if isinstance(tm, dict) else None
    tu = ((t.get('unit') or '') if isinstance(t, dict) else '') or ''
    tv = int(tv) if isinstance(tv, (int, float)) else None
    if isinstance(mv, (int, float)):
        unit = (tm.get('unit') or 'h').lower()
        mv = round(mv * 24) if unit.startswith('d') else round(mv)
    else:
        mv = None
    return tv, mv, tu


HEAD_BEFORE = re.compile(r'(?:synthesis|preparation|prepared|synthetic procedure|'
                         r'fabrication|experimental section)\b[^.;]{0,60}$', re.I)
HEAD_AFTER = re.compile(r'\b(?:synthesis|preparation|synthetic procedure|fabrication) of\b', re.I)


def header_start(text, pos):
    """Start of a 'Synthesis of <name>' header that ends at `pos`."""
    m = HEAD_BEFORE.search(text[max(0, pos - 90):pos])
    return max(0, pos - 90) + m.start() if m else None


def section_block(text, pos, limit=1800):
    """From a header occurrence to the next synthesis header or `limit` chars."""
    tail = text[pos:pos + limit]
    m = HEAD_AFTER.search(tail[20:])
    return tail[:20 + m.start()] if m else tail


def value_pos(window, row_t, row_h, kelvin_row):
    """Offset of the stored temperature/time inside a window, if present."""
    if row_t:
        for m in (KELVIN if kelvin_row else TEMP_RE).finditer(window):
            if int(m.group(1)) == row_t:
                return m.start()
    if row_h:
        for p, h in time_marks(window):
            if h == row_h:
                return p
    return None


def focused_start(window, floor, pos, pats):
    """Pull the quote back to the sentence that names the COF and carries the
    condition, so PDF page headers do not become the first thing in evidence."""
    if pos is None:
        return floor
    name_pos = None
    for p in pats:
        for mm in p.finditer(window, floor, pos):
            name_pos = mm.start()
    if name_pos is None:
        return floor
    cut = window.rfind('. ', floor, name_pos)
    return cut + 2 if cut >= floor else floor


def pair_windows(text, row_t, row_h, pats, kelvin_row, radius=350):
    """Spans where the row's own temperature AND time occur near the name.
    Anchoring on the values (not the name) finds the recipe even when the name
    is more than three sentences away; the synthesis verb keeps drying steps out."""
    t_rx = KELVIN if kelvin_row else TEMP_RE
    t_pos = [m.start() for m in t_rx.finditer(text)
             if row_t and int(m.group(1)) == row_t]
    h_pos = [p for p, h in time_marks(text) if row_h and h == row_h]
    out, seen = [], set()
    for p in (t_pos + h_pos):
        a, b = max(0, p - radius), min(len(text), p + radius)
        chunk = text[a:b]
        if row_t and not any(int(m.group(1)) == row_t for m in t_rx.finditer(chunk)):
            continue
        if row_h and not any(h == row_h for _, h in time_marks(chunk)):
            continue
        if not any(pt.search(chunk) for pt in pats):
            continue
        if not VERB.search(chunk):
            continue
        cut = text.rfind('. ', a, p)
        start = cut + 2 if cut >= a else a
        nxt = text.find('. ', p)
        end = min(b, nxt + 1) if nxt >= 0 else b
        if (start, end) in seen:
            continue
        seen.add((start, end))
        out.append((start, end))
    return out


def audit_row(row, text):
    base = (row.get('cof_name') or '').split(' (')[0].strip()
    pats, core = name_patterns(row.get('cof_name') or '')
    if not pats:
        return {'status': 'none', 'reason': 'no usable name'}
    ligs, probes = ligand_tokens(row), cond_probe(row)
    row_t, row_h, row_tu = row_values(row)
    kelvin_row = row_tu.strip().upper().startswith('K')
    method = (row.get('synthesis_conditions') or {}).get('method') or ''
    sents = sentences(text)
    starts = [a for a, _ in sents]
    import bisect

    def sent_of(pos):
        i = bisect.bisect_right(starts, pos) - 1
        return max(0, min(i, len(sents) - 1))

    def assess(window, anchor):
        if CAPTION.search(window[:250]) and not HEAD_AFTER.search(window[:120]):
            return None
        if CATALYSIS.search(window):
            return None
        if not VERB.search(window) or not COND.search(window):
            return None
        if BAD.search(window) and not AMOUNT.search(window):
            return None
        has_amount = bool(AMOUNT.search(window))
        if not binds_ok(window, anchor, base):
            return None
        # "synthesized according to previous report" points at another
        # paper's recipe; never verifiable here regardless of amounts.
        defer = bool(DEFER.search(window))
        if defer and not has_amount:
            return None
        hits = [k for k, v in probes
                if k in ('solvent', 'catalyst') and v
                and re.search(re.escape(v), window, re.I)]
        lig_hits = [t for t in ligs if re.search(r'(?<![A-Za-z0-9-])' + re.escape(t) + r'(?![A-Za-z])', window, re.I)]
        temps, kelvins, times = values_in(window)
        same_unit = kelvins if kelvin_row else temps
        other_unit = temps if kelvin_row else kelvins
        # Rows often store "room temperature" as 25 degC; the paper spells it out.
        rt_hit = bool(row_t and 18 <= row_t <= 27
                      and re.search(r'room temperature|\bRT\b|ambient temp', window, re.I))
        t_hit = bool((row_t and row_t in same_unit) or rt_hit)
        t_other = bool(row_t and not t_hit and row_t in other_unit)
        h_hit = bool(row_h and row_h in times)
        if t_hit:
            hits.append('temperature')
        if h_hit:
            hits.append('time')
        # Witnessed but different -> fix. Witnessed only in the other
        # unit (393 K vs stored 393 degC) is a unit error, not a miss.
        t_bad = bool(row_t and not t_hit and (same_unit or t_other))
        h_bad = bool(row_h and times and not h_hit)
        mismatch = t_bad or h_bad or t_other
        # A recipe line states temperature and time together. If the stored
        # time only shows up in a drying / Soxhlet sentence, it is not this
        # reaction's time (e.g. "dried at 120 degC for 12 h" next to "stood
        # for 3 days at room temperature").
        paired = bool(not (row_t and row_h) or any(
            (row_t in (sk if kelvin_row else st)
             or (18 <= row_t <= 27 and re.search(r'room temperature|\bRT\b|ambient temp', seg, re.I)))
            and row_h in sh
            for seg, (st, sk, sh) in ((seg, values_in(seg))
                                      for seg in re.split(r'(?<=[.;])\s+', window))))
        witnessed = bool((not row_t or t_hit) and (not row_h or h_hit) and paired)
        variant = bool(MICRO.search(window)) != bool(MICRO.search(method))
        score = 3 + 2 * len(set(hits)) + len(lig_hits)
        if re.search(r'synthes\w*\s+of\s+' + core, window, re.I):
            score += 2
        if has_amount:
            score += 1
        if mismatch:
            score -= 2
        if variant:
            score -= 2
        if defer:
            score -= 2
        return {'score': score, 'hits': hits, 'lig': lig_hits,
                'mismatch': mismatch, 'variant': variant, 'defer': defer,
                'witnessed': witnessed, 'amount': has_amount,
                'temps': sorted(temps), 'kelvins': sorted(kelvins),
                'times': sorted(times)}

    best = None

    def offer(cand, a, b, section=False):
        nonlocal best
        if cand is None:
            return
        cand.update({'a': a, 'b': b, 'section': section})
        if section:
            cand['score'] += 1
        if best is None or cand['score'] > best['score']:
            best = cand

    seen = set()
    for pat in pats:
        for n, m in enumerate(pat.finditer(text)):
            if n >= 40:
                break
            i = sent_of(m.start())
            a = sents[i][0]
            b = sents[min(i + 3, len(sents) - 1)][1]
            if (a, b) in seen:
                continue
            seen.add((a, b))
            window = text[a:min(b, a + 900)]
            shift = focused_start(window, 0, value_pos(window, row_t, row_h, kelvin_row), pats)
            if re.search(SEC, text[max(0, a - 4000):a]):
                c = assess(window, m.start() - a)
                if c:
                    c['score'] += 1
                offer(c, a + shift, b)
            else:
                offer(assess(window, m.start() - a), a + shift, b)

    # Second pass: if the name sits inside a "Synthesis of X" header, read the
    # whole section instead of three sentences, so "for 5 days" is not cut off.
    for pat in pats:
        for n, m in enumerate(pat.finditer(text)):
            if n >= 25:
                break
            h = header_start(text, m.start())
            if h is None:
                continue
            block = section_block(text, m.start())
            shift = focused_start(block, 0, value_pos(block, row_t, row_h, kelvin_row), pats)
            offer(assess(block, m.start() - h), h + shift, h + len(block), section=True)

    # Third pass: the row's own temperature and time co-occur near the name.
    # This is the strongest evidence short of a per-material recipe section.
    for a, b in pair_windows(text, row_t, row_h, pats, kelvin_row):
        window = text[a:b]
        pos = value_pos(window, row_t, row_h, kelvin_row)
        name_at = None
        if pos is not None:
            for pt in pats:
                for mm in pt.finditer(window, 0, pos):
                    name_at = mm.start()
        if name_at is None:
            continue
        c = assess(window, name_at)
        if c:
            c['score'] += 2
        offer(c, a, b, section=True)

    if not best:
        return {'status': 'none', 'reason': 'name+verb+condition not co-located'}
    quote = text[best['a']:best['b']].strip()[:1200]
    if best['defer']:
        status = 'defer'
    elif not best['hits']:
        status = 'conflict'
    elif best['mismatch'] or best['variant']:
        status = 'fix'
    elif (len(set(best['hits'])) >= 2 and best['witnessed']
          and (best['lig'] or best['amount'])):
        status = 'auto'
    else:
        status = 'review'
    return {'status': status, 'score': best['score'], 'quote': quote,
            'section': best['section'],
            'cond_hits': sorted(set(best['hits'])), 'ligand_hits': best['lig'],
            'row_temp': row_t, 'row_time_h': row_h, 'row_temp_unit': row_tu,
            'quote_temps': best['temps'], 'quote_kelvins': best['kelvins'],
            'quote_times': best['times'],
            'all_conds': sorted({k for k, _ in probes})}


def main():
    skip_verified = '--include-verified' not in sys.argv
    q = json.load(open(QUEUE, encoding='utf-8'))
    db = json.load(open(DB, encoding='utf-8'))
    results = {}
    cache = {}
    for e in q:
        if not e.get('has_body2'):
            continue
        stem = e['doi'].replace('/', '_')
        if stem not in cache:
            cache[stem] = flat(load_text(stem))
        text = cache[stem]
        if not text:
            for i in e['rows']:
                results[str(i)] = {'status': 'none', 'reason': 'no text'}
            continue
        for i in e['rows']:
            if skip_verified and db[i].get('paper_match') == 'synthesis-verified':
                results[str(i)] = {'status': 'skip', 'reason': 'already synthesis-verified'}
                continue
            results[str(i)] = audit_row(db[i], text)
    json.dump(results, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    import collections
    c = collections.Counter(v['status'] for v in results.values())
    print('rows', len(results), dict(c))
    for st in ('auto', 'review', 'fix', 'conflict', 'defer', 'none'):
        sub = [k for k, v in results.items() if v['status'] == st]
        print(f'  {st}: {len(sub)}')


if __name__ == '__main__':
    main()
