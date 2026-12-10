# -*- coding: utf-8 -*-
"""norm.py - the ONE text normaliser for COF provenance matching.

Before this module the canonical audit chain (audit_body_candidates.clean) hand-rolled
a ligature/dash/subscript table, while the session intake/gate/verifier scripts stripped
all non-ASCII.  A real RSC synthesis quote printed with a typographic ligature
("Schi\ufffbbase", U+FB00) matched under the table and not under the strip -> valid rows were
silently killed.  This module is the single source both sides import.

NFKC folds most of the hand table in one pass and more:
    fi/ligature block U+FB00-FB06 -> ff fi fl ffi ffl
    subscripts U+2080-2089        -> 0-9      superscripts \u00b9\u00b2\u00b3 -> 1 2 3
    full-width forms              -> ascii
    circled / a few spaces         -> plain
NFKC does NOT fold the punctuation the old table listed, so clean() applies the table
AFTER NFKC (a strict superset of the old behaviour - nothing old stops working).

Entry points:
    clean(text)   NFKC + dash/degree/prime table.  Structure-preserving.  Canonical
                  verbatim/name matching imports this.  (Same meaning as the old
                  audit_body_candidates.clean, now Unicode-broadened.)
    squash(text)  clean() then one-space collapse, KEEPING printable unicode.
                  Numeric/unit alignment (condition_mismatch) uses this so \u00b0C survives.
    N(text)       clean() then drop remaining non-ASCII to a space, then collapse.
                  ASCII-fold substring comparator for quote-vs-cache checks.
    key(text)     alphanumeric-only lowercase key for name identity.
"""
import unicodedata
import re

# punctuation NFKC leaves alone but PDFs mix freely: the exact table the audit chain
# relied on, kept verbatim so delegating to norm is a pure superset, not a behaviour change.
_TABLE = {
    '\u2212': '-', '\u2010': '-', '\u2011': '-', '\u2013': '-', '\u2014': '-', '\u2015': '-',
    '\u02da': '\u00b0', '\u00ba': '\u00b0', '\u1d52': '\u00b0',
    '\u2019': "'", '\u2032': "'", '\u02b9': "'",
    '\u00ad': '',   # soft hyphen
}


def clean(text):
    """PDF punctuation table first, then NFKC. Structure-preserving; never strips.

    The table runs BEFORE NFKC on purpose: some of its keys (ring-above U+02DA,
    a few spacing marks) are themselves decomposed by NFKC, so folding them to
    a canonical degree sign first keeps the mapping the audit chain relied on.
    """
    if not text:
        return ""
    for k, v in _TABLE.items():
        text = text.replace(k, v)
    return unicodedata.normalize("NFKC", text)


def squash(text):
    """clean() + whitespace collapse, unicode preserved (for unit/number alignment)."""
    return re.sub(r"\s+", " ", clean(text)).strip()


def N(text):
    """ASCII-fold substring comparator: clean() then non-printable-ASCII -> space."""
    if not text:
        return ""
    s = re.sub(r"[^\x20-\x7e]", " ", clean(text))
    return re.sub(r"\s+", " ", s).strip()


def key(text):
    """Alphanumeric-only lowercase key for name identity."""
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


# Extra lookalikes that only matter for TEMPERATURE/UNIT alignment (condition_mismatch):
# a degree sign PDFs render as white-circle/ring/micro, mu as µ/μ, Angstrom, arrows.
_UNIT_TABLE = (
    ('\u00a0', ' '), ('\u25e6', '\u00b0'), ('\u02da', '\u00b0'),
    ('\u2218', '\u00b0'), ('\u00ba', '\u00b0'), ('\u03bc', 'u'),
    ('\u00b5', 'u'), ('\u2013', '-'), ('\u2014', '-'),
    ('\u2192', '->'), ('\u00e5', 'a'), ('\u212b', 'a'),
)


def unit_squash(text):
    """Lowercase, unit-lookalikes folded to one char, whitespace collapsed.

    The old condition_mismatch.squash, now the single source so unit matching
    cannot drift from every other normaliser.
    """
    t = text or ''
    for src, dst in _UNIT_TABLE:
        t = t.replace(src, dst)
    return re.sub(r"\s+", " ", clean(t).lower())


__all__ = ["clean", "squash", "N", "key", "unit_squash"]
