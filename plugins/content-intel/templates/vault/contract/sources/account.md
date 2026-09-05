# Account snapshot rules

Applies to `_raw/account/`. Each raw note is one weekly snapshot for one
platform and yields one `snapshot` atom (`snapshots/<YYYY-MM-DD>-<platform>.md`).
The first snapshot for a platform also creates or extends the `account` atom
(`accounts/<handle>-overview.md`, identity category: never two atoms for one
handle).

- Copy the machine frontmatter block unchanged (followers, reach, views,
  accounts_engaged, net_follows, profile_links_taps, demographics summaries,
  online peak hours/days, derived rates).
- `## Summary`: follower count and week-over-week change, `^[extracted]`.
- `## Audience` : demographics as the raw note's table, verbatim.
- `## Best Times`: online-followers peak hours and days, verbatim table.
- `valid_as_of` = snapshot date; `decay: fast`.
- Edge `derived_from` → the account atom. The account atom's `## Snapshots`
  section lists snapshots newest first; its `## Profile` holds bio, links,
  positioning and the client brief (from `_raw/analysis/*-client-brief.md`).
