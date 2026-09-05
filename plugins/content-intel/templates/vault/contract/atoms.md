# Atom rules by category

Floors are AND of OR-groups; an atom below its floor is a fragment (log it,
don't write it). Standard sections are the only headings expected; anything
else is a heading deviation.

## post
Floor: `## Summary` AND `## Performance` AND (`## Transcript` OR `## Caption`).
Standard: `## Summary`, `## Profile`, `## Performance`, `## Caption`,
`## Transcript`, `## Audience Signals`, `## Attribution (inferred)` /
`## Attribution`, `## See Also`, `## Open Questions`.

## story
Floor: `## Summary` AND `## Performance`. Standard: `## Summary`, `## Profile`,
`## Performance`, `## Caption`, `## Attribution (inferred)` / `## Attribution`.

## snapshot
Floor: `## Summary`. Standard: `## Summary`, `## Audience`, `## Best Times`,
`## Performance`. Requires `valid_as_of`, `decay: fast`.

## account
Floor: `## Summary` AND `## Profile`. Standard: `## Summary`, `## Profile`,
`## Goals`, `## Snapshots`, `## Open Questions`. Identity category. One atom
per handle at `accounts/<handle>-overview.md`.

## pillar
Floor: `## Summary` AND `## Definition` AND `## Exemplars`. Standard:
`## Summary`, `## Definition`, `## Audience Job`, `## Exemplars`, `## Posts`,
`## Performance`, `## Open Questions`. Identity category; hub for posts
(`## Posts` lists every post atom that `exemplifies` it, one `[[…]]` per line).
Pillars are derived from what the client actually posts, never imposed.

## hook
Floor: `## Summary` AND `## Definition` AND `## Exemplars`. Standard:
`## Summary`, `## Definition`, `## Pattern`, `## Exemplars`, `## Performance`.
Identity category; stems are exactly the 14 taxonomy values: question,
contrarian, bold-claim, story-open, how-to, listicle, curiosity-gap,
pain-point, social-proof, direct-address, demonstration, humor, news-trend,
other.

## tone
Floor: `## Summary` AND `## Definition` AND `## Exemplars`. Standard:
`## Summary`, `## Definition`, `## Markers`, `## Exemplars`, `## Performance`.
Identity category; stems are exactly the 8 taxonomy values: playful, direct,
educational, storytelling, inspirational, provocative, conversational,
authoritative.

## persona
Floor: `## Summary` AND `## Signals`. Standard: `## Summary`, `## Signals`,
`## Wants`, `## Objections`, `## Language`, `## Content They Engage With`.
Identity category. Built from comment themes and demographics; never a named
individual.

## audience-insight
Floor: `## Summary` AND `## Evidence`. Standard: `## Summary`, `## Evidence`,
`## Counter-Evidence`, `## Open Questions`. Durable claims (no decay).

## insight
Floor: `## Summary` AND `## Evidence`. Standard: `## Summary`, `## Finding`,
`## Evidence`, `## Caveats`. Dated analytical finding, e.g. "Carousels earn
2.1× the comment rate of Reels (Aug 2026)". `valid_as_of`, `decay: fast`.

## recommendation
Floor: `## Summary` AND `## Evidence` AND `## Next Step`. Standard:
`## Summary`, `## Evidence`, `## Expected Result`, `## Next Step`, `## Status`.
`valid_as_of`, `decay: fast`. `## Status` holds one word: proposed, accepted,
rejected, testing, validated.

## brief
Floor: `## Summary` AND `## Hook Angle` AND `## Why Now`. Standard:
`## Summary`, `## Hook Angle`, `## Format And Timing`, `## CTA`, `## Why Now`,
`## Status`. `valid_as_of`, `decay: fast`. A brief is not approval to post.

## report
Floor: `## Summary` AND `## Attribution To Confirm`. Standard: `## Summary`,
`## What Happened`, `## Hook Analysis`, `## Drill-Ins`, `## Pillar Mix`,
`## Attribution To Confirm`, `## Manual Entry`, `## Flags`, `## Actions`.
`valid_as_of`, `decay: fast`.

## baseline
Floor: `## Summary` AND `## Medians`. Standard: `## Summary`, `## Method`,
`## Medians`, `## History`. Frozen per version; a new baseline is a new atom
that `supersedes` the previous one.

## voice-guide
Floor: `## Summary` AND `## Tone`. Standard: `## Summary`, `## Tone`,
`## Rhythm`, `## Vocabulary`, `## Never Says`, `## Reference Captions`.

## document
Floor: `## Summary`. Standard: `## Summary`, `## Key Points`, `## Scope
Boundary` (what the document does not cover), `## Open Questions`. Note:
`## Scope Boundary` is additionally required by the compiled contract
(`category_extras.document.required_sections`, see `enforcement.md`) even
though it sits above this category's bare floor.
