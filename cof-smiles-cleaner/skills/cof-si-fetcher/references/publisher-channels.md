# Publisher channels — what works without a login

Probed 2026-10-27 with `curl_cffi` (Chrome TLS fingerprint). Status codes are
from direct HTTP; a browser may behave differently.

## Open

### Elsevier — `ars.els-cdn.com` (no entitlement)
```
https://ars.els-cdn.com/content/image/1-s2.0-<PII>-mmc<n>.<ext>
```
- PII = Crossref `works/<doi>` → `message.alternative-id[]`, the entry starting with `S`.
- `<ext>` is **not always pdf**. Observed: `docx` 200 (17 MB), `pdf` 404 for the same article. Always probe `pdf, docx, zip, doc, xlsx, pptx` in that order.
- `<n>` runs 1..6; most articles only have `mmc1`.
- A 404 returns a small XML body (`text/xml`, ~189 B) — cheap to skip.
- `-main.pdf` returns 400; the article PDF is not served this way.

### Europe PMC — official supplementary zip
```
GET https://www.ebi.ac.uk/europepmc/webservices/rest/search
    ?query=DOI:"<doi>"&format=json&resultType=core
GET https://www.ebi.ac.uk/europepmc/webservices/rest/<PMCID>/supplementaryFiles
```
- Only for records with `hasSuppl == "Y"`. The second call returns a ZIP
  (`PK…`) of the publisher's own SI files.
- Covers OA papers from ACS, RSC, Wiley, Science, PNAS — this is the only way
  to reach those publishers without a browser (39 of 52 attempts succeeded).
- Failure shapes: `hasSuppl=Y` but the call returns `<?xml … errorBean>` (no
  file deposited); MDPI zips often contain only `-g00x.jpg` figures, which are
  filtered out.
- Batchable: `query=DOI:"a" OR DOI:"b" …` with `pageSize=100`.

### Nature — `10.1038`
```
https://www.nature.com/articles/<suffix>            # landing, 200
https://static-content.springer.com/esm/art%3A10.1038%2F<suffix>/MediaObjects/…
```
Scrape `static-content.springer.com/esm/…\.pdf` from the landing HTML. Several
MOESM parts per article is normal, and a part may be a `.docx`/`.xlsx`/`.zip`.

### Springer — `10.1007`
```
https://link.springer.com/article/<doi>             # 200, but intermittent 404 under rapid requests
https://media.springernature.com/original/springer-static/esm/art%3A<doi%2Fenc>/MediaObjects/<j>_<y>_<id>_MOESM1_ESM.<ext>
```
Use `data-track-action="view supplementary info"` anchors, or the direct
`media.springernature.com/original/...` regex. Pace ≥3 s between landing-page
requests or the 404s start.

### MDPI — `10.3390`
```
https://mdpi-res.com/d_attachment/<journal>/<journal>-<vol>-<art5>/article_deploy/<folder>-s00<n>.<ext>
```
- DOI `10.3390/nano12234111` = journal `nano` (folder `nanomaterials`), volume
  `12`, issue `23`, article `4111` → `nanomaterials-12-04111`. The article
  number is zero-padded to five digits in the folder name.
- Journal aliases: `nano → nanomaterials`, `polym → polymers`.
- `.zip` is the common format; `.pdf` is often absent even when `.zip` exists.
- **Do not** use `www.mdpi.com` — it returns an Akamai proof-of-work interstitial.

## Blocked (browser required)

| Prefix | Publisher | Observed |
|---|---|---|
| 10.1021 | ACS | `pubs.acs.org` 403 on `/doi/suppl/…/suppl_file/…` and on landing pages |
| 10.1002 | Wiley | `onlinelibrary.wiley.com` 403 on `action/downloadSupplement` (SI is free, Cloudflare is not) |
| 10.1039 | RSC | `pubs.rsc.org` 403; `rsc.org/suppdata/...` every path variant 404 |
| 10.1126 | Science | `science.org` 403 |
| 10.3390 | MDPI (www) | Akamai interstitial with a JS proof-of-work — leave alone |
| 10.26434 | ChemRxiv | `chemrxiv.org` and the `api-gateway` asset host both 403 |

Browser URL templates (wrap in EZproxy when entitlement matters):

```
Wiley SI    https://onlinelibrary.wiley.com/action/downloadSupplement?doi=<doi urlencoded>&file=<slug>-sup-0001-misc_information.pdf&download=true
            slug = DOI suffix with all non-alphanumerics removed, e.g. anie.202012435 → anie202012435
ACS suppl   https://pubs.acs.org/doi/suppl/<doi>        # page lists the suppl_file names
Science     https://www.science.org/doi/suppl/<doi>
RSC         https://pubs.rsc.org/en/content/articlelanding/<doi>   # ESI tab
EZproxy     https://ezproxy.lb.polyu.edu.hk/login?url=<raw url, NOT percent-encoded>
```

Wiley's `&download=true` makes Chrome save straight to `~/Downloads`. The
download event object has no callable `suggestedFilename`; poll the folder for
the newest file instead.

**What the browser actually hands back.** Wiley "SI.zip" files are usually not
archives — they are OOXML documents renamed: the zip lists
`word/document.xml`, `word/_rels/document.xml.rels`, `word/media/*.tiff`.
Treat any `_SI.zip` containing `word/document.xml` as a .docx and read
`document.xml`; a real archive (RSC `SI2.zip` full of `CONTCAR*` structure
files) has no text recipe at all. `工作_si_main/si_probe.py` does exactly this.

## Dead ends already tested

- RSC `www.rsc.org/suppdata/{yy}/{jj}/{suffix}/{suffix}{n}.pdf` — 404 for every
  combination and suffix spelling.
- Elsevier `1-s2.0-<PII>-main.pdf` — 400.
- ACS `cms/10.1021/.../asset/...` — 403.
- Crossref paging at high rate — 429; use OpenAlex with `mailto` for title
  searches instead.
