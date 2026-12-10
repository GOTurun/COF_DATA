# -*- coding: utf-8 -*-
"""One naming scheme for papers, their SI, and every parsed-text cache.

    <doi>__main.pdf                         <doi>__main__mu.txt
    <doi>__SI.pdf                           <doi>__main__layout.txt
    <doi>__SI-2.pdf                         <doi>__SI__mu.txt
    <doi>__SI-2__docx.txt

* <doi> is the DOI with '/' replaced by '_' (10.1002/adma.201201185 ->
  10.1002_adma.201201185). Nothing else in the name may contain "__".
* the kind token says what the document IS: __main (the article) or __SI
  (supporting information). This is the point of the whole scheme: the old
  corpus mixed _SI, _SI1, _SM, _ESM, _suppl and files named with the bare DOI,
  so an SI downloaded as <doi>.pdf sat next to the article's own <doi>.pdf -
  and, worse, an article copy sat inside si/ - and a loader could not tell
  them apart.
* __SI-n only when one article has several SI parts; the publisher's own
  numbering is kept (SI1 -> SI-1).
* text caches add a tool token: __mu (PyMuPDF block order - what the audit
  matcher reads), __layout (layout-mode dump, and any pre-2026-10-28 dump of
  unknown provenance - readable, but too weak to quote evidence from), __docx
  (Word / Wiley zip that is really an OOXML document).

Legacy names still parse: parse_name() recognises them, so anything written
before the rename keeps resolving through the manifest.

The same scheme is the write contract from 2026-10-28 onwards - nothing new
enters the corpus under another spelling:

* a file that lands from a publisher is named by `si_filename()` / `build()`
  (see the fetchers), never by hand;
* text for a document is written with `cache_path()` / `write_cache()`, which
  take the *source* document's name and derive `<doi>__<kind>[-n]__<tool>.txt`,
  so a cache can never be filed against the wrong half of a paper;
* anything else that wants to create a file calls `assert_canonical()` first -
  it raises BadName for a bare `<doi>.pdf`, a cache with no tool token, or a
  hand-typed variant, and the fix it names is `normalize_names.py --dirs`.

Reading stays folder-agnostic: `textindex.py` answers "where is this DOI's
article / SI text", `cofnames.py` answers "what may I call this new file".
"""
import os
import re

MAIN = 'main'
SI = 'SI'
TOOLS = ('mu', 'layout', 'docx')

# every supporting-information marker the corpus was found to use
SI_TOKENS = ('SI', 'SI1', 'SI2', 'SI3', 'SI4', 'SM', 'ESM', 'suppl', 'suppinfo',
             'supporting-information', 'supporting_information', 'SI_info')
_KI = re.compile(r'(_SI(?:[_-]?\d+)?|_SM|_ESM|_suppl\w*|_suppinfo)$', re.I)
_TOOL = re.compile(r'(_mu|_docx|_layout)$', re.I)
_DOI_LIKE = re.compile(r'^\d{2,4}\.\d{3,5}')
_KIND_TAIL = re.compile(r'^(main|SI)(?:-(\d+))?$', re.I)

# publisher wording that only ever turns up on a supporting-information
# download: `10.1002_anie.201411262__201411262_sm_miscellaneous_information.pdf`,
# `..._sup-0001-SuppMat.pdf`, `..._suppl.pdf`, `..._Supporting_Information.docx`
_SI_WORDS = {'si', 'sm', 'esm', 'supp', 'suppl', 'suppmat', 'suppinfo',
             'supplementary', 'supporting', 'information', 'misc', 'miscellaneous'}


def doi_stem(doi):
    """DOI as it appears in file names."""
    return (doi or '').strip().replace('/', '_')


# a publisher's own template, left unfilled on an accepted manuscript: the file
# is real, the identifier is not yet assigned, and a name built from it is a DOI
# that resolves nowhere.
_DOI_JUNK = re.compile(r'please|will|filled|assign|manuscript|editorial|staff|'
                       r'tbd|to be|subject to', re.I)
_DOI_PREFIX = re.compile(r'10\.\d{4,5}$')
# a suffix segment is the publisher's own article id: it starts alphanumeric and
# holds no spaces or path syntax beyond the slashes that separate its segments.
_DOI_SEGMENT = re.compile(r'[A-Za-z0-9][A-Za-z0-9._\-()a-z%/+]*$')


