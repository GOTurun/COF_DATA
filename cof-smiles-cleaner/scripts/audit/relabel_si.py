#!/usr/bin/env python3
"""Take the SI label away from the files that wear the article's name.

Section I of naming_regression.py found 94 DOIs whose `__main` file is not the
article: it opens with "SUPPORTING INFORMATION", or its 6-grams sit >=0.90
inside the same DOI's `__SI` cache, or both. The naming scheme exists to make
that visible; leaving it visible-but-unfixed would make the label a warning
nobody acts on, so this script finishes the job:

    1. --plan          read-only. Re-derives the conflicts from the corpus (not
                       from the frozen report, so a cache extracted after the
                       report is included), decides a canonical `__SI[-n]` name
                       for every mislabelled file, and checks where each affected
                       DB row's quote actually lives. Writes
                       `数据文件/_relabel_si_plan_<date>.json`.
    2. --apply-rename  os.replace() every file in the plan, guarded by
                       cofnames.assert_canonical(), and writes a dated manifest.
                       `--undo --manifest <that file>` puts them back.
    3. --apply-db      timestamped backup of the database, then relabel the rows
                       the plan verified quote-for-quote (fill-only otherwise) and
                       record `paper_evidence.text_file`, the cache the quote is
                       in under its new name.

Nothing here decides whether a quote is *good evidence*: it only moves a label
from body to SI where the document itself proves it is the SI. A row whose quote
cannot be found in one file or is found in a file that stays `__main` is left
alone and reported.

The part number is chosen by content, not by the next free slot: a mislabelled
PDF that is byte-identical to an existing `__SI-3.pdf` becomes `__SI-3.pdf`,
because two names for one document is exactly the mess this scheme removed. Only
a genuinely different supporting document gets a new part.
"""
import argparse
import collections
import datetime
import json
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))
import cofnames as C  # noqa: E402
import textindex as T  # noqa: E402
import normalize_names as N  # noqa: E402
from apply_body_audit import squash  # noqa: E402
from audit_body_candidates import clean  # noqa: E402

DB = os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')
DATA = os.path.join(ROOT, '数据文件')
TODAY = datetime.date.today().strftime('%Y%m%d')
PLAN_PATH = os.path.join(DATA, f'_relabel_si_plan_{TODAY}.json')
CONTAIN_CUT = 0.90      # a __main cache this close to the __SI cache is that SI
PDF_HEAD_CUT = 0.60     # same measure for a PDF's first pages against the SI text
# The same spelling section I learned on 2026-10-28: a text dump can put the page
# marker in front of the banner ("S1 Supporting Information for ..."), and the
# anchored rule above then reads it as an article. It is only trusted together
# with SI-only cross-references, because a page-marked banner on its own is the
# weakest of the three criteria this tool uses.
PAGED_HEADER_RE = re.compile(
    r'^\s*(?:[0-9]+|[SP]?[0-9]{1,3}\s*[.)]?)?\s*(SUPPORTING|SUPPLEMENTARY)\s+INFORMATION',
    re.I)
SI_REF_RE = re.compile(r'\b(?:Figure|Table|Scheme|Chart|Equation|Section)\s+S\d', re.I)
SI_REF_MIN = 5           # corroborating "Figure S1" style references for a paged banner


def rel(fp):
    return os.path.relpath(fp, ROOT).replace(os.sep, '/')


def docs_of(stem):
    """Every file textindex holds for one DOI -> [(kind, path, parsed), ...]"""
    out = []
    for kind in (C.MAIN, C.SI):
        for _r, _p, fp in T.entries(stem, kind):
            out.append((kind, fp, C.parse_name(os.path.basename(fp))))
    return out


def si_doc_parts(files):
    """SI part numbers carried by the supporting-information *documents*."""
    return {int(p['part'] or 1) for _k, _fp, p in files
            if p['kind'] == C.SI and p['ext'] in ('.pdf', '.docx', '.doc', '.zip')}


def si_parts(files, ext):
    """Existing SI part numbers for one extension (bare name == part 1)."""
    parts = set()
    for kind, fp, p in files:
        if kind == C.SI and p['ext'] == ext:
            parts.add(int(p['part'] or 1))
    return parts


