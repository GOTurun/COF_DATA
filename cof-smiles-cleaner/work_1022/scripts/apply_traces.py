# -*- coding: utf-8 -*-
"""Apply 1022_1 audit traces to the COF database.

Safety rails (this is why the agents only write trace files):
  1. every trace db_idx must exist in that paper's own input slice, and the
     record's cof_name must still match the slice -> no stale-index writes;
  2. evidence_quote must be verbatim in the paper (>=80% of its 24-character
     chunks present in the main text or its SI) -> abstract paraphrase fails;
  3. only status=SYNTHESIZED materials write anything;
  4. condition keys are only FILLED where the record is blank - an existing
     value is never paraphrased away (72 h stays 72 h, SMILES stay attached);
     identity is decided by canonical SMILES where available;
  5. a genuine recipe disagreement (water/RT vs 120 C solvothermal) means the
     record and the paper are not the same experiment: neither the DOI nor the
     conditions are written, the case goes to name_collisions for review;
  6. a material the DB does not have becomes a new record as soon as the paper
     names its monomers plus verbatim synthesis evidence; incomplete recipes
     are stored with nulls to be finished from the SI;
  7. timestamped backup + full change log before writing.

Run:  python apply_traces.py            # dry run, prints the plan
      python apply_traces.py --apply    # write
"""
import argparse, json, os, re, shutil, sys, time, collections

BASE = r"C:\Users\zh447\OneDrive - The University of Hong Kong - Connect\桌面\phd\COF"
WORK = os.path.join(BASE, "工作_1022_1")
TRACES = os.path.join(WORK, "traces")
INPUTS = os.path.join(WORK, "inputs")
TEXTS = os.path.join(WORK, "text")
DB = os.path.join(BASE, "数据文件", "cof_data_smiles_dois.json")

sys.stdout.reconfigure(encoding="utf-8")

CKEY = ("solvents", "temperature", "time", "catalyst", "method")
PAPER_KEYS = ("cof_name", "ligands", "synthesis_conditions", "pxrd_data",
              "paper_doi", "paper_title", "paper_year", "paper_journal",
              "paper_match", "paper_source")


def squash(s):
    return re.sub(r"[^0-9a-z]", "", str(s or "").lower())


def quote_coverage(quote, hay):
    """PDF text extraction interleaves footnotes/columns, so a genuine verbatim
    quote can break mid-sentence. Require the quote to be built out of short
    chunks that all occur in the paper - a paraphrase scores far lower."""
    q = squash(quote)
    if len(q) < 40:
        return 0.0
    chunks = [q[i:i + 24] for i in range(0, len(q), 24)]
    # the tail of a chunk list can be shorter than 24 chars
    chunks = [c for c in chunks if len(c) >= 12]
    if not chunks:
        return 0.0
    return sum(1 for c in chunks if c in hay) / len(chunks)


def load_slice(safe, inputs=None):
    """idx -> cof_name and idx -> record, from the input the agent was given."""
    for prefix in ("", "CAND_"):
        p = os.path.join(inputs or INPUTS, prefix + safe + ".json")
        if os.path.exists(p):
            j = json.load(open(p, encoding="utf-8"))
            rows = j.get("db_records") or j.get("candidates") or []
            return {r["idx"]: r for r in rows}, j
    return {}, None


def cond_equal(a, b):
    return squash(json.dumps(a, sort_keys=True)) == squash(json.dumps(b, sort_keys=True))


def is_blank(v):
    if v is None or v == "" or v == [] or v == {}:
        return True
    if isinstance(v, dict):
        return all(is_blank(x) for x in v.values())
    if isinstance(v, list):
        return all(is_blank(x) for x in v)
    return False


def _num(v):
    if isinstance(v, bool) or isinstance(v, str):
        m = re.search(r"-?\d+(?:\.\d+)?", str(v).replace(",", ""))
        return float(m.group()) if m else None
    if isinstance(v, (int, float)):
        return float(v)
    return None


TIME_H = {"h": 1, "hour": 1, "hours": 1, "hr": 1, "hrs": 1,
          "d": 24, "day": 24, "days": 24, "min": 1 / 60.0, "minute": 1 / 60.0}
TEMP_OFFSET = {"k": -273.15, "°c": 0, "c": 0, "℃": 0}


def time_hours(v):
    if not isinstance(v, dict):
        return None
    val = _num(v.get("value"))
    if val is None:
        return None
    return val * TIME_H.get(str(v.get("unit") or "h").strip().lower(), 1)


def temp_c(v):
    if not isinstance(v, dict):
        return None
    val = _num(v.get("value"))
    if val is None:
        return None
    return val + TEMP_OFFSET.get(str(v.get("unit") or "°C").strip().lower(), 0)


def name_keys(s):
    """Every plausible identifier of a chemical: the whole string plus each
    parenthetical/comma-delimited fragment, punctuation-free and lowercase."""
    txt = str(s or "")
    out = []
    for frag in re.split(r"[(),;/]", txt):
        k = squash(frag)
        if len(k) >= 4:
            out.append(k)
    k = squash(txt)
    if k and k not in out:
        out.insert(0, k)
    return out


