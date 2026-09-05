# Attribution confirmation — format, validation, apply

The weekly report is the only place the client corrects the model's guesses.
Each post's `pillar`, `hook_type` and `tone` start as inferences
(`attribution: inferred`, `## Attribution (inferred)`, `lifecycle: draft`,
`provenance.extracted ≤ 0.60`). Ticking a line in the promoted report atom is
what turns them into truth — the next `/ci-analyze` reads those ticks, writes
them into the raw notes, and `/wiki-ingest` supersedes the post atoms in place
as `lifecycle: verified`. Nothing else in the system flips attribution.

## Block grammar

`## Attribution To Confirm`, one line per unconfirmed post, newest first, then
a single ALL box. Written unticked by `ci-analyze`; the client ticks in
Obsidian.

```
- [ ] <content_id> | pillar=<Pillar Name> | hook=<hook_type> | tone=<tone> | "<hook line or title, ≤60 chars>"
- [ ] ALL
```

Rules for the generator:

- `<content_id>` is the raw note's `content_id` (`ig-…` / `yt-…`), never a
  path or a wikilink — the apply snippet matches on it.
- Values are the **current inferred values**, so a client who agrees only has
  to tick; a client who disagrees edits the value in place before ticking.
- `hook=` uses snake_case taxonomy values (`bold_claim`, not `bold claim` or
  `hooks/bold-claim`); `tone=` likewise; `pillar=` uses the pillar atom's
  title as written (`Mindset`), which may contain spaces.
- Quote the hook line so she recognises the post without opening it; strip
  newlines, keep it ≤60 chars.
- Include every post vault-wide with `attribution != confirmed`, not only this
  week's — the backlog is the point, and its age is a `## Flags` line.
- Cap the list at 25 lines; if more are pending, add a final line
  `- [ ] (+N older posts pending — tick ALL to confirm every inference)` and
  count the rest in `## Flags`.
- `- [ ] ALL` means "every currently pending post's inferred values are
  correct". A tick on ALL plus an edited individual line: the individual line
  wins for that post (it is applied first), ALL sweeps the remainder.

## Validation (mechanical, before any write)

| field | valid when | on failure |
|---|---|---|
| `content_id` | a raw note with that `content_id` exists | listed under `unknown_content_ids`, not applied |
| `pillar=` | equals a pillar atom title or stem under `<vault>/<slug>/pillars/`; if no pillar atoms exist yet, any distinct `pillar` already present in the raw layer | listed under `invalid`, not applied |
| `hook=` | in `cilib.HOOK_TYPES` (14 values, `hook-taxonomy.md`) | listed under `invalid`, not applied |
| `tone=` | in `cilib.TONES` (8 values, `tone-taxonomy.md`) | listed under `invalid`, not applied |

An omitted `key=` keeps the note's existing value. A rejected line leaves that
raw note completely untouched (still `inferred`) and appears verbatim in the
new report's `## Flags` with the offending value and the closed value set, so
the client can re-tick it correctly next week. Never coerce a near-miss
("Direct" → `direct`, "boldclaim" → `bold_claim`) — a silent coercion writes a
wrong attribution the client believes she authored.

## What applying changes

Frontmatter: `pillar`, `hook_type`, `tone` (only the keys given),
`attribution: confirmed`, `attribution_confirmed_at: <now>`. The frozen
`inferred_pillar` / `inferred_hook_type` / `inferred_tone` keys are **never**
touched — they preserve what the model originally guessed for accuracy review.

Body: the `## Attribution (inferred)` heading becomes `## Attribution`, and its
content is replaced with two `^[extracted]` paragraphs — the value line and a
"Confirmed by the client in the `<week>` weekly report." line. The old
`^[inferred]` reasoning paragraph is dropped on purpose: a confirmed section
may not carry inferred prose, and the frozen `inferred_*` keys already record
the original guess. This body change is intended — it is what makes
`/wiki-ingest` re-author the atom.

## APPLY SNIPPET

Run verbatim as `python3 -c "…"` with four arguments: `<vault> <slug>
<report_path> <week>`. It prints
`{confirmed, invalid, unknown_content_ids, all_box}`.