HEADS = {}


def head_text(pdf, pages=4):
    """A PDF's opening pages, read once per file."""
    key = os.path.normcase(pdf)
    if key not in HEADS:
        try:
            import pymupdf
            d = pymupdf.open(pdf)
            HEADS[key] = ''.join(d[i].get_text()
                                 for i in range(min(pages, d.page_count)))
            d.close()
        except Exception:
            HEADS[key] = ''
    return HEADS[key]


SH, HEADSH = {}, {}


def shingles(path):
    key = os.path.normcase(path)
    if key not in SH:
        try:
            SH[key] = C._shingles(C._read(path), 6)
        except Exception:
            SH[key] = set()
    return SH[key]


def head_shingles(pdf):
    key = os.path.normcase(pdf)
    if key not in HEADSH:
        HEADSH[key] = C._shingles(head_text(pdf), 6)
    return HEADSH[key]


def contain_in(a, b):
    """How much of a's text sits inside b."""
    sa, sb = shingles(a), shingles(b)
    return len(sa & sb) / len(sa) if sa else 0.0


def head_in(pdf, cache):
    """How much of this PDF's opening pages sits inside a text cache."""
    sa, sb = head_shingles(pdf), shingles(cache)
    return len(sa & sb) / len(sa) if sa else 0.0


def article_pools(mains, flagged, si_pdf):
    """The copies that still look like the article, and so can veto a verdict.

    The veto is not decoration: `10.1039/c9nr08007d` has the SI's opening
    experimental section *inside the article body* (0.74 of the SI's first four
    pages are found in the article dump), so a one-sided "is this text in the
    SI" test would have relabelled the article. It loses to the article's own
    0.81, and the article is what the PDF's first page says it is.
    """
    art_pdf, art_txt = [], []
    for fp, p in mains:
        if fp in flagged:
            continue
        if p['ext'] == '.pdf':
            if N.header_kind(fp) == C.SI:
                continue
            if any(C.same_bytes(fp, s) for s in si_pdf):
                continue
            art_pdf.append(fp)
        elif p['ext'] == '.txt':
            # the banner test is normalize_names', not a copy of it: it knows
            # both spellings ("Supporting Information" and Science's
            # "Supporting Online Material for <title>"), and a second copy of
            # the rule is how the two drift apart
            if N.header_kind(fp) != C.SI:
                paged, refs = paged_si(fp)
                if paged and refs >= SI_REF_MIN:
                    continue      # page-marked, corroborated banner: not article material
                art_txt.append(fp)
    return art_pdf, art_txt


def paged_si(path):
    """(header, si_references) for a text cache whose banner may be page-marked."""
    try:
        text = open(path, encoding='utf-8', errors='ignore').read()
    except OSError:
        return False, 0
    return bool(PAGED_HEADER_RE.match(text[:160])), len(SI_REF_RE.findall(text))