_CHEM_WORD = re.compile(
    r"(benz|anil|triaz|amin|aldehyd|acid|oxide|hydraz|imine|naphth|anthr|"
    r"phthal|porphyr|terphenyl|phenanthr|cyclo|hexa|hepta|methacryl|salicyl)", re.I)


def canon_lig(name):
    """Identifier for a monomer that keeps whatever distinguishes it.
    'TFB (1,3,5-triformylbenzene)' and '1,3,5-triformylbenzene (TFB)' both give
    'tfb', but '2,3-DHTA' and '2,5-DHTA' stay apart (the old first-uppercase-token
    rule gave both 'dhta' and merged two different COFs) and 'DB-(CH3)2' is not 'DB'."""
    txt = str(name or "").strip()
    if len(re.findall(r"[()]", txt)) == 2:
        m = re.match(r"^(.*?)\s*\(([^()]*)\)\s*$", txt)
        if m:
            outer, inner = m.group(1), m.group(2)
            ko, ki = squash(outer), squash(inner)
            short_o = len(ko) <= 12 and not _CHEM_WORD.search(outer)
            short_i = len(ki) <= 12 and not _CHEM_WORD.search(inner)
            if short_i and not short_o:
                return ki
            if short_o and not short_i:
                return ko
            return squash(txt)      # substituent / locant pattern: keep it all
    return squash(txt)


def lig_name_key(ligands):
    ids = sorted({canon_lig(l.get("name")) for l in ligands or [] if canon_lig(l.get("name"))})
    return tuple(ids) if ids else None


def lig_smi_key(ligands):
    """Canonical SMILES set, only when every named monomer parses - then isomers
    and substituents compare as chemistry instead of as spelling."""
    named = [l for l in ligands or [] if l.get("name")]
    if len(named) < 2:
        return None
    smis = {canon_smi(l.get("smiles")) for l in named}
    if None in smis or len(smis) < 2:
        return None
    return tuple(sorted(smis))


def lig_key(ligands):
    return lig_smi_key(ligands) or lig_name_key(ligands)


def build_lig_index(data):
    idx = collections.defaultdict(list)
    for i, e in enumerate(data):
        k = lig_name_key(e.get("ligands") or [])
        if k:
            idx[k].append(i)
    return idx


def build_lig_smi_index(data):
    idx = collections.defaultdict(list)
    for i, e in enumerate(data):
        k = lig_smi_key(e.get("ligands") or [])
        if k:
            idx[k].append(i)
    return idx


def build_smiles_map(data):
    """name fragment -> SMILES, learned from the ligands/solvents/catalysts that
    the database already carries, so a paper-derived record can be enriched the
    same way instead of losing SMILES."""
    votes = collections.defaultdict(collections.Counter)
    def eat(name, smi):
        if not name or not smi or not isinstance(smi, str):
            return
        for k in name_keys(name):
            votes[k][smi] += 1
    for e in data:
        for l in e.get("ligands") or []:
            eat(l.get("name"), l.get("smiles"))
        sc = e.get("synthesis_conditions") or {}
        for s in sc.get("solvents") or []:
            eat(s.get("name"), s.get("smiles"))
        eat((sc.get("catalyst") or {}).get("name"), (sc.get("catalyst") or {}).get("smiles"))
    return {k: c.most_common(1)[0][0] for k, c in votes.items()}


def add_smiles(items, smi_map):
    """items: list of {name, ...} dicts -> returns new list with smiles filled in."""
    out = []
    for it in items or []:
        d = dict(it)
        if not d.get("smiles"):
            for k in name_keys(d.get("name")):
                if k in smi_map:
                    d["smiles"] = smi_map[k]
                    break
        out.append(d)
    return out


QUALIFIER = re.compile(r"\b(anhyd|anhydrous|degassed|deoxygenated|dry|distilled|"
                       r"deionized|freshly|ultrapure|aq|aqueous|solution)\b", re.I)

# Only identity-level abbreviations here: papers write '6 M HOAc' where the
# database says 'acetic acid', and treating that as a different catalyst would
# block a correct DOI attribution.
SYNONYMS = {
    "hoac": "aceticacid", "hac": "aceticacid", "acoh": "aceticacid",
    "ch3cooh": "aceticacid", "ethanoicacid": "aceticacid", "acetateacid": "aceticacid",
    "hcl": "hydrochloricacid", "h2so4": "sulfuricacid", "hbr": "hydrobromicacid",
    "tfa": "trifluoroaceticacid", "cf3cooh": "trifluoroaceticacid",
    "ptsa": "toluenesulfonicacid", "p-tsa": "toluenesulfonicacid",
    "mes": "mesitylene", "135tmb": "mesitylene", "trimethylbenzene": "mesitylene",
    "dio": "dioxane", "diox": "dioxane", "14dioxane": "dioxane",
    "dmac": "dimethylacetamide", "dma": "dimethylacetamide",
    "dmf": "dimethylformamide", "etoh": "ethanol", "meoh": "methanol",
    "thf": "tetrahydrofuran", "dcm": "dichloromethane",
    "odcb": "dichlorobenzene", "dcb": "dichlorobenzene",
    "12dcb": "dichlorobenzene", "12dichlorobenzene": "dichlorobenzene",
    "dba": "dibenzylideneacetone",
}
SYNONYMS = {squash(k): v for k, v in SYNONYMS.items()}


