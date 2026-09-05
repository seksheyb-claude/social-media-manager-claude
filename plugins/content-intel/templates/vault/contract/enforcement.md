# Contract enforcement

Per write: category valid and folder matches; every required field present;
provenance keys valid and summing to 1.00; `base_confidence` in [0,1];
lifecycle/tier/decay enums valid; edge types and target shapes valid; one H1
equal to title; no `###`; sources clean (no URLs, no wikilinks, no absolute
paths); floors met per category; `## Attribution (inferred)` implies draft
lifecycle, extracted ≤ 0.60 and `^[inferred]` paragraphs; decaying categories
carry `valid_as_of` and `decay`.

The compiled `_state/contract.json` (from `contract.manifest.template.json`)
can additionally require specific sections for one category beyond its floor
via `category_extras.<category>.required_sections` — e.g. `document` also
requires `## Scope Boundary` (see `atoms.md`'s `document` entry) even though
it isn't part of that category's floor. Treat any section named there the
same as a floor section: its absence fails the per-write check above.

Per batch: every edge target resolves (vault ∪ batch); no two atoms resolve to
one path; identity collisions on account, pillar, hook, tone and persona fail
the batch; decayed atoms past their window must be disputed. A checker that
checked zero files or zero edges has not passed.

Post-promotion: content-intel's `reconcile.py` compares every post/story/
snapshot atom's machine frontmatter with its raw note; any mismatch is logged
under "Flagged Contradictions" in `hot.md` and the atom is re-authored from the
raw note in the next batch. Atoms are never hand-edited to fix numbers.

Hub rule: every post atom edges `exemplifies` to its pillar atom, and the pillar
atom lists it under `## Posts` (the attachment pass enforces this).