def doi_from_stem(stem):
    """Decode a file-name stem back to a DOI. `doi_stem` wrote every `/` as `_`."""
    return (stem or '').strip().replace('_', '/')


def plausible_doi(stem):
    """True when a DOI-writing stem really is one, and not a sentence or a template.

    `looks_like_doi` only reads the prefix, because its job is to tell a paper
    from a report in a mixed folder; that is not enough to *write a name*. On
    2026-10-30 `归档_分工B_1022/pdf` held `10.1002_adma._please.pdf` and
    `10.1002_anie.200_will.pdf` - accepted manuscripts saved before the number was
    assigned, whose first page reads `DOI: 10.1002/adma.((please add manuscript
    number))` - and the renamer would have canonised both into DOIs that resolve
    nowhere. A DOI suffix may hold more than one slash (`10.1155/2021/8811932` is a
    real Hindawi one), so the test is that no segment is empty, none dangles on a
    separator, and none is an unfilled template. Measured against all 3111 index
    stems it rejects 21, and not one of them is a DOI: publisher article numbers,
    `NODOI_*` placeholders and `out.txt`.
    """
    doi = doi_from_stem(stem)
    if not doi:
        return False
    prefix, sep, suffix = doi.partition('/')
    if not sep or not _DOI_PREFIX.fullmatch(prefix) or not suffix:
        return False
    if _DOI_JUNK.search(doi):
        return False
    parts = suffix.split('/')
    return all(p and not p.endswith('.') and _DOI_SEGMENT.fullmatch(p) for p in parts)


def looks_like_doi(stem):
    """True when a name stem starts like a DOI.

    Lets a folder that mixes papers with reports and manifests address only the
    DOI-addressable files and leave the rest to their owners. Use `plausible_doi`
    before writing a name from a stem: this one asks "is it DOI-shaped", the other
    asks "is it a DOI".
    """
    return bool(_DOI_LIKE.match(stem or ''))


def _si_marker(text):
    """True when a name fragment carries one of the publisher SI markers."""
    return any(w in _SI_WORDS or w.startswith('sup')
               for w in re.split(r'[^A-Za-z0-9]+', (text or '').lower()) if w)


def parse_name(filename):
    """-> dict(doi, kind, part, tool, ext, canonical, legacy) for any name we use.

    kind is None when the name does not say: a bare <doi>.txt or <doi>_mu.txt
    is the *directory's* business, not the file name's (see normalize_names.py).
    """
    base, ext = os.path.splitext(os.path.basename(filename))
    ext = ext.lower()
    if '__' in base:
        fields = base.split('__')
        head = fields[0]
        # <stem>__<token>[__<token>...] - the head is the DOI (or, for the
        # handful of publisher filenames we deliberately kept, whatever stands
        # in its place), so the double underscore always means "token follows".
        kind = part = tool = None
        for j, tok in enumerate(fields[1:]):
            m = _KIND_TAIL.match(tok)
            if m:
                kind = MAIN if m.group(1).lower() == 'main' else SI
                part = m.group(2)
                for later in fields[j + 2:]:
                    if later.lower() in TOOLS:
                        tool = later.lower()
                        break
                break
        tail_junk = '__'.join(fields[1:])
        if kind is None and _si_marker(tail_junk):
            kind = SI          # downloaded under the publisher's own name
        canonical = bool(kind) and os.path.basename(filename) == build(
            head, kind, part=part, tool=tool, ext=ext)
        return {'doi': head, 'kind': kind, 'part': part, 'tool': tool,
                'ext': ext, 'canonical': canonical,
                'legacy': None if kind else tail_junk}
    # legacy: <doi>[_SI|_SM|...][_docx][_mu].<ext>
    tools = []
    while True:  # <doi>_SI_docx_mu.txt carries two tokens, so peel them off
        m = _TOOL.search(base)
        if not m:
            break
        tools.append(m.group(1).lower().lstrip('_'))
        base = base[:m.start()]
    # docx/layout say what the document was; _mu only says how it was read out
    tool = next((t for t in tools if t in ('docx', 'layout')), None) or \
        (tools[0] if tools else None)
    legacy_kind = None
    m = _KI.search(base)
    if m:
        legacy_kind = m.group(1).lstrip('_')
        base = base[:m.start()]
    kind = part = None
    if legacy_kind:
        d = re.match(r'^(?:SI|SM|ESM|suppl\w*|suppinfo)[_-]?(\d*)$',
                     legacy_kind, re.I)
        kind = SI
        if d and d.group(1):
            part = d.group(1)
    return {'doi': base, 'kind': kind, 'part': part, 'tool': tool, 'ext': ext,
            'canonical': False, 'legacy': legacy_kind}