def chem_tokens(name):
    """Fragments that identify a chemical, ignoring drying qualifiers and whether
    the paper used the abbreviation or the systematic name."""
    txt = QUALIFIER.sub(" ", str(name or ""))
    txt = re.sub(r"\b\d+(\.\d+)?\s*[mMnN]\b", " ", txt)   # '6 M' is a strength, not an identity
    ids = set()
    for frag in re.split(r"[()（）\[\]{},;]| v/v |/\d|_", txt):
        for w in re.split(r"\s+", frag):
            k = squash(w)
            if 3 <= len(k) <= 20:
                ids.add(k)
                if k in SYNONYMS:
                    ids.add(SYNONYMS[k])
    whole = squash(re.sub(r"[()（）\[\]]", " ", txt))
    if whole:
        ids.add(whole)
        if whole in SYNONYMS:
            ids.add(SYNONYMS[whole])
    return ids


def same_chem(a, b):
    ta, tb = chem_tokens(a), chem_tokens(b)
    if not ta or not tb:
        return False
    if ta & tb:
        return True
    for x in ta:
        for y in tb:
            if x in y or y in x:
                return True
    return False


try:
    from rdkit import Chem, RDLogger
    from rdkit import RDConfig  # noqa: F401
    RDLogger.DisableLog("rdApp.*")
except Exception:
    Chem = None

_SMI_CACHE = {}


def canon_smi(s):
    if not Chem or not s or not isinstance(s, str):
        return None
    if s in _SMI_CACHE:
        return _SMI_CACHE[s]
    try:
        m = Chem.MolFromSmiles(s)
        c = Chem.MolToSmiles(m) if m is not None else None
    except Exception:
        c = None
    _SMI_CACHE[s] = c
    return c


def chem_same(a, b):
    """Identical chemical: canonical SMILES when both sides have usable ones
    (AcOH aq. == aqueous acetic acid), otherwise the cleaned names."""
    a = a if isinstance(a, dict) else {"name": a}
    b = b if isinstance(b, dict) else {"name": b}
    ca, cb = canon_smi(a.get("smiles")), canon_smi(b.get("smiles"))
    if ca and cb:
        return ca == cb
    return same_chem(a.get("name"), b.get("name"))


def ligands_compatible(db_lig, new_lig):
    """A shared name is not enough - COFs are defined by their building blocks.
    Zero matched monomers means the paper made a different material that reuses
    the name (CPF-1, CN-COF), so the existing record must not be credited."""
    if not db_lig or not new_lig:
        return True  # cannot decide here - the recipe conflict gate still applies
    for d in db_lig:
        if any(chem_same({"name": d.get("name"), "smiles": d.get("smiles")},
                         {"name": l.get("name"), "smiles": l.get("smiles")})
               for l in new_lig):
            return True
    return False


def merge_sc(old, new, smi_map):
    """Fill only what the record is missing. Existing structured values win: the
    paper wording is usually a paraphrase of the same recipe, and rewriting 72 h
    as 3 day or dropping a SMILES would be a downgrade.

    Every disagreement is logged. kind="wording" is the same chemical in other
    words; kind="real" means the paper describes a different synthesis (water at
    room temperature vs 120 C solvothermal), which is a signal that the record
    and the paper are not the same experiment."""
    merged = dict(old or {})
    touched, conflicts = [], []
    for k in CKEY:
        nv = new.get(k) if isinstance(new, dict) else None
        if is_blank(nv):
            continue
        ov = merged.get(k)
        if k == "solvents":
            if is_blank(ov):
                merged[k] = add_smiles(nv, smi_map)
                touched.append(k)
            else:
                ours, theirs = [s for s in ov if isinstance(s, dict)], nv
                if all(any(chem_same(t, d) for d in theirs) for t in ours):
                    pass  # DB system is covered by the paper's wording
                elif all(any(chem_same(t, d) for d in ours) for t in theirs):
                    merged[k] = add_smiles(nv, smi_map)  # paper names more solvents
                    touched.append(k)
                else:
                    conflicts.append({"key": k, "db": ov, "paper": nv, "kind": "real"})
        elif k in ("temperature", "time"):
            conv = temp_c if k == "temperature" else time_hours
            tol = 1 if k == "temperature" else 0.01
            if is_blank(ov):
                merged[k] = nv
                touched.append(k)
            elif conv(ov) is not None and conv(nv) is not None and abs(conv(ov) - conv(nv)) > tol:
                conflicts.append({"key": k, "db": ov, "paper": nv, "kind": "real"})
        elif k == "catalyst":
            ca = ov if isinstance(ov, dict) else {"name": ov}
            cn = nv if isinstance(nv, dict) else {"name": nv}
            if is_blank(ov):
                merged[k] = add_smiles([nv], smi_map)[0] if isinstance(nv, dict) else nv
                touched.append(k)
            elif chem_same(ca, cn):
                pass
            else:
                conflicts.append({"key": k, "db": ov, "paper": nv, "kind": "real"})
        else:  # method: free text, keep the richer existing one
            if is_blank(ov):
                merged[k] = nv
                touched.append(k)
            elif squash(ov) != squash(nv):
                conflicts.append({"key": k, "db": ov, "paper": nv, "kind": "wording"})
    return merged, touched, conflicts