```python
import sys, json, pathlib
sys.path.insert(0, '${CLAUDE_PLUGIN_ROOT}/scripts')
import cilib
vault, slug, report, week = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
pill = {p.stem: (cilib.read_note(p)[0].get('title') or p.stem)
        for p in (pathlib.Path(vault) / slug / 'pillars').glob('*.md')}
valid_pillars = set(pill.values()) | set(pill)
rows = {r['content_id']: r for r in cilib.load_raw_posts(vault)}
if not valid_pillars:
    valid_pillars = {r.get('pillar') for r in rows.values() if r.get('pillar')}
block = cilib.get_section(pathlib.Path(report).read_text(encoding='utf-8'),
                          '## Attribution To Confirm') or ''
ticked = [l.strip() for l in block.splitlines() if l.strip().lower().startswith('- [x]')]
all_box = any(l[5:].strip().upper().startswith('ALL') for l in ticked)
applied, invalid, missing = [], [], []
for line in ticked:
    body = line[5:].strip()
    if body.upper().startswith('ALL'):
        continue
    parts = [p.strip() for p in body.split('|')]
    cid = parts[0]
    kv = {k.strip(): v.strip().strip('\"')
          for k, v in (p.split('=', 1) for p in parts[1:] if '=' in p)}
    fm = rows.get(cid)
    if fm is None:
        missing.append(cid); continue
    bad = [f'{k}={v}' for k, v, ok in (
        ('pillar', kv.get('pillar', fm.get('pillar')),
         kv.get('pillar', fm.get('pillar')) in valid_pillars),
        ('hook', kv.get('hook', fm.get('hook_type')),
         kv.get('hook', fm.get('hook_type')) in cilib.HOOK_TYPES),
        ('tone', kv.get('tone', fm.get('tone')),
         kv.get('tone', fm.get('tone')) in cilib.TONES)) if not ok]
    if bad:
        invalid.append({'content_id': cid, 'bad': bad}); continue
    applied.append((cid, kv))
if all_box:
    done = [a[0] for a in applied]
    for cid, fm in rows.items():
        if (fm.get('attribution') or 'inferred') != 'confirmed' and cid not in done:
            applied.append((cid, {}))
now = cilib.now_iso()
written = []
for cid, kv in applied:
    fm, body = cilib.read_note(rows[cid]['_path'])
    fm['pillar'] = kv.get('pillar', fm.get('pillar'))
    fm['hook_type'] = kv.get('hook', fm.get('hook_type'))
    fm['tone'] = kv.get('tone', fm.get('tone'))
    fm['attribution'] = 'confirmed'
    fm['attribution_confirmed_at'] = now
    line = (f\"pillar: {fm['pillar']} · hook_type: {fm['hook_type']} · \"
            f\"tone: {fm['tone']} · cta_type: {fm.get('cta_type')} ^[extracted]\")
    body = body.replace('## Attribution (inferred)', '## Attribution', 1)
    body = cilib.replace_section(body, '## Attribution',
        line + f\"\\n\\nConfirmed by the client in the {week} weekly report. ^[extracted]\")
    cilib.write_note(rows[cid]['_path'], fm, body)
    written.append(cid)
cilib.jprint({'confirmed': written, 'invalid': invalid,
              'unknown_content_ids': missing, 'all_box': all_box})
```

Escaping note: inside `python3 -c "…"` the double quotes shown above are
already escaped; keep every string literal in the snippet single-quoted except
the three f-strings, which need the escaped form as written. After the snippet
succeeds, always run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/validate_raw.py
--vault <vault>` — a violation means a confirmation damaged a raw note and the
run must stop before writing this week's notes.

## Where ticks may live

Prefer the promoted atom `<vault>/<slug>/reports/<week>-weekly.md`. If the
previous week's report was never atomized, the client may have ticked the raw
note `<vault>/_raw/analysis/<week>-report.md` instead; read that as a fallback
and say so in the summary, because those ticks are lost the next time the raw
note is rewritten. Never read both for the same week — the atom wins.
