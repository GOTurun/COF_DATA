---
name: sage-journal-downloader
description: Audit, download, validate, and organize legally accessible journal PDFs from SAGE Journals using exact DOI-based download URLs and a signed-in Windows Chrome session. Use when Codex must collect a SAGE journal by year or issue, construct or correct `/doi/pdf/{doi}?download=true` links, resume an interrupted batch, reconcile downloaded PDFs with metadata, or verify collection completeness without bypassing access controls.
---

# SAGE Journal Downloader

Use this workflow for authorized SAGE journal collections. Never bypass a paywall, CAPTCHA, security interstitial, or institutional access control.

## Workflow

1. Establish scope: journal, year range, article types, destination, and whether issue year or online-publication year controls.
2. Build an authoritative metadata table before downloading. Include year, volume, issue, title, DOI, article URL, download URL, and status.
3. Read `references/sage-download-rules.md` before constructing or correcting links.
4. Preserve every DOI character exactly. Do not remove leading zeros or guess alternative identifiers in bulk.
5. Audit existing year folders and exclude semantic duplicates. Treat a valid archived PDF as complete only when its first five bytes are `%PDF-`.
6. Test one missing article in the user's signed-in Chrome session. If the direct URL redirects to a full-text page and no PDF appears, ask the user to restore SAGE or institutional access before continuing.
7. Release any Chrome-plugin-controlled tab before address-bar automation. Controlled tabs can return `ERR_BLOCKED_BY_CLIENT` for SAGE PDF responses.
8. On Windows, run `scripts/chrome_addressbar_download.ps1` with a plain-text file containing one download URL per line. Use small batches first.
9. Snapshot the Downloads folder before each navigation. Count success only when a new, complete PDF appears. Large PDFs may finish after the nominal timeout; check for `.crdownload` files before retrying.
10. Move validated PDFs into their year folders without overwriting. Record failed, excluded, duplicate, and unavailable records explicitly.
11. Regenerate missing-link lists from the authoritative metadata after every archive batch.

## Address-bar automation

Run only while exactly one Google Chrome window is open. Multiple tabs in that window are acceptable.

```powershell
& scripts\chrome_addressbar_download.ps1 `
  -LinksFile C:\path\missing_download_links.txt `
  -Indices 0,1,2 `
  -DownloadsDir "$env:USERPROFILE\Downloads" `
  -TimeoutSeconds 60 `
  -InterItemDelaySeconds 8
```

The script activates Chrome, pastes the URL, copies the address bar back, and compares it with the expected URL before pressing Enter. It restores the user's clipboard when finished.

## Failure handling

- If address-bar verification copies webpage text, stop or wait: focus is not in the address bar, often because a SAGE/Cloudflare verification page is active.
- If Cloudflare shows an automatic verification page, wait for completion and retry a single item. If it presents a CAPTCHA, hand control to the user.
- If Chrome reaches `/doi/full/...` instead of downloading, treat the session as unauthenticated or unauthorized until proven otherwise.
- If a slow PDF appears after timeout, archive it once and do not re-download it.
- Never infer success from a browser automation timeout or `ERR_BLOCKED_BY_CLIENT`; verify the filesystem.

## Collection rules

- Use one row per actual archived PDF in the final catalog.
- Keep relative local paths for portability.
- Do not delete or overwrite differing files until semantic duplication is established.
- Preserve covers, editorials, errata, indexes, and supplements only when the user includes them in scope.