def add_report(data, i, doi, safe, jobs, mat, cond, confl, relation,
               do_apply, reports, stats, monomers=None):
    """Attach a paper's own recipe to a record we must not re-attribute.

    paper_doi, paper_match and synthesis_conditions stay exactly as they were -
    that provenance belongs to another article, or the stored recipe genuinely
    disagrees. The evidence this batch produced is still worth keeping, so it
    goes into an append-only per-record literature list a human can compare
    against the primary recipe.
    """
    rec = data[i]
    mname = (mat.get("material_name_in_paper") or "").strip().lower()
    for old in rec.get("paper_reports") or []:
        if (old.get("paper_doi") or "").lower() == doi and \
           (old.get("material_name_in_paper") or "").strip().lower() == mname:
            stats["report-already-there"] += 1
            return
    row = {"paper_doi": doi,
           "paper_title": jobs.get(safe, {}).get("title"),
           "paper_year": jobs.get(safe, {}).get("year"),
           "paper_journal": jobs.get(safe, {}).get("journal"),
           "safe": safe,
           "material_name_in_paper": mat.get("material_name_in_paper"),
           "relation": relation,
           "match_how": mat.get("match_how"),
           "monomers_in_paper": [{"name": m.get("name"), "full_name": m.get("full_name"),
                                  "amount": m.get("amount"), "smiles": m.get("smiles")}
                                 for m in (mat.get("monomers") or monomers
                                           or (cond or {}).get("ligands") or [])],
           "synthesis_conditions": cond,
           "conflicts_with_record": confl,
           "evidence_section": mat.get("evidence_section"),
           "evidence_quote": (mat.get("evidence_quote") or "")[:400],
           "evidence_source": mat.get("evidence_source"),
           "confidence": mat.get("confidence")}
    reports.append({"idx": i, "cof_name": rec.get("cof_name"), **row})
    stats["report-" + relation] += 1
    if do_apply:
        rec.setdefault("paper_reports", []).append(row)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--revoke", action="store_true",
                    help="with --apply: clear paper_doi on records this audit found unproven")
    ap.add_argument("--traces", default=TRACES)
    ap.add_argument("--inputs", default=INPUTS,
                    help="directory of per-paper input slices (join_b writes inputs_join/)")
    args = ap.parse_args()

    data = json.load(open(DB, encoding="utf-8"))
    smi_map = build_smiles_map(data)
    lig_index = build_lig_index(data)
    lig_smi_index = build_lig_smi_index(data)
    jobs = {j["safe"]: j for j in json.load(open(os.path.join(WORK, "jobs.json"), encoding="utf-8")) if j.get("safe")}

    changes, new_rows, rejected, suspect = [], [], [], []
    thin_new, collide, conflicts, reports = [], [], [], []
    made = {}
    stats = collections.Counter()

    for safe in sorted(os.listdir(args.traces)):
        tdir = os.path.join(args.traces, safe)
        tfile = os.path.join(tdir, "judge_output.json")
        if not os.path.isdir(tdir) or not os.path.exists(tfile):
            continue
        trace = json.load(open(tfile, encoding="utf-8"))
        doi = (trace.get("doi") or jobs.get(safe, {}).get("doi") or "").lower()
        # This PDF has no registered DOI (the manuscript still carried the
        # placeholder '10.1021/jacs.xxxxxxx'). A fake string in paper_doi would
        # look like provenance without being one, so nothing is written for it.
        if not re.fullmatch(r"10\.\d{4,5}/[a-z0-9./;:_()\[\]<>+-]+", doi) or "xxx" in doi:
            stats["bad-doi"] += 1
            rejected.append({"safe": safe, "doi": doi,
                             "why": "DOI 未注册（占位符 xxxxxxx），该论文本次不写入",
                             "materials": [m.get("material_name_in_paper")
                                           for m in trace.get("materials") or []]})
            continue
        # A trace that re-attributed the paper to the DOI printed inside the PDF
        # (check_pdf_identity.py found one filename pointing at another article)
        # has to say how that was verified, otherwise nothing is written.
        job_doi = (jobs.get(safe, {}).get("doi") or "").lower()
        if job_doi and doi != job_doi:
            if not trace.get("doi_verified_via"):
                stats["doi-unverified"] += 1
                rejected.append({"safe": safe, "doi": doi, "filename_doi": job_doi,
                                 "why": "trace 的 DOI 与文件名 DOI 不一致且没有核实途径，本次不写入"})
                continue
            stats["doi-reattributed"] += 1
            rejected.append({"safe": safe, "doi": doi, "filename_doi": job_doi,
                             "verified_via": trace["doi_verified_via"],
                             "why": "PDF 正文题头 DOI 与文件名不同，按正文 DOI 归属（%s）"
                                    % (trace.get("doi_note_zh") or "")[:120]})
        slice_rows, _ = load_slice(safe, args.inputs)
        txt_p = os.path.join(TEXTS, safe + ".txt")
        main = open(txt_p, encoding="utf-8", errors="ignore").read() if os.path.exists(txt_p) else ""
        # The SI is where Wiley/RSC/ACS put the actual procedures. The SI-round
        # harvests its own copy into si_text/, while the corpus sidecar sometimes
        # carries pages the harvest missed, so a quote may legitimately come from
        # either - both count as source text, neither is checked against the other.
        si_parts = []
        for si_p in (os.path.join(WORK, "si_text", safe + ".txt"),
                     os.path.join(BASE, "_repo", "cof-smiles-cleaner", "papers", safe + ".txt")):
            if os.path.exists(si_p):
                si_parts.append(open(si_p, encoding="utf-8", errors="ignore").read())
        si = "\n".join(si_parts)
        hay = squash(main) + squash(si)
        hay_si = squash(si)

        for mat in trace.get("materials") or []:
            name = mat.get("material_name_in_paper") or "?"
            status = (mat.get("status") or "").upper()
            stats["status:" + status] += 1
            if status != "SYNTHESIZED":
                if mat.get("db_idx"):
                    rejected.append({"safe": safe, "material": name, "status": status,
                                     "db_idx": mat["db_idx"],
                                     "why": "not SYNTHESIZED -> nothing written"})
                    # this paper was already credited on those records: flag the
                    # provenance as unproven so the abstract-level DOI can be revoked
                    for i in mat["db_idx"]:
                        if i < len(data) and (data[i].get("paper_doi") or "").lower() == doi:
                            suspect.append({
                                "safe": safe, "doi": doi, "idx": i,
                                "cof_name": data[i].get("cof_name"), "status": status,
                                "paper_match": data[i].get("paper_match"),
                                "evidence_coverage": round(quote_coverage(
                                    mat.get("evidence_quote"), hay), 2),
                                "why_zh": mat.get("notes_zh"),
                                "quote": (mat.get("evidence_quote") or "")[:300]})
                continue
            q = squash(mat.get("evidence_quote"))
            cov = quote_coverage(mat.get("evidence_quote"), hay)
            if cov < 0.8:
                stats["evidence-fail"] += 1
                mat["evidence_coverage"] = round(cov, 2)
                rejected.append({"safe": safe, "material": name, "db_idx": mat.get("db_idx"),
                                 "why": "evidence_quote only %.0f%% verbatim in paper text" % (100 * cov)})
                continue
            src = "SI" if si and quote_coverage(mat.get("evidence_quote"), hay_si) >= 0.8 else "main"
            mat["evidence_coverage"] = round(cov, 2)
            mat["evidence_source"] = src
            cond = mat.get("conditions") or {}
            # a thin recipe does not disqualify the material - the missing keys are
            # left null and filled later from the SI
            if sum(1 for k in CKEY if cond.get(k)) < 2:
                stats["thin-conditions"] += 1

            idxs = [i for i in (mat.get("db_idx") or [])]
            if not idxs:
                stats["no-db-target"] += 1

            for i in idxs:
                row = slice_rows.get(i)
                if row is None:
                    stats["bad-index"] += 1
                    rejected.append({"safe": safe, "material": name, "db_idx": i,
                                     "why": "idx not in this paper's input slice"})
                    continue
                if i >= len(data) or squash(data[i].get("cof_name")) != squash(row.get("cof_name")):
                    stats["drifted"] += 1
                    rejected.append({"safe": safe, "material": name, "db_idx": i,
                                     "why": "record at idx changed since slicing (%s)" % row.get("cof_name")})
                    continue
                before = json.loads(json.dumps(data[i].get("synthesis_conditions") or {}))
                sc, touched, confl = merge_sc(before, cond, smi_map)
                real = [c for c in confl if c["kind"] == "real"]
                upgrade = (data[i].get("paper_doi") or "").lower() == doi and \
                          data[i].get("paper_match") != "synthesis-verified"
                entry_change = {"safe": safe, "doi": doi, "idx": i,
                                "cof_name": data[i].get("cof_name"),
                                "material_in_paper": name,
                                "keys": touched, "before": before, "after": sc,
                                "conflicts": confl,
                                "evidence": (mat.get("evidence_quote") or "")[:300],
                                "confidence": mat.get("confidence"),
                                "evidence_source": src,
                                "evidence_coverage": round(cov, 2),
                                "share_recipe_with": mat.get("share_recipe_with")}
                for c in confl:
                    conflicts.append({"safe": safe, "doi": doi, "idx": i,
                                      "cof_name": data[i].get("cof_name"), **c})
                # DOI provenance: only assert when the paper verifies synthesis
                existing_doi = data[i].get("paper_doi")
                if existing_doi and existing_doi.lower() != doi:
                    stats["hold-foreign-doi"] += 1
                    collide.append({"safe": safe, "doi": doi, "idx": i,
                                    "cof_name": data[i].get("cof_name"),
                                    "material_in_paper": name,
                                    "why_zh": "该条目已归属另一篇论文（%s），"
                                              "主归属与本论文的条件都不改写；本论文的制备按额外文献记入 "
                                              "paper_reports 供对比，待人工判断是同物不同文献还是同名不同物" % existing_doi,
                                    "their_doi": existing_doi,
                                    "match_how": mat.get("match_how"),
                                    "matched_names": mat.get("matched_names"),
                                    "evidence": (mat.get("evidence_quote") or "")[:200]})
                    add_report(data, i, doi, safe, jobs, mat, cond, real,
                               "additional-report", args.apply, reports, stats)
                    continue
                if not existing_doi:
                    if real:
                        stats["hold-conflict"] += 1
                        collide.append({"safe": safe, "doi": doi, "idx": i,
                                        "cof_name": data[i].get("cof_name"),
                                        "material_in_paper": name,
                                        "why_zh": "论文配方与库里不同（不同溶剂/温度/时间），"
                                                  "DOI 与条件都先不写，待人工判断是两种配方",
                                        "conflicts": real,
                                        "evidence": (mat.get("evidence_quote") or "")[:200]})
                        add_report(data, i, doi, safe, jobs, mat, cond, real,
                                   "recipe-conflict", args.apply, reports, stats)
                        continue
                    entry_change["set_doi"] = doi
                if upgrade:
                    entry_change["match_upgrade"] = "synthesis-verified"
                if args.apply:
                    if touched:
                        data[i]["synthesis_conditions"] = sc
                    if doi and not data[i].get("paper_doi"):
                        data[i]["paper_doi"] = doi
                        data[i]["paper_title"] = trace.get("paper_title_zh") or jobs.get(safe, {}).get("title")
                        data[i]["paper_match"] = "synthesis-verified"
                        data[i]["paper_source"] = "pdf"
                    elif upgrade:
                        data[i]["paper_match"] = "synthesis-verified"
                        data[i]["paper_evidence"] = (mat.get("evidence_quote") or "")[:300]
                        data[i]["paper_evidence_source"] = src
                changes.append(entry_change)
                stats["fill" if touched else "confirm"] += 1

            for nr in mat.get("new_records") or []:
                nc = nr.get("conditions") or cond
                lig = add_smiles([{"name": l.get("name"), "amount": l.get("amount") or "NA",
                                   "molar_ratio": l.get("molar_ratio") or "NA",
                                   "smiles": l.get("smiles")}
                                  for l in (nr.get("ligands") or cond.get("ligands") or [])], smi_map)
                row = {
                    "cof_name": nr.get("cof_name"),
                    "ligands": lig,
                    "synthesis_conditions": {
                        "solvents": add_smiles(nc.get("solvents") or [], smi_map),
                        "temperature": nc.get("temperature"),
                        "time": nc.get("time"),
                        "catalyst": (add_smiles([nc.get("catalyst")], smi_map)[0]
                                     if isinstance(nc.get("catalyst"), dict) else nc.get("catalyst")),
                        "method": nc.get("method")},
                    "pxrd_data": None,
                    "paper_doi": doi,
                    "paper_title": trace.get("paper_title_zh") or jobs.get(safe, {}).get("title"),
                    "paper_year": jobs.get(safe, {}).get("year"),
                    "paper_journal": jobs.get(safe, {}).get("journal"),
                    "paper_match": "synthesis-verified",
                    "paper_source": "pdf",
                }
                dup_all = [i for i, e in enumerate(data)
                           if squash(e.get("cof_name")) == squash(row["cof_name"])]
                dup = [i for i in dup_all
                       if ligands_compatible(data[i].get("ligands") or [], lig)]
                if dup_all and not dup:
                    stats["name_reused"] += 1
                    collide.append({"safe": safe, "doi": doi, "cof_name": row["cof_name"],
                                    "why_zh": "库里同名条目的单体完全不同（是另一种材料），"
                                              "本材料另立新条",
                                    "idxs": dup_all,
                                    "their_name": [data[i].get("cof_name") for i in dup_all],
                                    "their_ligands": [[x.get("name") for x in data[i].get("ligands") or []]
                                                      for i in dup_all],
                                    "paper_ligands": [l["name"] for l in lig]})
                if dup:
                    # the material is already in the DB, usually as one of the
                    # 1887 records with no paper at all -> credit it, do not duplicate
                    ours = [i for i in dup if (data[i].get("paper_doi") or "").lower() == doi]
                    if ours:
                        stats["already-credited"] += 1
                        continue
                    free = [i for i in dup if not data[i].get("paper_doi")]
                    pick = None
                    if len(free) == 1:
                        pick = free[0]
                    elif free:
                        def agrees(i):
                            sc = data[i].get("synthesis_conditions") or {}
                            t, pt = temp_c(sc.get("temperature")), temp_c(nc.get("temperature"))
                            return t is not None and pt is not None and abs(t - pt) <= 5
                        cand = [i for i in free if agrees(i)]
                        pick = cand[0] if len(cand) == 1 else None
                    if pick is None:
                        stats["name-collision"] += 1
                        collide.append({"safe": safe, "doi": doi, "cof_name": row["cof_name"],
                                        "idxs": dup, "free_idxs": free,
                                        "their_doi": [data[i].get("paper_doi") for i in dup],
                                        "their_temp": [((data[i].get("synthesis_conditions") or {})
                                                        .get("temperature") or {}).get("value") for i in dup],
                                        "their_time": [((data[i].get("synthesis_conditions") or {})
                                                        .get("time") or {}).get("value") for i in dup],
                                        "paper_temp": (nc.get("temperature") or {}).get("value"),
                                        "paper_time": (nc.get("time") or {}).get("value"),
                                        "paper_ligands": [l["name"] for l in lig],
                                        "their_ligands": [[x.get("name") for x in data[i].get("ligands") or []]
                                                          for i in dup]})
                        for i in dup:
                            add_report(data, i, doi, safe, jobs, mat, nc, [],
                                       "unresolved-collision", args.apply, reports, stats, monomers=lig)
                        continue
                    before = json.loads(json.dumps(data[pick].get("synthesis_conditions") or {}))
                    sc, touched, confl = merge_sc(before, row["synthesis_conditions"], smi_map)
                    real = [c for c in confl if c["kind"] == "real"]
                    for c in confl:
                        conflicts.append({"safe": safe, "doi": doi, "idx": pick,
                                          "cof_name": data[pick].get("cof_name"),
                                          "new_name": row["cof_name"], **c})
                    if real:
                        # same name, different experiment -> neither the DOI nor the
                        # recipe may be merged onto the unsourced record
                        stats["hold-conflict"] += 1
                        collide.append({"safe": safe, "doi": doi, "idx": pick,
                                        "cof_name": row["cof_name"],
                                        "why_zh": "论文配方与库里同名条目不同（很可能是第二种配方），"
                                                  "不合并、不新建；本论文的配方按额外文献记入 paper_reports 供对比，待人工决定",
                                        "conflicts": real,
                                        "paper_ligands": [l["name"] for l in lig],
                                        "evidence": (mat.get("evidence_quote") or "")[:200]})
                        add_report(data, pick, doi, safe, jobs, mat, nc, real,
                                   "recipe-conflict", args.apply, reports, stats, monomers=lig)
                        continue
                    changes.append({"safe": safe, "doi": doi, "idx": pick,
                                    "cof_name": data[pick].get("cof_name"),
                                    "material_in_paper": row["cof_name"],
                                    "type": "credit_existing",
                                    "keys": touched, "before": before, "after": sc,
                                    "conflicts": confl,
                                    "evidence": (mat.get("evidence_quote") or "")[:300],
                                    "evidence_source": src, "confidence": mat.get("confidence")})
                    if args.apply:
                        if touched:
                            data[pick]["synthesis_conditions"] = sc
                        data[pick]["paper_doi"] = doi
                        data[pick]["paper_title"] = row["paper_title"]
                        data[pick]["paper_match"] = "synthesis-verified"
                        data[pick]["paper_source"] = "pdf"
                    stats["credit-existing"] += 1
                    continue
                smi_key = lig_smi_key(lig)
                key = lig_key(lig)
                alias = mat.get("alias_candidates") or []
                # Only chemistry can stop a new record: two COFs whose monomer SMILES
                # are identical are the same material whatever they are called. A mere
                # abbreviation collision ('dhta' for both 2,3- and 2,5-DHTA) is not
                # evidence, so those become new records with the near-miss recorded.
                near_db = sorted(set(lig_smi_index.get(smi_key, []))) if smi_key else []
                if alias:
                    near_db = sorted(set(near_db) | set(c["idx"] for c in alias))
                near_new = made.get(smi_key, []) if smi_key else []
                if near_new:
                    stats["same-monomers"] += 1
                    collide.append({"safe": safe, "doi": doi, "cof_name": row["cof_name"],
                                    "why_zh": "本次运行里已建过同一单体组合（SMILES 相同），先不重复新建",
                                    "idxs": near_db,
                                    "their_name": [data[i].get("cof_name") for i in near_db],
                                    "their_doi": [data[i].get("paper_doi") for i in near_db],
                                    "already_new_in_run": near_new,
                                    "ligands": [l["name"] for l in lig]})
                    continue
                if near_db and not alias:
                    stats["same-monomers"] += 1
                    collide.append({"safe": safe, "doi": doi, "cof_name": row["cof_name"],
                                    "why_zh": "单体 SMILES 与库里已有条目完全一致，仅名称拼写不同，不新建；"
                                              "本论文的配方按额外文献记入这些条目的 paper_reports",
                                    "idxs": near_db,
                                    "their_name": [data[i].get("cof_name") for i in near_db],
                                    "their_doi": [data[i].get("paper_doi") for i in near_db],
                                    "already_new_in_run": near_new,
                                    "ligands": [l["name"] for l in lig]})
                    for i in near_db:
                        add_report(data, i, doi, safe, jobs, mat, row["synthesis_conditions"], [],
                                   "additional-report", args.apply, reports, stats, monomers=lig)
                    continue
                if near_db:
                    # the DB has the same building blocks under a different name /
                    # different provenance: the paper's material gets its own record
                    # and the near-misses are listed for a later manual merge.
                    row["alias_of_idx"] = near_db
                    stats["new-with-alias"] += 1
                made.setdefault(smi_key or key, []).append(row["cof_name"])
                if len(lig) == 0:
                    stats["new-record-no-ligand"] += 1
                    thin_new.append({"safe": safe, "doi": doi, "cof_name": row["cof_name"],
                                     "why": "no monomer named in the paper -> nothing to build a record from",
                                     "evidence": (mat.get("evidence_quote") or "")[:200]})
                    continue
                new_rows.append({"safe": safe, "material": name, "row": row,
                                 "evidence": (mat.get("evidence_quote") or "")[:300],
                                 "conditions_missing": [k for k in CKEY
                                                        if not row["synthesis_conditions"].get(k)],
                                 "why": nr.get("why")})
                stats["new-record"] += 1
                if args.apply:
                    data.append(row)

    print(json.dumps(dict(stats), indent=1, ensure_ascii=False))
    print("condition writes:", len(changes), " new records:", len(new_rows),
          " refused:", len(rejected))
    for c in changes[:200]:
        print("  idx %-5s %-28s %-18s %s" % (c["idx"], (c["cof_name"] or "")[:28],
                                             c["material_in_paper"][:18], c["keys"] or "confirm"))
    for n in new_rows[:200]:
        print("  NEW   %-28s %-18s missing=%s" % ((n["row"]["cof_name"] or "")[:28],
                                                  n["safe"][:18], n["conditions_missing"]))
    for r in rejected[:200]:
        print("  REFUSE %-28s %s" % ((r.get("material") or "")[:28], r["why"][:90]))
    tag = "queueA"
    if os.path.abspath(args.traces) != os.path.abspath(TRACES):
        tag = os.path.basename(os.path.abspath(args.traces))
    log = {"generated": time.strftime("%F %T"), "apply": args.apply,
           "stats": dict(stats), "changes": changes,
           "new_records": new_rows, "refused": rejected, "suspect_doi": suspect,
           "no_monomer": thin_new, "name_collisions": collide,
           "extra_reports": reports, "value_conflicts_kept_db": conflicts}
    print("extra literature reports attached:", len(reports),
          dict((k, v) for k, v in stats.items() if k.startswith("report-")))
    print("new records skipped (no monomer named):", len(thin_new),
          " names/monomers needing a decision:", len(collide),
          " condition conflicts where the DB value was kept:", len(conflicts))
    print("DOI provenance unproven (existing DOI credited to a paper that does not"
          " report the synthesis):", len(suspect))
    for s in suspect:
        print("  idx %-5s %-24s %s cov=%s" % (s["idx"], (s["cof_name"] or "")[:24],
                                              s["status"], s["evidence_coverage"]))
    if args.apply and args.revoke:
        for s in suspect:
            i = s["idx"]
            data[i]["paper_doi"] = None
            data[i]["paper_status"] = "rejected"
            data[i]["paper_source"] = None
            data[i]["paper_revoke_reason"] = s["why_zh"]
            data[i]["paper_revoke_quote"] = s["quote"]
    json.dump(log, open(os.path.join(WORK, "patch_log_%s_%s.json" %
                                     (tag, "apply" if args.apply else "dry")), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    if args.apply:
        bak = DB + ".bak_" + time.strftime("%Y%m%d_%H%M%S")
        shutil.copy2(DB, bak)
        json.dump(data, open(DB, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("backup ->", bak)
        print("WROTE", DB, "entries now", len(data))
    else:
        print("dry run only (pass --apply to write)")


if __name__ == "__main__":
    main()