def build(doi_or_stem, kind, part=None, tool=None, ext='pdf'):
    # doi_stem() is not decoration here: passing the raw DOI - `10.1021/jacs.0c05970`,
    # which is how the database and Crossref write it - used to leave the slash in
    # the name, and a name with a slash is a directory. fix_cache_doi.py hit that on
    # 2026-10-29 while renaming a mislabelled cache, and os.path.join hid it by
    # quietly making `10.1021/` a subfolder. So the DOI is always sanitised, and the
    # result is checked.
    stem = doi_stem(doi_or_stem)
    ext = ext if ext.startswith('.') else '.' + ext
    tok = MAIN if kind == MAIN else SI
    if part:
        tok = f'{tok}-{part}'      # SI parts keep the publisher's numbering; a
    tail = f'__{tool}' if tool else ''   # second copy of one article gets __main-2
    name = f'{stem}__{tok}{tail}{ext}'
    if os.sep in name or (os.altsep and os.altsep in name):
        raise BadName(f'build({doi_or_stem!r}) would produce a path, not a name: {name}')
    return name


def name_for(doi, kind, ext, tool=None, part=None):
    return build(doi_stem(doi), kind, part=part, tool=tool, ext=ext)


def si_filename(doi, n=1, ext='pdf'):
    """The name for the nth supporting-information file of one article.

    `__SI.pdf` for the first, `__SI-2.pdf` for the second: a download lands
    with its kind already written into the name, which is the whole point -
    the old `<doi>_SI_2.pdf` spelling dropped an SI next to the article and
    left every loader to guess. Fetchers call this.
    """
    return build(doi_stem(doi), SI, part=None if n in (0, 1) else str(n),
                 tool=None, ext=ext)


def is_canonical(filename):
    return parse_name(filename)['canonical']


class BadName(ValueError):
    """A file name that would add a new spelling to the corpus."""


def assert_canonical(filename, kind=None, tool=None):
    """Parse `filename` or raise BadName - the guard every writer goes through.

    Since 2026-10-28 the rule for anything created from now on is: the name
    carries the DOI stem, a kind token, and (for a text cache) a tool token, and
    it is exactly what build() would produce. Legacy names still *read* fine,
    they just may not be *written* again. A caller that only has a bare
    `<doi>.pdf` gets an error telling it to run `normalize_names.py --dirs`
    first, which is the point: the kind decision is made once, in the open, and
    recorded in a manifest - not re-guessed by every extractor.
    """
    name = os.path.basename(filename or '')
    p = parse_name(name)
    problems = []
    if not p['doi']:
        problems.append('no DOI stem in the name')
    if not p['kind']:
        problems.append(f"no __main/__SI token; want e.g. {build(p['doi'] or '<doi>', MAIN, ext=p['ext'])}")
    if p['kind'] and not p['canonical']:
        problems.append('not the canonical spelling; want ' +
                        build(p['doi'], p['kind'], part=p['part'],
                              tool=p['tool'], ext=p['ext']))
    if p['ext'] == '.txt' and p['kind'] and not p['tool']:
        problems.append('a text cache needs a tool token (__mu / __docx / __layout)')
    if kind is not None and p['kind'] != kind:
        problems.append(f'kind is {p["kind"]}, caller said {kind}')
    if tool is not None and p['tool'] != tool:
        problems.append(f'tool is {p["tool"]}, caller said {tool}')
    if problems:
        raise BadName(f'{name}: ' + '; '.join(problems))
    return p


def cache_name(src, tool, kind=None, ext='.txt'):
    """The canonical cache name for text read out of `src`.

    `src` is the document's own file name (or path), so the DOI, the kind and
    the SI part come from it and the cache cannot be filed against the wrong
    half of the paper - `<doi>__SI-2.pdf` -> `<doi>__SI-2__mu.txt`. A full DOI
    (`10.1039/c3ce41091a`) is accepted too, but then `kind` must be given.
    """
    s = (src or '').strip()
    if '/' in s and not s.lower().endswith(('.pdf', '.txt', '.docx', '.doc', '.zip')):
        stem, k, part = doi_stem(s), kind, None
        if not k:
            raise BadName(f'{s}: a DOI alone does not say __main or __SI')
    else:
        p = parse_name(s)
        stem, k, part = p['doi'], kind or p['kind'], p['part']
        if not stem:
            raise BadName(f'{s}: no DOI stem in the name')
        if not k:
            raise BadName(f'{s}: name carries no __main/__SI token - run '
                          f'normalize_names.py --dirs <folder> on it first')
    name = build(stem, k, part=part, tool=tool, ext=ext)
    assert_canonical(name, kind=k, tool=tool)
    return name


