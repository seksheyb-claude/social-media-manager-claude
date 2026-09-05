# Tone taxonomy (closed, 8 values)

`tone` names the dominant register of the spoken/written content. Pick one;
note a secondary in `## Attribution (inferred)` prose if strong.

| value | markers |
|---|---|
| playful | jokes, emoji-like phrasing, exaggeration, light self-mockery |
| direct | short imperative sentences, "do this", no hedging |
| educational | explains a mechanism, defines terms, step order, "because" |
| storytelling | scenes, characters, past tense, a turn |
| inspirational | aspiration, "you can", reframes, uplift |
| provocative | challenges, mild confrontation, "unpopular opinion" |
| conversational | asides, "honestly", questions to the viewer, filler kept |
| authoritative | credentials, data, declarative, few questions |

## Decision rules

Count markers across the transcript (or caption). The value with the most
markers wins; ties break toward the hook's register. `tone_confidence`: 0.9
when the winner has ≥2× the runner-up's markers on a transcript; 0.7 on a
caption or a close call; 0.5 on title-only or a low-confidence transcript.
