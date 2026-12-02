# AccessPath — Project Plan

> **Status:** Built and tested, now extending (started 2026-11-10) · **Owner:** Nikan Eidi · **Type:** Personal project (public GitHub)
> **Code lives in its own repo:** `~/Desktop/Nikan/accesspath` → pushed and public at `github.com/NikanEidi/accesspath`. This folder (in nikan-career-assistant) holds a pointer to the plan only.

## 1. What this is

An accessibility-aware route-finding system. Given a start and end point, it finds the best route using a real road/sidewalk graph (from OpenStreetMap), real distance weights (Haversine, not straight-line guesses), and accessibility constraints (wheelchair access, sidewalk surface) pulled from OSM tags. On top of the deterministic routing, a learned model predicts accessibility for edges that have no OSM tag at all.

**Pivot (2026-11-12):** the original plan here was a travel-time-by-time-of-day prediction layer (regression baseline vs. GNN). Dropped after realizing it doesn't actually fit this project: time-of-day traffic variability is a driving-app problem, not a walking/accessibility one (pedestrian speed doesn't swing with rush hour the way vehicle speed does), and there's no real local dataset for it anyway. Replaced with a better-motivated ML task that uses data this project already has: **predicting accessibility for untagged edges** (the real gap found in Module 4 — only 178 of 39,170 Downtown Toronto edges have a `wheelchair` tag at all) from each edge's own attributes (`highway` type, `surface`, `street_count`) plus its position in the graph. This is also a more natural GNN use case: an edge's accessibility is plausibly correlated with its neighbors' (same block, same path), which is exactly the kind of signal a GNN propagates and a plain regression baseline can't see.

**Why this project (the gap it closes, and the differentiation):**
- General routing apps (Google Maps) barely support accessibility-aware walking routes — this is a real, underserved niche, not a head-on competition with their live-GPS-fleet moat.
- Combines classic graph algorithms (Dijkstra/A*) with a real ML component (regression baseline → GNN), reusing and extending graph-ML experience from the GraphCart project (RelBench).
- Fully explainable: unlike Google's black-box routing, every edge weight and routing decision can be shown and justified.

## 2. Modules

| # | Module | What it does |
|---|--------|--------------|
| 1 | **Data ingestion** (`src/data/`) | Download/parse OpenStreetMap data for a target area (starting with a Newmarket/Toronto-area bounding box) |
| 2 | **Graph construction** (`src/graph/`) | Convert OSM nodes/ways/tags into a weighted graph (edge weight = Haversine distance, adjusted by road type and accessibility tags) |
| 3 | **Routing** (`src/routing/`) | Dijkstra and A* pathfinding over the graph, with accessibility profiles (e.g. wheelchair, stroller) that penalize or exclude certain edges |
| 4 | **Accessibility prediction for untagged edges** (`src/ml/`) | Baseline: a classifier (Random Forest / Logistic Regression) predicting likely accessibility from an edge's own attributes (`highway`, `surface`, `street_count`). Stretch: a Graph Neural Network that also uses neighboring-edge/node structure, compared against the baseline on held-out, geographically-split real tagged edges |
| 5 | **Visualization** (`visualize/`) | Plot the road graph and a found route on a real map (e.g. with `folium` or `plotly`) |
| 6 | **Sensory/cognitive-load weighting** (`src/graph/sensory_weighting.py`, `src/graph/snapping.py`) | A second, separate weighting dimension for crowding/noise/construction avoidance — distinct from physical accessibility — built on real Toronto pedestrian-volume data snapped onto the graph, with its own routing functions mirroring Module 3's shape |

## 3. Engineering ideas that make it real (not a toy)

| Topic | Why it matters |
|-------|-----------------|
| Haversine distance | Correct great-circle distance on a sphere, not flat-plane math — the real-world base unit for every edge weight |
| OSM tags as accessibility signal | `wheelchair=yes/no/limited`, `surface=*`, `kerb=*` drive real routing decisions, not a fake synthetic feature |
| A* with Haversine as the heuristic | Faster search than plain Dijkstra, using straight-line distance only as a lower-bound estimate, never as the actual route cost |
| Geography-based train/test split | Held-out edges come from a different area than training, never a random shuffle — otherwise two nearby edges with near-identical features/neighbors could land on both sides of the split, leaking information (the same lesson learned the hard way on GraphCart, just spatial instead of temporal here) |
| Baseline-before-complexity | A simple regression model ships first and is the yardstick the GNN has to actually beat — a defensible "I measured it, not just assumed it" story |

## 4. Tech stack