def evidence(path, ext, si_txt, si_pdf, art_pdf, art_txt):
    """Why this `__main` file is the supporting information."""
    why = []
    if ext == '.txt':
        try:
            head = open(path, encoding='utf-8', errors='ignore').read(120)
        except OSError:
            return why
        if N.header_kind(path) == C.SI:
            why.append('opens with a "SUPPORTING/SUPPLEMENTARY INFORMATION" or a '
                       'Science "Supporting Online Material for" banner')
        else:
            paged, refs = paged_si(path)
            if paged and refs >= SI_REF_MIN:
                why.append(f'opens with a page-marked "S1 Supporting Information" '
                           f'banner and carries {refs} Figure S / Table S style '
                           f'references')
            elif paged:
                why.append(f'BLOCKED: page-marked SI banner but only {refs} SI '
                           f'references (< {SI_REF_MIN})')
        best, best_ov = '', 0.0
        for s in si_txt:
            if os.path.normcase(s) == os.path.normcase(path):
                continue
            ov = contain_in(path, s)
            if ov > best_ov:
                best, best_ov = s, ov
        if best_ov >= CONTAIN_CUT:
            why.append(f'{best_ov:.2f} of its 6-grams are inside '
                       f'{os.path.basename(best)}')
        head_si, src_si = 0.0, ''
        for s in si_pdf:
            ov = head_in(s, path)
            if ov > head_si:
                head_si, src_si = ov, s
        head_art = max([head_in(a, path) for a in art_pdf], default=0.0)
        if head_si >= PDF_HEAD_CUT and head_si > head_art:
            why.append(f'{head_si:.2f} of the first pages of '
                       f'{os.path.basename(src_si)} are in it, where the '
                       f'article copies reach {head_art:.2f}')
        elif head_si >= PDF_HEAD_CUT:
            why.append(f'BLOCKED: {head_si:.2f} inside the SI but '
                       f'{head_art:.2f} inside the article')
    elif ext == '.pdf':
        for s in si_pdf:
            if os.path.normcase(s) == os.path.normcase(path):
                continue
            if C.same_bytes(path, s):
                why.append(f'byte-identical to {os.path.basename(s)}')
                break
        else:
            if N.header_kind(path) == C.SI:
                why.append('its first page opens with "SUPPORTING/SUPPLEMENTARY '
                           'INFORMATION"')
            ov_si = max([head_in(path, s) for s in si_txt], default=0.0)
            ov_art = max([head_in(path, s) for s in art_txt], default=0.0)
            if ov_si >= PDF_HEAD_CUT and ov_si > ov_art:
                why.append(f'its first pages are {ov_si:.2f} inside this DOI\'s '
                           f'__SI text, where the article text reaches '
                           f'{ov_art:.2f}')
    return why


def plan_part(existing_parts, match_part):
    """The part this document should carry."""
    if match_part is not None:
        return match_part
    n = 1
    while n in existing_parts:
        n += 1
    return n