def cache_path(out_dir, src, tool, kind=None):
    """Where `src`'s `<tool>` text cache goes, with the name already checked."""
    name = cache_name(src, tool, kind=kind)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    return os.path.join(out_dir, name) if out_dir else name


def write_cache(out_dir, src, tool, text, kind=None):
    """Write `text` as `src`'s cache and return the path.

    The only blessed way to create a cache: the caller hands over the document
    it extracted from, so the name is derived, never typed.
    """
    path = cache_path(out_dir, src, tool, kind=kind)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(text)
    return path


def describe(filename):
    p = parse_name(filename)
    kind = p['kind'] or '?'
    part = f"-{p['part']}" if p['part'] else ''
    tool = f" ({p['tool']})" if p['tool'] else ''
    return f"{p['doi']} :: {kind}{part}{tool} {p['ext']}"


MAGIC_BY_EXT = {'.pdf': 'pdf', '.docx': 'zip', '.zip': 'zip', '.xlsx': 'zip',
                '.pptx': 'zip', '.doc': 'ole', '.xls': 'ole', '.ppt': 'ole'}


def magic_bytes(content):
    """The same question as `magic_class`, asked of bytes still in memory.

    A fetcher decides whether to keep a download before it has a path, so the
    rule has to be one function and not two that can drift apart - which is how
    "only %PDF counts" ended up in some fetchers and not others.
    """
    head = content[:8]
    if head[:4] == b'%PDF':
        return 'pdf'
    if head[:2] == b'PK':
        return 'zip'
    if head[:4] == b'\xd0\xcf\x11\xe0':
        return 'ole'
    return None


def magic_class(path):
    """What the bytes say the file is ('pdf' / 'zip' / 'ole'), or None.

    The extension in a corpus name is not decoration: `__SI.pdf` is opened by the
    PDF reader and `__SI.docx` by the Word one, so a file whose name and bytes
    disagree parses as nothing and its rows read as having no SI. Wiley served
    four SI as docx named `.pdf` and the corpus carried them that way until
    2026-10-30, because the intake accepted the download without asking it.
    """
    try:
        with open(path, 'rb') as fh:
            head = fh.read(8)
    except OSError:
        return None
    return magic_bytes(head)


def same_bytes(a, b, chunk=1 << 20):
    """Byte-for-byte identity, cheaply, for the bare-<doi> ambiguity check."""
    try:
        if os.path.getsize(a) != os.path.getsize(b):
            return False
        with open(a, 'rb') as fa, open(b, 'rb') as fb:
            while True:
                x, y = fa.read(chunk), fb.read(chunk)
                if x != y:
                    return False
                if not x:
                    return True
    except OSError:
        return False


def _shingles(text, n=6):
    """Word n-grams; order-insensitive enough to compare a layout dump against
    a PyMuPDF dump of the same document."""
    w = re.sub(r'\s+', ' ', (text or '').lower()).strip().split(' ')
    if not w or w == ['']:
        return set()
    if len(w) < n:
        return {tuple(w)}
    return set(tuple(w[i:i + n]) for i in range(len(w) - n + 1))


def _read(path):
    try:
        with open(path, encoding='utf-8', errors='ignore') as fh:
            return fh.read()
    except OSError:
        return ''


def overlap(a, b, n=6):
    """How much of text file `a` is found inside text file `b` (0..1).

    Measured on this corpus: a text cache of the article sits at 0.38-0.97 of
    the article's own cache, while the same cache against a different document
    (its SI) sits at 0.01-0.06 - so 0.3 separates the two with room either way.
    """
    sa, sb = _shingles(_read(a), n), _shingles(_read(b), n)
    if not sa:
        return 0.0
    return len(sa & sb) / len(sa)


def overlap_text(text, path, n=6):
    """Same measure with one side already in memory (a PDF page run)."""
    sa, sb = _shingles(text, n), _shingles(_read(path), n)
    if not sa:
        return 0.0
    return len(sa & sb) / len(sa)
