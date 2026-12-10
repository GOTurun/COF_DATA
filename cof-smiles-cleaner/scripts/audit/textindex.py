# -*- coding: utf-8 -*-
"""One place that answers: where is this DOI's text, and is it the article or
the SI?

Before 2026-10-28 every script that needed an answer re-implemented it with a
`<stem>_mu.txt` f-string and a private list of folders, which is how an SI
cached as `<doi>_mu.txt` came to be read as the article. The corpus now uses
the names in cofnames.py, so the answer comes from the name:

    10.1039_c3ce41091a__main__mu.txt   -> the article, PyMuPDF dump
    10.1039_c3ce41091a__SI__mu.txt     -> its SI, same tool

Legacy (pre-rename) folders still resolve: a name that carries no kind token
inherits the kind of the folder it sits in, exactly like normalize_names.py
decided it, so a checkout made before the rename behaves the same as one after.
A name that carries no DOI inherits one from its folder when the folder's whole
name is a DOI - the `si/<doi>/<publisher-name>.pdf` shelf layout.

    from textindex import texts, documents
    texts('10.1039/c3ce41091a', 'main')      # best-first paths, article
    texts('10.1039/c3ce41091a', 'SI')        # best-first paths, SI
    cache_file(stem, 'main', name)           # one text by its recorded name
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cofnames as C  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN, SI = C.MAIN, C.SI

# PyMuPDF block order is what the audit matcher was built on, so __mu beats a
# Word dump, which beats a layout dump of the same document.
TOOL_RANK = {'mu': 0, 'docx': 1, 'layout': 2, None: 3}

# (COF-relative folder, kind for names that do not say, is-text-folder)
# local working copies first, then the durable repo copies, so a quote found
# locally resolves identically to one found in a fresh clone.
#
# An intake batch is only in the corpus once it is listed here. `check_zip_dupes.py
# --extract` lands files under 工作_si_main/si_<tag>/, and a folder that is not
# registered makes reconcile_si.py report those DOIs as still having no SI - which
# puts them back in the browser queue for a second download. naming_regression.py
# section J fails the build when a batch folder exists and is not listed.
FOLDERS = [
    ('工作_si_main/text_body', C.MAIN),
    ('_repo/cof-smiles-cleaner/paper_text', C.MAIN),
    ('_repo/cof-smiles-cleaner/papers', C.MAIN),
    ('工作_1022_1/text', C.MAIN),
    ('_repo/cof-smiles-cleaner/paper_text/1022_batch', C.MAIN),
    ('工作_si_main/text_si', C.SI),
    ('工作_si_main/text', None),                     # mixed: the name decides
    ('_repo/cof-smiles-cleaner/si_text', C.SI),
    ('工作_1022_1/si', C.SI),
    ('工作_si_main/si_20261027b/SI_downloads', C.SI),
    ('工作_si_main/si_acs_20261028', C.SI),
    ('_repo/cof-smiles-cleaner/si', C.SI),
    ('工作_si_main/pdf', None),                      # mixed: the name decides
    # 归档_分工B_1022/pdf was registered on 2026-10-30 while its 126 bodies were
    # being named, parsed and landed, and unregistered the same day once they were
    # in git: `papers/` is registered, so keeping the shelf registered too indexed
    # every one of them twice - the defect that made `noquote_evidence` report
    # three caches for a DOI holding one. What remains in that folder is 21 second
    # editions of DOIs the corpus already holds, which no reader should choose
    # between, so they stay on disk unregistered (see `workdir_sweep.py --keep`).
]
PDF_EXT = ('.pdf',)
DOC_EXT = ('.pdf', '.docx', '.doc', '.cif', '.fcf', '.zip')

_index = {}
_built_for = None
_folded = {}


def _walk(folder):
    """Every file under `folder`, at any depth.

    Depth does not matter to the index - what decides whether a file is in the
    corpus is its name plus the folder's kind. `si/` is one shelf of files with a
    folder per paper that has more than one item, `si_text/<batch>/` likewise, and
    both are read the same way.
    """
    try:
        entries = sorted(os.scandir(folder), key=lambda e: e.name)
    except OSError:
        return
    for e in entries:
        if e.is_dir():
            for sub in _walk(e.path):
                yield sub
        elif e.is_file():
            yield e.path


def build(force=False):
    """(doi stem, kind) -> [(tool_rank, folder priority, path), ...]"""
    global _index, _built_for, _folded
    if _index and not force:
        return _index
    idx = {}
    seen = {}
    for prio, (rel, dir_kind) in enumerate(FOLDERS):
        d = os.path.join(ROOT, rel.replace('/', os.sep))
        if not os.path.isdir(d):
            continue
        for fp in _walk(d):
            name = os.path.basename(fp)
            p = C.parse_name(name)
            if p['ext'] not in ('.txt', '.pdf', '.docx', '.doc',
                                '.cif', '.fcf', '.zip', '.html'):
                continue
            doi = p['doi']
            # A per-DOI folder is allowed to be the only place a document's
            # identity is written. `si/10.1021_acs.iecr.2c03698/ie2c03698_si_001.pdf`
            # is that DOI's ACS SI, but the name reads to parse_name as the stem
            # `ie2c03698_si_001` - not a DOI - so the file was filed under a stem no
            # lookup can ask for, and `holding('10.1021/acs.iecr.2c03698')` answered
            # "no SI" for 2 MB that is on the shelf. `manual_download_sheet.py` then
            # booked a download for a document the corpus already holds. A folder
            # may only speak when its whole name is a DOI (`plausible_doi`, the
            # write-grade test, not the DOI-shaped `looks_like_doi`).
            if not doi or not C.plausible_doi(doi):
                holder = os.path.basename(os.path.dirname(fp))
                if C.plausible_doi(holder):
                    doi = holder
            if not doi:
                continue
            kind = p['kind'] or dir_kind
            if not kind:
                continue
            # One document, one entry. `_walk` recurses, so a FOLDERS entry that
            # sits inside another one - `paper_text/1022_batch` inside
            # `paper_text` - indexes every file in it twice, and the two paths are
            # byte-identical. That made `texts()` return the same file as rank 0
            # and rank 1, so `noquote_evidence` reported three caches for a DOI
            # holding one and flagged correct evidence as `not_best_cache`. Keyed
            # on realpath because papers/, 论文文件/papers and 代码_数据获取/papers
            # are three reparse points onto a single folder.
            real = os.path.realpath(fp)
            key = (real, kind)
            if key in seen:
                continue
            seen[key] = True
            rank = TOOL_RANK.get(p['tool'] if p['ext'] == '.txt' else None, 3)
            if p['ext'] == '.txt' and p['tool'] is None:
                rank = TOOL_RANK['layout']
            idx.setdefault((doi, kind), []).append((rank, prio, fp))
    for k in idx:
        idx[k].sort()
    _index = idx
    # A DOI is case-insensitive by registration, but a file name is not. RSC
    # writes `10.1039/C7CC05172G` in its own pages, so a landed SI carries the
    # upper case and every row and queue line - which the sheet builds from the
    # lower case the DB stores - asks for the lower one. Measured 2026-10-31: 5
    # files on `工作_si_main/pdf` are named upper-case, and
    # `10.1039_C7CC05172G__SI.pdf` is that paper's only SI, so `si_probe`
    # answered "no __SI cache in the corpus" about a document sitting on the
    # shelf. The exact key still wins; this map is only consulted when it misses.
    fold = {}
    for (doi, kind) in idx:
        fold.setdefault((doi.casefold(), kind), []).append((doi, kind))
    _folded = fold
    _built_for = len(FOLDERS)
    return idx


def _stem(doi_or_stem):
    return C.doi_stem(doi_or_stem) if '/' in (doi_or_stem or '') else (doi_or_stem or '')


def entries(doi_or_stem, kind):
    """Best-first paths for one DOI and kind; builds the index on first use."""
    if not _index:
        build()
    key = (_stem(doi_or_stem), kind)
    got = _index.get(key)
    if got:
        return got
    out = []
    for alt in _folded.get((key[0].casefold(), kind), []):
        out.extend(_index.get(alt, []))
    out.sort()
    return out


def texts(doi_or_stem, kind):
    """Cached text files for one DOI, best extraction first."""
    return [fp for _r, _p, fp in entries(doi_or_stem, kind)
            if fp.lower().endswith('.txt')]


def read_texts(doi_or_stem, kind, tool=None, join='\n\n'):
    """The cached text itself: one document, every extract joined best-first.

    Rounds that slice evidence between verbatim markers (join_1027_*,
    join_wiley_1027) want the whole text of one kind of document; this is the
    naming-aware version of the `open(TXT / <safe> + '_mu.txt')` they used to
    do by hand. `tool` narrows to one extractor or a list of them - a Word/zip
    dump counts as PyMuPDF-grade text, a layout dump does not.
    """
    want = None if tool is None else (tool if isinstance(tool, (list, tuple)) else (tool,))
    out = []
    for fp in texts(doi_or_stem, kind):
        if want and C.parse_name(fp)['tool'] not in want:
            continue
        try:
            with open(fp, encoding='utf-8', errors='ignore') as fh:
                out.append(fh.read())
        except OSError:
            continue
    return join.join(out)


def cache_file(doi_or_stem, kind, filename):
    """One cached text picked out by name - the file a stored quote came from.

    `paper_evidence.text_file` keeps a name, never a path: the same document is
    cached in this machine's working folders and in the repo copy, so the row
    says *which* cache and this decides *where* it is, best-ranked first. A
    name that is not in the index for that DOI and kind returns '' - which is
    itself the finding, because the evidence of that row is no longer on disk.
    """
    want = os.path.basename(filename or '')
    if not want:
        return ''
    for _r, _p, fp in entries(doi_or_stem, kind):
        if os.path.basename(fp) == want:
            return fp
    return ''


def documents(doi_or_stem, kind):
    """The PDFs (and Word/structure files) held for one DOI, best first."""
    return [fp for _r, _p, fp in entries(doi_or_stem, kind)
            if not fp.lower().endswith('.txt')]


def pdfs(doi_or_stem, kind):
    return [fp for fp in documents(doi_or_stem, kind) if fp.lower().endswith('.pdf')]


def summary():
    build()
    kinds = {}
    for (_s, k) in _index:
        kinds[k] = kinds.get(k, 0) + 1
    return {'dois': len({s for (s, _k) in _index}), 'main': kinds.get(C.MAIN, 0),
            'SI': kinds.get(C.SI, 0), 'paths': sum(len(v) for v in _index.values())}


def all_paths(kind=None):
    """Every indexed path, as (stem, kind, path) - the whole corpus in one call.

    `repo_lint.py` needs the census ("what does this machine hold that the repo
    does not?") and asking for it through the index keeps that question inside the
    same naming contract as every read: a tool that walks the folders itself would
    count files the index refuses to name, and the two numbers would disagree in a
    way nobody could explain. `kind` narrows to MAIN or SI.
    """
    build()
    out = []
    for (stem, k), bucket in _index.items():
        if kind and k != kind:
            continue
        for _rank, _prio, fp in bucket:
            out.append((stem, k, fp))
    return out


if __name__ == '__main__':
    import cli_help                      # noqa: E402  (--help answers, never jobs)
    cli_help.answer_if_help(__doc__)
    sys.stdout.reconfigure(encoding='utf-8')
    print(summary())
    for a in sys.argv[1:]:
        st = _stem(a)
        for kind in (C.MAIN, C.SI):
            print(f'  {st} {kind}:')
            for fp in texts(st, kind)[:6]:
                print('     text', os.path.relpath(fp, ROOT))
            for fp in documents(st, kind)[:6]:
                print('     doc ', os.path.relpath(fp, ROOT))
