# 14 — Severity-tuning for crowding avoidance

Module 13 gave `profile` two booleans: all-or-nothing per dimension. This
module makes one of them, `avoid_crowding`, a dial instead of a switch --
and deliberately leaves the other one, `need_accessibility`, exactly as it
was.

## Why only one of the two gets a dial

`need_accessibility` is about a real physical barrier -- stairs, no
wheelchair access. That's a wall, not a preference (see notes/11's "wall
vs. preference" distinction). Nobody can say "avoid stairs 30% of the
time" and have that mean anything -- either the route is passable or it
isn't. So that flag stays a hard boolean on purpose.

Crowding is different. It's a real preference with a real range: "I'd
rather not be in a crowd" and "I absolutely cannot handle a crowd right
now" are both legitimate and call for different amounts of detour-tolerance.
That's exactly what a severity in `[0, 1]` is for.

## The change, and why it's small

`avoid_crowding` now accepts either `True`/`False` (unchanged) or a float in
`[0, 1]`. In `compose_edge_weight()`:

```python
severity = profile.get("avoid_crowding", 0)
sensory_penalty = 0
if severity:
    sensory_penalty = (sensory_weight(attrs, crowding) - base) * severity
```

`True` still works with zero special-casing, because `bool(True) == 1` in
Python -- severity 1 *is* the old full-strength behavior. I wrote a test
asserting `avoid_crowding: True` and `avoid_crowding: 1` give the identical
result, specifically so nobody's existing profile dict silently changes
behavior just because severity now exists.

`apply_profile_weights()` in `pathfinding.py` didn't need to change its
`want_crowding = bool(profile.get("avoid_crowding"))` line at all --
`bool(0.5)` is `True`, `bool(0)` is `False`, so "is this dimension active"
still comes out right for any severity value, boolean or float.

## Testing it properly, not just "lower number -> lower cost"

A test like "0.9 severity costs more than 0.2 severity" would pass even if
the formula were wrong in some other way (e.g. squared instead of linear).
So one test hand-checks the exact number: severity 0.5 on a crowding penalty
of 200 must give exactly `base + 100`, not just "something less than 200".

## What this does *not* do

- Still only two dimensions. `need_accessibility` stays boolean; if a third
  dimension is ever added, each one decides for itself whether it's a hard
  constraint or a tunable preference -- this isn't a generic "everything
  gets a severity" change.
- No UI/API surface for picking a severity yet -- this is just the
  computation layer being ready for one.