def build_plan():
    T.build(force=True)
    data = json.load(open(DB, encoding='utf-8'))
    rows = data['data'] if isinstance(data, dict) and 'data' in data else data
    stems = sorted({s for (s, _k) in T.build()})
    renames, conflicts, skipped = [], [], []
    file_ev = {}       # normcase path -> the evidence that it is the SI
    for stem in stems:
        files = docs_of(stem)
        mains = [(k, fp, p) for k, fp, p in files if p['kind'] == C.MAIN]
        sis = [(k, fp, p) for k, fp, p in files if p['kind'] == C.SI]
        if not mains:
            continue
        main_txt = [fp for _k, fp, p in mains if p['ext'] == '.txt']
        si_txt = [fp for _k, fp, p in sis if p['ext'] == '.txt']
        si_pdf = [fp for _k, fp, p in sis if p['ext'] == '.pdf']
        main_pdf = [fp for _k, fp, p in mains if p['ext'] == '.pdf']
        mpairs = [(fp, p) for _k, fp, p in mains]
        flagged, vetoed = {}, {}
        for _round in range(4):
            art_pdf, art_txt = article_pools(mpairs, flagged, si_pdf)
            kn_txt = si_txt + [f for f in flagged if f.lower().endswith('.txt')]
            kn_pdf = si_pdf + [f for f in flagged if f.lower().endswith('.pdf')]
            grew = False
            for fp, p in mpairs:
                if fp in flagged or p['ext'] not in ('.txt', '.pdf'):
                    continue
                why = evidence(fp, p['ext'], kn_txt, kn_pdf, art_pdf, art_txt)
                blocked = [w for w in why if w.startswith('BLOCKED:')]
                why = [w for w in why if not w.startswith('BLOCKED:')]
                if why:
                    flagged[fp] = (p, why)
                    grew = True
                elif blocked:
                    vetoed[fp] = (p, blocked)
            if not grew:
                break
        if not flagged:
            continue
        conflicts.append({'doi': stem,
                          'si_caches_on_disk': len(si_txt),
                          'main_files_flagged': sorted(rel(f) for f in flagged),
                          'main_files_kept': sorted(rel(f) for f in vetoed),
                          'evidence': {rel(f): w for f, (_p, w) in flagged.items()},
                          'kept_because': {rel(f): w for f, (_p, w) in vetoed.items()}})
        for f, (_p, w) in flagged.items():
            file_ev[os.path.normcase(f)] = w
        # parts claimed by the files that stay, by the SI already named, and by
        # the earlier renames of this same DOI (two mislabelled copies of one
        # DOI must not both be told to become `__SI.pdf`)
        claimed = collections.defaultdict(set)
        planned_targets = set()
        pdf_parts = []      # parts just handed to this DOI's renamed documents
        # documents first: a cache takes the part of the document it was made
        # from, so the PDF has to have one before the caches ask
        for fp, (p, why) in sorted(flagged.items(),
                                   key=lambda kv: (kv[1][0]['ext'] != '.pdf',
                                                   kv[0])):
            ext = p['ext']
            tool = p['tool']
            # which SI is this the same document as?
            match_part = None
            if ext == '.txt':
                # which SI document is this a dump of? a layout dump and a
                # PyMuPDF dump of one document never sit at 1.0 against each
                # other (calibrated in normalize_names.py: 0.38-0.97 for the
                # same document, 0.01-0.06 for a different one), so take the
                # closest cache whatever tool made it, and only insist on the
                # exact part when the match is unmistakable
                best, best_ov = None, 0.0
                for s in si_txt:
                    ov = contain_in(fp, s)
                    if ov > best_ov:
                        best, best_ov = s, ov
                if best and best_ov >= (CONTAIN_CUT if C.parse_name(
                        os.path.basename(best))['tool'] == tool else N.MATCH_CUT):
                    match_part = int(C.parse_name(
                        os.path.basename(best))['part'] or 1)
                elif len(si_doc_parts(files)) == 1:
                    match_part = next(iter(si_doc_parts(files)))
                elif len(set(pdf_parts)) == 1:
                    match_part = pdf_parts[0]
            else:
                for s in si_pdf:
                    if C.same_bytes(fp, s):
                        match_part = int(C.parse_name(
                            os.path.basename(s))['part'] or 1)
                        break
            taken = si_parts([(k, fp2, p2) for k, fp2, p2 in files
                              if fp2 not in flagged], ext)
            part = plan_part(taken, match_part)
            target = ''
            for _try in range(8):
                new_name = C.build(stem, C.SI,
                                   part=str(part) if part > 1 else None,
                                   tool=tool, ext=ext.lstrip('.'))
                target = os.path.join(os.path.dirname(fp), new_name)
                key = os.path.normcase(target)
                if key in planned_targets:      # an earlier rename wants it
                    part = plan_part(taken | claimed[ext], part)
                    continue
                break
            try:
                C.assert_canonical(os.path.basename(target))
            except C.BadName as e:
                skipped.append({'file': rel(fp), 'why': str(e)})
                continue
            if os.path.normcase(target) == os.path.normcase(fp):
                skipped.append({'file': rel(fp), 'why': 'already the target name'})
                continue
            planned_targets.add(os.path.normcase(target))
            claimed[ext].add(part)
            if ext == '.pdf':
                pdf_parts.append(part)
            renames.append({'old': rel(fp), 'new': rel(target), 'doi': stem,
                            'ext': ext, 'tool': tool, 'part': part,
                            'same_document_as_existing_si': match_part is not None,
                            'evidence': why})
    # ---- the rows: where does each quote live once the names are honest?
    plan_new = {os.path.normcase(os.path.join(
        ROOT, r['old'].replace('/', os.sep))): r['new'] for r in renames}
    row_ops = []
    conflict_set = {c['doi'] for c in conflicts}
    txt_memo, files_memo = {}, {}
    for i, r in enumerate(rows):
        doi = r.get('paper_doi') or ''
        stem = C.doi_stem(doi)
        src = r.get('paper_source')
        pe = r.get('paper_evidence') if isinstance(r.get('paper_evidence'), dict) else {}
        # the way verify_evidence.py reads it: the quote is squashed, the text
        # is squashed *and* typographically cleaned, so the two meet in the
        # middle the same way the writer left them
        ev = r.get('paper_evidence')
        quote = squash(ev.get('quote') if isinstance(ev, dict) else (ev or ''))
        conflict = stem in conflict_set
        if not conflict:
            continue
        if src != 'pdf-body':
            row_ops.append({'index': i, 'cof_name': r.get('cof_name'), 'doi': doi,
                            'paper_source': src, 'action': 'leave',
                            'why': 'not labelled pdf-body'})
            continue
        if not quote:
            row_ops.append({'index': i, 'cof_name': r.get('cof_name'), 'doi': doi,
                            'paper_source': src, 'action': 'review',
                            'why': 'the row stores no quote to place'})
            continue
        hits = []
        if stem not in files_memo:
            files_memo[stem] = docs_of(stem)
        si_txt = [fp for _k, fp, p in files_memo[stem]
                  if p['kind'] == C.SI and p['ext'] == '.txt']
        for kind, fp, p in files_memo[stem]:
            if not fp.lower().endswith('.txt'):
                continue
            if fp not in txt_memo:
                try:
                    txt_memo[fp] = squash(clean(
                        open(fp, encoding='utf-8', errors='ignore').read()))
                except OSError:
                    txt_memo[fp] = ''
            t = txt_memo[fp]
            if quote in t or quote[:1500] in t:
                planned = plan_new.get(os.path.normcase(fp))
                # the label the file carries once this round is over: the plan's
                # new name, else the name it has, else the folder's default -
                # and a file the plan does not touch but whose own first line is
                # "Supporting Information" is the SI whatever it is called
                if planned:
                    k2, why2 = C.parse_name(os.path.basename(planned))['kind'], 'renamed by this plan'
                elif p['kind'] == C.SI:
                    k2, why2 = C.SI, 'already named __SI'
                elif N.header_kind(fp) == C.SI or any(
                        C.overlap(fp, s) >= CONTAIN_CUT for s in si_txt) or (
                        PAGED_HEADER_RE.match(t[:160])
                        and len(SI_REF_RE.findall(t)) >= SI_REF_MIN):
                    k2, why2 = C.SI, 'its text says SI though nothing renamed it'
                else:
                    k2, why2 = (p['kind'] or kind), 'name untouched'
                hits.append({'file': os.path.basename(fp),
                             'planned_file': os.path.basename(planned) if planned
                             else os.path.basename(fp),
                             'planned_kind': k2, 'why': why2,
                             'file_evidence': file_ev.get(os.path.normcase(fp), [])})
        kinds = {h['planned_kind'] for h in hits}
        if kinds == {C.SI}:
            row_ops.append({'index': i, 'cof_name': r.get('cof_name'), 'doi': doi,
                            'paper_source': src, 'action': 'relabel_pdf_si',
                            'quote_found_in': hits})
        elif C.MAIN in kinds:
            row_ops.append({'index': i, 'cof_name': r.get('cof_name'), 'doi': doi,
                            'paper_source': src, 'action': 'leave',
                            'why': 'the quote is in a file that stays __main',
                            'quote_found_in': hits})
        else:
            row_ops.append({'index': i, 'cof_name': r.get('cof_name'), 'doi': doi,
                            'paper_source': src, 'action': 'review',
                            'why': 'quote not found in any cached text of this DOI',
                            'quote_found_in': hits})
    actions = collections.Counter(o['action'] for o in row_ops)
    return {'at': datetime.datetime.now().isoformat(timespec='seconds'),
            'cuts': {'text_containment': CONTAIN_CUT, 'pdf_head': PDF_HEAD_CUT},
            'summary': {'dois_with_a_conflict': len(conflicts),
                        'files_to_rename': len(renames),
                        'renames_skipped': len(skipped),
                        'distinct_new_parts': len({(r['doi'], r['ext'], r['part'])
                                                   for r in renames}),
                        'rows': dict(actions),
                        'by_ext': dict(collections.Counter(r['ext'] for r in renames))},
            'conflicts': conflicts, 'renames': renames, 'skipped': skipped,
            'rows': row_ops}


