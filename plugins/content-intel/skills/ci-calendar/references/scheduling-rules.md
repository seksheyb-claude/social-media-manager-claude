# Scheduling rules

Pure arithmetic/allocation rules for turning `pillars`/`hooks`/`tones`/
`insight`/`recommendation` atoms plus `online_peak_hours`/`online_peak_days`
into a slot list. No model judgment substitutes for these rules — they decide
*how many* slots, *which* pillar/format/hook/tone per slot, and *what hour*;
the model's job is filling in the concrete Hook Angle line and the Why Now
citations per slot, never re-deciding the count or the rotation order.

## 1. Slot count

```
weeks   = days / 7                      (days = --days, else calendar.days from config)
slots   = round(weeks * posts_per_week) (posts_per_week from content-intel.config.yaml calendar.posts_per_week)
```

Minimum 1 slot even if the arithmetic rounds to 0 (a `--days 3` run with
`posts_per_week: 4` still gets one slot). Never silently inflate the count
past what the rounded value gives — if the client wants more, that is a
`posts_per_week` config change, not something this skill decides per run.

## 2. Platform split

Default split is proportional to how many raw posts of each platform exist in
`rollup.json` over the trailing 60 days (`instagram` vs `youtube` counts,
excluding stories). If one platform has zero posts in that window, give it
zero slots — do not invent a platform the client isn't active on. Round to
the nearest whole slot; give any remainder slot to the platform with more
posts. A workspace with only one active platform gets 100% of slots there.

## 3. Pillar rotation

Read every `pillar` atom (via qmd or direct file read). Build the rotation
order once per run:

1. Sort pillars by their `## Performance` engagement_index descending (best
   first) — read the number straight out of the atom table, never
   recompute it.
2. Walk the sorted list round-robin across slots (slot 1 → pillar[0], slot 2
   → pillar[1], … wrapping back to pillar[0] after the last one) so every
   pillar gets covered before any repeats, and the strongest pillar still
   gets the earliest slot in each lap.
3. Exception — a `recommendation` atom with `## Status: proposed` or
   `testing` that names a specific pillar shift (e.g. "post more in the
   Systems pillar") pulls one extra slot for that pillar, inserted right
   after its normal round-robin slot, up to a cap of +1 extra slot per
   pillar per run. This is the only way the round-robin order bends; it
   always cites the recommendation atom in that slot's Why Now.

## 4. Format mix

Within each pillar's slot, pick the format using the trailing-60-day format
mix from `rollup.json`, biased toward whichever `format_class` currently has
the higher `engagement_index` for that pillar (read off the `pillar` atom's
`## Performance` table if it breaks out by format, else the `insight` atoms
for a format×engagement finding, else the account-wide baseline in
`_analytics/baseline.json`). Concretely:

- If an `insight` or `recommendation` atom explicitly names a format for this
  pillar/topic (e.g. "carousels earn 2.1× the comment rate"), use that
  format and cite the atom.
- Else alternate `short_video` (reel/short) and `static` (image/carousel)
  slot-to-slot within the same pillar, short_video first, so a pillar never
  gets two static-only laps in a row with no video.
- `story` format is never scheduled as its own brief slot (stories are
  ephemeral, no advance brief needed) — skip it in this rotation entirely.
- Never repeat the exact same format+hook_type combination for the same
  pillar within one calendar run — vary at least one of the two across a
  pillar's repeated slots.

## 5. Hook + tone assignment

- Hook: pick the `hook_type` with the best `## Performance` median for the
  chosen format_class among hooks the client has actually used (never a
  hook with zero exemplar posts) — read straight from the `hook` atom.
  If two hooks tie within 5%, alternate between them across the run's slots
  for that pillar rather than always picking the same one.
- Tone: pick the client's dominant tone for that pillar (most exemplar posts
  in `## Exemplars`), unless an `insight` atom shows a different tone
  outperforming for this pillar/format, in which case use that tone and
  cite the insight.

## 6. Timing (day + local hour)

- Read the latest `_raw/account/<date>-<platform>.md` snapshot's
  `online_peak_hours` (list of local hours, most-active first) and
  `online_peak_days` (list of weekday names, most-active first) for the
  slot's platform.
- Assign days for a platform's N slots by walking `online_peak_days` in
  order, wrapping around, spreading slots across distinct days first before
  ever doubling up a day within the run.
- Assign the local hour from `online_peak_hours[0]` (the single best hour)
  for every slot on that platform, unless two slots land on the same
  calendar date, in which case the second slot uses
  `online_peak_hours[1]` (falls back to `[0]` if the list has only one
  entry) so two same-day slots aren't scheduled at the identical hour.
- If no account snapshot exists yet (`_raw/account/` empty), fall back to
  platform-generic defaults — Instagram 11:00 and 19:00 local, YouTube 17:00
  local — and say so explicitly in the calendar note's summary and in each
  affected slot's Why Now ("no account snapshot yet; using a generic
  posting-time default, not audience data").
- Convert everything to `content-intel.config.yaml timezone`; never mix
  timezones across slots in one note.

## 7. Recency check (don't repeat a topic)

Before finalizing a slot's specific topic/angle, confirm via qmd (or a
direct scan of `<slug>/posts/*.md` filenames/titles when qmd is unavailable)
that a post in the same pillar with a materially similar hook_line/topic
hasn't run in the last 14 days. If it has, either pick a different topic
angle within the pillar or, if repeating now is deliberate (e.g. the earlier
post underperformed and this is a retry with a different hook), say so in
plain language in that slot's Why Now rather than silently repeating.

## 8. CTA

Default CTA per pillar = the `cta_type` most used on that pillar's
best-performing exemplar posts (read off `## Exemplars`/`## Performance`).
Only deviate when a `recommendation` atom proposes a specific CTA test for
this pillar, and then cite it.
