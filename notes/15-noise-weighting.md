# 15 — Noise: a coarser real dataset, handled honestly

Crowding (notes/11) had real point-level data: every pedestrian-count
record has its own lat/lon, so an edge just snaps to its nearest match.
Noise doesn't have that. This module is about what I did instead of
pretending it did.

## What actually exists (checked, not assumed)

Searched Toronto's open-data catalogue directly for a point-level noise
dataset. Found:
- `311-service-requests-customer-initiated` -- real, but yearly ZIPs of
  **every** 311 request type, un-geocoded.
- The City's own Noise By-Law review report has a clean, already-published
  real table: noise complaints **per ward, per year** (2020-2023). Exact
  numbers, real source, just coarse -- a ward is a city-council-sized area,
  not a point. Reproduced in `data/ward_noise_complaints.py` with the
  source link.

No fabricated dataset was built for this. A ward is a real administrative
boundary with a real published count, not a stand-in for data I don't
have.

## Why a model can't invent finer resolution than this

I thought this through before building anything: "train a model on lots
of data, it'll learn it faster and better" doesn't actually fix a
resolution problem. If every real label is ward-level, a model trained on
those labels -- however big, however much data -- can only ever predict at
ward-level accuracy. The ceiling is in the data, not the model. More
training data reduces noise in the estimate; it doesn't add detail that
was never measured.

What a model (or, here, a simple rule) legitimately CAN do: use a real
feature that already exists at finer resolution than the label -- each
edge's own OSM road type -- to differentiate *within* a ward, without
claiming the ward number itself is any more precise than it is. That's
`ROAD_TYPE_NOISE_NUDGE`: a small, explicitly-labeled nudge (max +15),
nowhere close to the ward-level penalty (up to +200), so it can never be
mistaken for the real signal.

## Point-in-polygon, not nearest-point

`ward_lookup.py` is new and deliberately separate from `snapping.py`:
"which polygon contains this point" (shapely `Point.contains`) is a
different operation from "what's the nearest recorded point" (the KD-tree
in module 12). Forcing noise through the crowding pattern would have been
the wrong tool for ward-shaped data.

## Picking a representative point for an edge: midpoint, not endpoint-average

Crowding averages an edge's two endpoints' raw counts (module 11) because
real short edges' two endpoints are usually close together and the average
reduces single-point noise. For ward-level data this would backfire: a
genuinely long edge spanning two very different wards would get its noise
level dragged toward whichever endpoint is more extreme, not toward where
the edge actually mostly sits. Using the edge's **midpoint** to pick a ward
is the more honest representative point, and for real (short) edges it
agrees with using either endpoint anyway.

## Composing as the third profile dimension

`avoid_noise` joins `avoid_crowding` as a severity in `[0, 1]`, not a hard
boolean -- noise is a preference, not a physical barrier, same reasoning as
module 14. `compose_edge_weight()` now takes a `noise` level too, extracting
just its penalty-above-base and scaling by severity, same shape as the other
two dimensions. Tested with real ward polygons and real complaint numbers:
a toy route whose direct edge sits inside the real busiest ward (Spadina-
Fort York) correctly reroutes through a detour landing in the real
quietest ward (Scarborough North) when `avoid_noise` is active.

## What this does *not* do

- Still ward-level, not street-level. If a real point-level noise dataset
  ever exists for Toronto, this module should switch to it rather than
  keep the road-type nudge as a permanent substitute.
- The road-type nudge is a small, hand-picked correction, not learned from
  data -- it's there to avoid being perfectly flat within a ward, not to
  claim real measured precision.
- `construction` was checked separately and needs no new module -- it's
  already a real OSM tag (`construction=yes`) handled by
  `accessibility_weight()` as a hard physical barrier, which is the right
  place for it (an active construction closure is a wall, not a
  preference), not a new "sensory" dimension.
