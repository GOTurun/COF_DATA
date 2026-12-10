# SAGE DOI and download rules

- Construct PDF links as `https://journals.sagepub.com/doi/pdf/<doi>?download=true`.
- If the supplied URL already has query parameters, append `&download=true` instead of a second `?`.
- Preserve the publisher DOI exactly. `.042` is not `.42`, and `.004` is not `.4`.
- Do not pad ordinary suffixes: `.1`, `.3`, and `.14` remain unchanged when they are the official DOI forms.
- Preserve punctuation in research-number identifiers, such as `jmr.16.0260`; a punctuation-free variant is a different identifier.
- Verify unusual or migrated identifiers on the official SAGE article page. Do not guess variants in bulk.
- Prefer issue year when collecting complete printed issues unless the user explicitly requests online-publication year.
- Exclude covers, annual indexes, front matter, and records assigned to another issue/year when the scope is substantive articles.
- A `/doi/full/<doi>?download=true` URL usually opens HTML; use `/doi/pdf/<doi>?download=true` for a direct PDF response.
- A valid link does not grant access. Use only the user's existing legal subscription, institutional access, or open access.
