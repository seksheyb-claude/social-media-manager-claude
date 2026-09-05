# Document hazards

Applies to `_raw/documents/` (client-supplied files via `/wiki-extract`:
brand guides, offer sheets, bios). Each yields `document` atoms and may extend
the `voice-guide` or `account` atoms. Typical hazards: zero headings, inverted
slide order, decks concatenating several documents, marketing superlatives
stated as facts (mark `^[ambiguous]`). Never extract prices as the client's
commercial terms unless the document is explicitly an offer sheet.