- Python
- `osmnx` + `networkx` — OSM download/parsing and graph representation
- `geopy` (or hand-rolled Haversine) — distance calculations
- `scikit-learn` — baseline classifier (Random Forest)
- `torch` — hand-rolled GCN in plain PyTorch (no PyTorch Geometric — lighter install, and the message-passing math is implemented directly rather than calling a library black box)
- `matplotlib` — graph/route/matrix visualization
- `scipy` — `cKDTree` spatial index for fast nearest-neighbor lookups (Module 6's crowding snapping)
- `shapely` — point-in-polygon lookups (Module 6's noise-by-ward dimension)
- `pytest` — automated test suite (108 tests, offline, against the synthetic Clearwell city and real-data-shaped fixtures)
- `fastapi` + `uvicorn` — thin HTTP wrapper around the routing engine (`api/main.py`), deployed on Render

## 5. Datasets

- OpenStreetMap (via `osmnx`) for the road/sidewalk graph, accessibility tags, and the labels for the accessibility-prediction task itself (the ~178 real tagged edges found in Downtown Toronto — too sparse/imbalanced to reliably validate the GNN-vs-baseline comparison on its own, see `notes/06`/`notes/07`).
- **Clearwell** — a fully synthetic, hand-designed benchmark city (`src/data/synthetic_city.py`, 8 neighborhoods), built to give the pipeline sufficient, controlled data once real coverage proved insufficient. Clearly labeled as synthetic everywhere it's used; never presented as real-world validation.
- **City of Toronto Open Data** (via the CKAN API) — real pedestrian-volume counts at 6,421 intersections (`traffic-volumes-at-intersections-for-all-modes`), used for the sensory/cognitive-load crowding dimension. Real, current data, not synthetic — see `notes/11` and `research/sensory-accessibility-ontario.md`.
- **City of Toronto "City Wards" boundaries + the City's own Noise By-Law review report** — real ward polygons (25-ward model) and real published noise-complaint counts per ward per year (2020-2023), used for the noise dimension. Ward-level, not point-level — there is no real point-level noise dataset for Toronto (checked directly, not assumed — see `notes/15`).

## 6. Learning notes

See `notes/` in the actual repo (`~/Desktop/Nikan/accesspath/notes/`), numbered from `00` to `16`, one concept per file, in Nikan's own words — covers Haversine, graphs and shortest-path algorithms, the OSM data model, regression vs. GNN, the synthetic Clearwell city, two real debugging stories (a train/test split leaking the label, and a checkerboard pattern that was both a trivial feature-proxy and adversarial for GNN message-passing), the sensory/cognitive-load extension (real Toronto crowding data, snapping it onto the graph, `sensory_weight()`, validated on the real Downtown Toronto graph), fixing that extension's performance problem with a KD-tree spatial index, composing physical + sensory weighting together through an explicit `profile`, turning crowding-avoidance from a switch into a dial (severity-tuning), adding noise as a third, ward-level dimension, and generating real place names for Clearwell's nodes.

## 7. Current state (2026-12-01)

All 5 original modules are built, tested, and pushed to public GitHub. The sensory/cognitive-load extension (Module 6) is also built: real Toronto pedestrian-volume data pulled, bucketed into crowding levels, and snapped onto the real OSM graph; `sensory_weight()` built with its own penalty scale kept deliberately separate from `accessibility_weight()`'s; `apply_sensory_weights()`/`find_low_sensory_route()` validated on both a toy graph and the real ~14,123-node Downtown Toronto graph (confirmed sensory-aware routing picks a genuinely different route than plain shortest-path on real data).

**Fixed the real performance problem from the last update:** the real-graph crowding lookup was a 42m34s linear scan (checking all 6,421 pedestrian rows per edge endpoint). Added `build_spatial_index()`/`nearest_row_indexed()` (`src/graph/snapping.py`) — a `scipy.spatial.cKDTree` built once over an equirectangular-projected (lat/lon -> local flat meters) version of the data, turning each lookup from O(n) into O(log n). `edge_crowding()`/`apply_sensory_weights()` now use it (building the index once, not per edge), while staying backward-compatible with the old linear path for small/toy inputs. Correctness proven with 5 new tests (including a 300-row/50-query randomized comparison against the original linear search, not just hand-picked cases) — all 68 tests pass. See `notes/12`.

**Also added `profile` composition (`src/routing/profile_weighting.py`, `apply_profile_weights`/`find_profile_route` in `src/routing/pathfinding.py`):** a simple `{"need_accessibility": bool, "avoid_crowding": bool}` profile that combines `accessibility_weight()` and `sensory_weight()` for one edge without double-counting the shared `length` base (the real bug this module exists to prevent — caught with a hand-checked-arithmetic test, not just a comparison against the two original functions). Component weights (`acc_weight`/`sensory_weight`) are still stored separately on the graph alongside the combined one, so a route decision stays explainable, never a single opaque score. Tested end to end on a toy graph where a short stairs-and-crowded edge is correctly avoided in favor of a longer, barrier-free detour. 78 tests passing total (10 new).

**Then turned `avoid_crowding` from a switch into a dial (severity-tuning, `src/routing/profile_weighting.py`):** `avoid_crowding` now also accepts a float in `[0, 1]` (not just `True`/`False`) that scales the crowding penalty proportionally — 0.5 severity gives exactly half the crowding penalty, hand-checked, not just "less than full". `True` still behaves identically to severity 1 (`bool(True) == 1` in Python needs no special-casing), confirmed with a dedicated test so no existing profile dict's behavior silently changed. `need_accessibility` deliberately stays a hard boolean — a physical barrier (stairs, no wheelchair access) is a real wall, not a tunable preference, per the "wall vs. preference" distinction in `notes/11`. 83 tests passing total (5 new). See `notes/14`.

**Checked construction, built noise (`src/graph/noise_weighting.py`, `src/graph/ward_lookup.py`):** construction turned out to need no new module — it's already a real OSM tag (`construction=yes`) handled by `accessibility_weight()` as a hard barrier, the right place for it (an active closure is a wall, not a preference). Noise genuinely needed new work: searched Toronto's open-data catalogue directly, confirmed there is no real point-level noise dataset, and found a real alternative instead — the City's own Noise By-Law review report publishes real noise-complaint counts per ward per year (`data/ward_noise_complaints.py`, source cited). `ward_lookup.py` does real point-in-polygon lookups against the City's own 25-ward boundaries (`data/wards-4326.geojson`) using `shapely` — a different operation from the KD-tree nearest-point search used for crowding, because ward data is polygon-shaped, not point-shaped. `edge_noise()` uses an edge's **midpoint** (not endpoint-averaging) to pick a representative ward, since averaging would wrongly drag a long boundary-crossing edge's level toward whichever endpoint ward is more extreme. A small, explicitly-labeled OSM-road-type nudge (`ROAD_TYPE_NOISE_NUDGE`, max +15) differentiates within a ward without ever claiming more precision than the real ward-level number has — explicitly rejected the idea that training a bigger model on the same ward-level labels could manufacture point-level accuracy; the resolution ceiling is in the data, not the model. `avoid_noise` joins `avoid_crowding` as the third severity-tunable profile dimension. Validated end to end on real coordinates: a toy route through the real busiest ward (Spadina-Fort York) correctly reroutes through the real quietest ward (Scarborough North) when `avoid_noise` is active. 99 tests passing total (16 new). See `notes/15`.

**A real FastAPI backend and SwiftUI iOS client now exist** (`api/main.py`, deployed on Render; `~/Desktop/Nikan/AccessPath-UI`, a separate Xcode project): a map-first, accessibility-first app, built with zero third-party dependencies on purpose (native SwiftUI/MapKit only, since Apple's own accessibility modifiers already cover most needs). `GET /route` currently serves the synthetic Clearwell city, not the real Toronto graph — tried fetching the real Downtown Toronto OSM graph into the live API multiple times, across two different Overpass mirrors and two different machines; every attempt either timed out or (in the last attempt) the mirror returned a broken HTML page instead of API data. This is an external service outage, not something fixable from this project, so it's parked as an open item rather than kept retrying.

**Instead of the real graph, made Clearwell itself feel real (`src/data/clearwell_names.py`):** every one of Clearwell's 126 grid-coordinate node ids (`ot_1_2`) now has one generated, creative, human-readable name (`"Lantern St & Cobblestone Ave, Old Town"`), built from themed word lists per neighborhood so there's zero chance of a collision across all 126 names (verified at runtime, not just assumed). `GET /places` lists every real name; `GET /route` accepts either a name or a raw id. 108 tests passing total (9 new). See `notes/16`.

Open items: the real Downtown Toronto graph still isn't wired into the live API (blocked on Overpass availability, see above) — correctness of the underlying routing/weighting logic is already proven on real coordinates in earlier modules, so this is purely about getting real OSM data into the live server, not a code gap. `nearest_node_id()` (the other snapping direction) is still a linear scan, not yet a bottleneck. Noise stays ward-level by design until a real point-level dataset exists. Clearwell's place names have no fuzzy/partial search yet — exact match only.
