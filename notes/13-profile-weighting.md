# 13 — Composing physical and sensory weights with a profile

Since module 11, `accessibility_weight()` (physical barriers) and
`sensory_weight()` (crowding) have lived side by side, deliberately never
touching each other. This module is where they finally get combined --
through an explicit `profile`, not by quietly blending into one opaque
number.

## The bug this whole module exists to prevent

The tempting shortcut is `accessibility_weight(attrs) +
sensory_weight(attrs, crowding)`. That's wrong: both functions already
start from `base = attrs.get("length", 1)` and add their own penalty on
top. Adding the two full results together counts the edge's real length
**twice**. The fix is mechanical once you see it -- pull out each
function's penalty alone (`full_weight - base`), add the base back in
exactly once at the end:

```
total = base + acc_penalty + sensory_penalty
```

I wrote a test for the double-counting bug directly, by hand-checking the
real numbers (`50 + 1000 + 200`, asserting it is NOT `2*50 + 1000 + 200`),
rather than only comparing against the two original functions -- a bug
that broke both the same way could otherwise hide behind a passing test.

## `profile`: two booleans, nothing fancier yet

```python
profile = {"need_accessibility": True, "avoid_crowding": True}
```

A flag left out behaves like `False`. This is intentionally the simplest
possible version -- not a weighted-blend score, not a 0-1 "importance"
slider. Each flag is either "this dimension matters" or "it doesn't,"
which keeps every routing decision explainable: I can always point to
which dimension(s) were active, not a mystery combined score.

## Keeping the components inspectable, not just the total

`apply_profile_weights()` stores the combined number (`profile_weight`),
but also stores `acc_weight` and `sensory_weight` as their own separate
edge attributes -- only for whichever dimensions the profile actually
asked for. That means a route decision can still be explained afterward
("this edge was avoided because of real stairs" vs. "because of
crowding"), which is the whole point of keeping the two dimensions
separate in the first place (see notes/11). If I'd only stored the
combined number, that explainability would already be gone by the time
you're looking at the result.

## Reusing the spatial index, correctly

`apply_profile_weights()` only builds the spatial index (module 12) when
`avoid_crowding` is actually requested -- building it when nobody asked
for crowding avoidance would just be wasted work. When it is needed, it's
still built once outside the edge loop, same as `apply_sensory_weights()`.

## Testing it end to end, not just the math

A small 3-node toy graph: a short edge with real stairs that's also
crowded, versus a longer detour with neither. With both flags on,
`find_profile_route()` correctly takes the longer detour -- the stairs
penalty (1000) dominates even with the crowding penalty (200) stacked on
top, matching the "wall vs. preference" distinction from notes/11. With
both flags off, it correctly falls back to plain shortest-by-length.

## What this does *not* do yet

- `profile` is still just two booleans. If a third dimension (construction
  avoidance, noise specifically) gets added later, it'll need its own flag
  and its own penalty-extraction line here -- this module doesn't
  generalize to an arbitrary list of dimensions yet, on purpose, since
  there are only two real dimensions to combine right now.
- No per-severity control yet (e.g. "avoid crowding, but only if it's not
  too much of a detour") -- `avoid_crowding` is all-or-nothing today.
