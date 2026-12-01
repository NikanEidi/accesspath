# 12 — Fixing the 42-minute problem with a spatial index

Module 11 ended with a real number I didn't love: `apply_sensory_weights`
took **42m34s** on the full real Downtown Toronto graph. This module is
where I actually fixed that, instead of just living with it.

## Why it was slow: O(n) per lookup, times every edge, times two

`nearest_row()` (in `src/graph/snapping.py`) finds the closest real
pedestrian record to a point by checking *every single* candidate row and
keeping the closest one -- a plain linear scan. That's fine for a handful
of rows. It's not fine when `edge_crowding()` calls it twice (once per
endpoint) for *every edge* in the graph, against all 6,421 real Toronto
rows. Roughly `edges * 2 * 6,421` distance calculations, each one going
through `geopy.distance()` (a real geodesic calculation, not a cheap
operation). That's exactly where the 42 minutes went.

## The fix: a KD-tree, pre-sorted once instead of scanned every time

A KD-tree is a way of pre-organizing points in space so a "what's nearest
to X?" query doesn't have to check every point -- it only has to check the
branches of the tree that could plausibly contain the answer, skipping
whole regions at once. That turns an O(n) scan into roughly O(log n).

`scipy.spatial.cKDTree` builds one for me. The catch: `cKDTree` only knows
flat Euclidean (x, y) distance, not real geodesic lat/lon distance like
`geopy.distance` gives. For a small area (Downtown Toronto, a few km
across), I don't need full geodesic accuracy -- an **equirectangular
projection** is close enough: treat longitude as scaled by
`cos(reference_latitude)` (a degree of longitude covers less real ground
the farther you are from the equator) and latitude as a constant-width
scale everywhere. I picked the `reference_lat`/`reference_lon` as the mean
of whatever rows I'm indexing, since the projection only has to be locally
accurate, not globally.

`build_spatial_index(candidate_rows)` does this projection once for every
row and builds the tree from the result. `nearest_row_indexed(target,
index)` projects the query point the same way, asks the tree for its
single nearest neighbor (`tree.query(point, k=1)`), and maps the tree's
answer (just a position) back to the real row it came from.

## The part I almost got wrong: correctness before speed

A KD-tree query can be fast and still wrong, if the projection has a bug.
So before trusting the speedup, I wrote tests that compare
`nearest_row_indexed()` against the original `nearest_row()` directly --
same input, same expected output, every time. One of those tests is
deliberately not a hand-picked example: 300 randomly scattered rows and 50
random query points (fixed random seed, same reasoning as module 09's GNN
comparison -- reproducible, not cherry-picked), checking that the indexed
and linear paths agree on *all* of them, not just a couple of convenient
cases. All 5 new tests pass, on top of the 63 that already existed (68
total).

## Wiring it in without breaking anything

`edge_crowding()` got an optional `index=None` parameter. Pass nothing and
it behaves exactly like before (the linear `nearest_row()` path) --
existing tests and small toy-data callers don't need to change at all.
Pass a prebuilt index and it uses `nearest_row_indexed()` instead.

`apply_sensory_weights()` builds the index **once**, before its loop over
every edge, and passes that same index through `edge_crowding()` for each
one. Building it per-edge would have defeated the entire point -- it's the
same 6,421 rows every single time, so there's no reason to re-sort them
for every edge.

## What I did NOT get to re-verify this round

I wanted to re-run the full real-graph timing to get a real "X minutes ->
Y seconds" number for this module, the same way module 11 got its real
42m34s number. The Overpass mirror I use (`overpass.kumi.systems`) was
timing out when I tried -- not a bug in my code, just that specific server
being unreachable right now. Correctness is still fully proven (all 68
tests pass, including the direct indexed-vs-linear comparisons above), so
I'm not blocked on this -- I'll grab the real timing number next time the
mirror's up and add it here as a follow-up line, rather than holding up
the rest of the work for it.

## What this module does *not* do yet

- No real "before vs. after, both on the full real graph" number yet (see
  above) -- the 42m34s baseline from module 11 and the passing correctness
  tests are what I'm relying on for now.
- `nearest_node_id()` (the other direction -- real point onto a graph
  node) is still a linear scan. It's called far less often than
  `nearest_row()` in the current pipeline, so it wasn't the bottleneck,
  but it could get the same treatment later if it ever becomes one.
- Still no `profile` parameter combining `accessibility_weight()` and
  `sensory_weight()` -- unrelated to this module, but still open from
  module 11.

## Takeaway

The real lesson here wasn't really about KD-trees specifically -- it was
that "proven correct" and "proven fast" are two separate claims, and
neither one should be assumed from the other. A fast KD-tree query that
quietly returns the wrong row would have been worse than the slow linear
scan, so the correctness tests came first, and the speed only mattered
once I'd already trusted the answer.
