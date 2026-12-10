# -*- coding: utf-8 -*-
"""Audit the labels that cof_new_label_discover DROPPED as 'already in DB', and
for each, check the paper body/SI to decide: same material (drop correct) vs a
NAME COLLISION (different maker -> the DB row may be wrong or the paper is a
better candidate). Prints the reason distribution."""
import json, re, glob, os, collections

DB = "数据文件/cof_data_smiles_dois.json"
HARVEST = "数据文件/_cof_harvest.jsonl"
NORM = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").lower())
LABEL = r"[A-Za-z0-9][A-Za-z0-9\.\-\(\)·]{2,28}?\s*-?\s*COFs?\b|COF\s*[-–]?\s*\d[A-Za-z0-9\-]*"
PATS = [re.compile(r"(?:synthes(?:is|is|ized)|prepar(?:ation|e|ed)|fabricat\w+|construction of|grown)\s+(?:of\s+)?(?:a\s+|the\s+)?(?:novel\s+)?(%s)" % LABEL, re.I),
        re.compile(r"(%s)\s+(?:was|were)\s+(?:synthesized|prepared|fabricated|obtained|developed|designed|first)" % LABEL, re.I),
        re.compile(r"(?:we|herein|here)?\s+(?:report|develop|design|construct|present)\s+(?:a\s+)?(?:novel\s+)?(?:new\s+)?(%s)" % LABEL, re.I),
        re.compile(r"(?:a|the)\s+novel\s+(?:2D|3D|2d|3d)?\s*(%s)" % LABEL, re.I)]
JUNK = re.compile(r"^(?:the|a|an|of|and|or|novel|two|new|2d|3d)\b", re.I)
SHAPE = re.compile(r"^(?:[A-Za-z0-9][A-Za-z0-9\.\(\)]{1,24}-?COFs?|COF[-–]?\d[A-Za-z0-9\-]*)$", re.I)
VERB = re.compile(r"synthesi[sz]|prepar|fabricat|condens|polymeriz|assembl|grown", re.I)


def slug(d): return d.replace("/", "_").replace(":","")
def texts(doi):
    s = slug(doi); out=[]
    for pat in ("text_body","text_si"):
        for f in glob.glob(os.path.join("工作_si_main",pat,"%s__*"%s)):
            out.append(open(f,encoding="utf-8",errors="replace").read())
    for f in glob.glob(os.path.join("_repo/cof-smiles-cleaner/paper_text","**","%s__*"%s),recursive=True):
        out.append(open(f,encoding="utf-8",errors="replace").read())
    return " ".join(out)

def main():
    rows = json.load(open(DB, encoding="utf-8"))
    by = collections.defaultdict(list)
    for i, r in enumerate(rows):
        nm = (r.get("cof_name") or "").split(" (")[0].strip()
        if nm: by[NORM(nm)].append(i)
    dropped = []
    for line in open(HARVEST, encoding="utf-8"):
        line=line.strip()
        if not line: continue
        rec=json.loads(line); doi=rec.get("doi") or ""
        hay=(rec.get("title") or "")+" || "+(rec.get("abstract") or "")
        for P in PATS:
            for m in P.finditer(hay):
                nm=(m.group(1) or "").strip(" -().·")
                if len(nm)<5 or JUNK.match(nm) or re.search(r"\s",nm) or not SHAPE.match(nm):
                    continue
                n=NORM(nm)
                if n in by:
                    idxs=by[n]
                    dropped.append({"label":nm,"norm":n,"doi":doi,"db_idxs":idxs[:4],
                                    "db_names":[rows[i].get("cof_name") for i in idxs[:4]],
                                    "db_dois":[rows[i].get("paper_doi") for i in idxs[:4]]})
    # dedup by (label,doi)
    seen=set(); uniq=[]
    for x in dropped:
        k=(x["label"],x["doi"])
        if k in seen: continue
        seen.add(k); uniq.append(x)
    same_name_multi=sum(1 for x in uniq if len(x["db_idxs"])>1)
    db_has_doi=sum(1 for x in uniq if any(x["db_dois"]))
    print("dropped-as-duplicate (unique label,doi):", len(uniq))
    print("  DB name maps to >1 row:", same_name_multi)
    print("  at least one matching DB row already has a DOI:", db_has_doi)
    # for a sample that are ON DISK, check if the body's synthesis context matches
    checked=0; collide=[]; same=[]
    for x in uniq:
        if checked>=40: break
        t=texts(x["doi"])
        if not t: continue
        # find sentences naming the label with a verb
        hit=any(VERB.search(s) and x["label"] in s for s in re.split(r"(?<=[.。])\s+", t))
        if hit:
            checked+=1
            collide.append(x) if False else None
            # crude collision signal: label appears but with monomers different from DB row ligands
            dbr=rows[x["db_idxs"][0]] if x["db_idxs"] else {}
            dbli=[ (l.get('name') or '') for l in (dbr.get('ligands') or []) if isinstance(l,dict)]
            mono_in_text=[l for l in dbli if l and l.split(' (')[-1].split(')')[0][:8].replace('(','') in t or (l and NORM(l.split('(')[0]) and NORM(l.split('(')[0])[:8] in NORM(t))]
            verdict = "same" if mono_in_text else "possible-collision"
            (same if verdict=="same" else collide).append({**x,"db_ligand_hit":bool(mono_in_text)})
    print("  sampled on-disk with label-in-verb sentence:", len(collide)+len(same))
    print("  -> DB ligand tokens appear in body (same material):", len(same))
    print("  -> DB ligand tokens ABSENT (possible name-collision / different maker):", len(collide))
    print("\nsample possible-collisions (need body/SI human-level check):")
    for c in collide[:15]:
        print("  %-16s doi=%s | DB rows %s -> %s" % (c["label"], c["doi"][:26], c["db_idxs"], c["db_names"]))
    json.dump({"dropped_total":len(uniq),"sampled":len(collide)+len(same),
               "same":same,"possible_collision":collide},
              open("数据文件/_dropped_audit.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
    print("wrote 数据文件/_dropped_audit.json")

if __name__=="__main__":
    main()
