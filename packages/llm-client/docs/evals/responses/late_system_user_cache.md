# Compare late system and user turns by prefix reuse

[`late_system_user_cache`](README.md) · [Measured results](../results/2026-12-31-hy41-flash-placement.md#late-role-comparison)

Can two requests share a rendered prefix when a late text turn switches
between `user` and `system`? This complements the
[label visibility test](../late_system.md).

## Method

Each pair begins with a fresh short user and assistant exchange. The
next message holds a hidden record label followed by 1,400 filler words.
Putting the filler **after** the tested role makes a different role token
near the beginning measurable. A final user message requests the label
alone. Every response must supply its own correct label without calls.
The probe requests `reasoning.effort=none`.

First repeat an identical late user message. Then use a fresh pair to
change its label while preserving the role. Finally run two independent
pairs in which only the role changes, from user to system and vice versa.

## Decision

Apply the [same cold, hit and miss thresholds](search_hoist_cache.md#decision).
The identical control must hit and the edited label must miss. Hits also
require the same total input length. A hit in both role directions is
`supported` for shared rendering. Two misses give `not_observed`.
Asymmetric results, unusable counters or failed controls are inconclusive.

The test cannot establish instruction authority or identify which role
the server selected. For Basalt, compare the
[versioned role conversion code](../../RESEARCH.md#basalt-prompt-placement).