def apply_renames(plan, manifest_path, undo=False):
    moves = plan.get('renames') or plan.get('moves') or []
    ops = [{'old': r['new'], 'new': r['old']} for r in moves] if undo else moves
    done, failed = [], []
    for r in ops:
        old = os.path.join(ROOT, r['old'].replace('/', os.sep))
        new = os.path.join(ROOT, r['new'].replace('/', os.sep))
        if undo:
            # every file of one rename may exist on both sides; keep it simple
            if not os.path.exists(old):
                failed.append({'file': r['old'], 'why': 'missing now'})
                continue
            if os.path.exists(new):
                failed.append({'file': r['old'], 'why': 'target already exists'})
                continue
        else:
            if not os.path.exists(old):
                failed.append({'file': r['old'], 'why': 'missing now'})
                continue
            if os.path.exists(new):
                failed.append({'file': r['old'], 'why': f'{r["new"]} already on disk'})
                continue
            C.assert_canonical(os.path.basename(new))
        try:
            os.replace(old, new)
            done.append(r)
        except OSError as e:
            failed.append({'file': r['old'], 'why': str(e)})
    json.dump({'at': datetime.datetime.now().isoformat(timespec='seconds'),
               'direction': 'undo' if undo else 'relabel',
               'manifest_of': manifest_path,
               'renamed': len(done), 'failed': failed,
               'moves': done},
              open(manifest_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return len(done), failed


def apply_db(plan):
    """Relabel the verified rows, fill-only, behind a timestamped backup.

    The plan names rows by index, and an index is only trustworthy while the
    file behind it is the one the plan was read from, so every row is re-checked
    by (cof_name, paper_doi, paper_source) before it is touched and anything
    that no longer matches is skipped and reported.
    """
    ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    bak = os.path.join(ROOT, '临时与备份', f'cof_data_smiles_dois.bak_{ts}.json')
    if os.path.isdir(os.path.dirname(bak)):
        shutil.copy2(DB, bak)
    else:
        bak = DB + f'.bak_{ts}'
        shutil.copy2(DB, bak)
    data = json.load(open(DB, encoding='utf-8'))
    rows = data['data'] if isinstance(data, dict) and 'data' in data else data
    n, skipped = 0, []
    for op in plan['rows']:
        if op['action'] != 'relabel_pdf_si':
            continue
        r = rows[op['index']]
        if (r.get('cof_name') != op['cof_name'] or r.get('paper_doi') != op['doi']
                or r.get('paper_source') != 'pdf-body'):
            skipped.append({'index': op['index'], 'now': [r.get('cof_name'),
                                                          r.get('paper_doi'),
                                                          r.get('paper_source')]})
            continue
        pe = r.get('paper_evidence') if isinstance(r.get('paper_evidence'), dict) else {}
        old_src = r.get('paper_source')
        r['paper_source'] = 'pdf-si'
        if pe.get('source'):
            pe['source'] = 'SI'
        if pe.get('section'):
            pe['section'] = re.sub(r'\bbody\b', 'SI', pe['section'])
        named = next((h for h in op['quote_found_in']
                      if h['planned_kind'] == C.SI), {})
        proof = ' / '.join(named.get('file_evidence') or
                           [named.get('why', 'the SI carries this name')])
        pe['text_file'] = named.get('planned_file', '')
        pe['relabel'] = {'from': old_src, 'to': 'pdf-si', 'at': TODAY,
                         'reason': ('the cached text holding this quote is the '
                                    'supporting information, not the article'),
                         'evidence': proof,
                         'quote_found_in': [h['planned_file']
                                            for h in op['quote_found_in']]}
        r['paper_evidence'] = pe
        note = (f'{TODAY} relabel: paper_source pdf-body -> pdf-si because the '
                f'cache this quote was cut from ({pe["text_file"]}) is the SI: '
                f'{proof}. Quote unchanged and re-found verbatim in it.')
        prev = r.get('audit_notes')
        if isinstance(prev, str) and prev.strip():
            if note not in prev:
                r['audit_notes'] = prev.rstrip() + ' | ' + note
        else:
            r['audit_notes'] = note
        n += 1
    tmp = DB + '.tmp'
    json.dump(data, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    os.replace(tmp, DB)
    return n, bak, skipped


ALLOWED_FIELDS = {'paper_source', 'paper_evidence', 'audit_notes'}


def diff_vs_backup(bak):
    """The index-aligned check the write discipline asks for: what moved, and
    only where it was allowed to.

    Compared row by row at the same index, never by (cof_name, paper_doi) - a
    thousand empty DOIs collide on a business key and invent changes.
    """
    def load(p):
        d = json.load(open(p, encoding='utf-8'))
        return d['data'] if isinstance(d, dict) and 'data' in d else d
    a, b = load(bak), load(DB)
    out = {'rows_backup': len(a), 'rows_now': len(b), 'rows_changed': 0,
           'fields': collections.Counter(), 'unexpected': []}
    for x, y in zip(a, b):
        if x == y:
            continue
        out['rows_changed'] += 1
        for k in set(x) | set(y):
            if x.get(k) != y.get(k):
                out['fields'][k] += 1
                if k not in ALLOWED_FIELDS:
                    out['unexpected'].append([x.get('cof_name'), k])
    out['fields'] = dict(out['fields'])
    return out


def report(plan):
    s = plan['summary']
    print(f"conflict DOIs {s['dois_with_a_conflict']}   files to rename "
          f"{s['files_to_rename']}   skipped {s['renames_skipped']}   "
          f"new SI parts minted {s['distinct_new_parts']}")
    print('by extension:', s['by_ext'])
    print('rows:', s['rows'])
    for r in plan['renames'][:6]:
        print('   ', r['old'], '->', os.path.basename(r['new']),
              '| same doc as existing SI' if r['same_document_as_existing_si']
              else '| new part', '|', r['evidence'][0][:70])
    for op in [o for o in plan['rows'] if o['action'] != 'relabel_pdf_si'][:8]:
        print('    row', op['index'], op['doi'], op['action'], op.get('why', ''))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--plan', action='store_true')
    ap.add_argument('--apply-rename', action='store_true')
    ap.add_argument('--undo', action='store_true')
    ap.add_argument('--manifest', default='')
    ap.add_argument('--apply-db', action='store_true')
    ap.add_argument('--limit', type=int, default=0, help='rename only the first N (smoke test)')
    a = ap.parse_args()
    if a.undo:
        if not a.manifest:
            sys.exit('--undo needs --manifest')
        plan = json.load(open(a.manifest, encoding='utf-8'))
        n, failed = apply_renames(plan, a.manifest + '.undone.json', undo=True)
        print(f'undone {n} renames, {len(failed)} failed')
        return
    if a.plan or not (a.apply_rename or a.apply_db):
        plan = build_plan()
        json.dump(plan, open(PLAN_PATH, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        print('plan ->', rel(PLAN_PATH))
        report(plan)
    else:
        # apply exactly the plan that was reviewed: rebuilding here would find
        # no conflict left once the renames have landed, and would quietly write
        # nothing to the database
        plan = json.load(open(PLAN_PATH, encoding='utf-8'))
        print(f'plan <- {rel(PLAN_PATH)} ({plan["summary"]["files_to_rename"]} '
              f'renames, {plan["summary"]["rows"].get("relabel_pdf_si", 0)} rows)')
    if a.apply_rename:
        mpath = a.manifest or os.path.join(DATA, f'_relabels_{TODAY}.json')
        if a.limit:
            plan['renames'] = plan['renames'][:a.limit]
        n, failed = apply_renames(plan, mpath)
        print(f'renamed {n}  failed {len(failed)}  manifest {rel(mpath)}')
        for f in failed[:10]:
            print('   FAIL', f)
    if a.apply_db:
        n, bak, skipped = apply_db(plan)
        print(f'relabelled {n} rows; backup {rel(bak)}; '
              f'{len(skipped)} rows skipped (no longer match the plan)')
        for s in skipped[:5]:
            print('   SKIP', s)
        d = diff_vs_backup(bak)
        print('index-aligned diff vs backup:', json.dumps(d, ensure_ascii=False))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
