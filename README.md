# AccessPath

An accessibility-aware route-finding project: given a start and end point, find the best route not just by raw distance, but by **real accessibility** (wheelchair access, sidewalk surface, construction closures, stairs) — something general-purpose routing apps like Google Maps barely support for walking directions.

On top of deterministic routing, a Graph Neural Network predicts accessibility for road segments that have no OSM tag at all, and is honestly compared against a simple baseline classifier.

## Why this project

Most route-finding demos stop at "shortest path." AccessPath goes further:
- Builds a real road/sidewalk graph from OpenStreetMap data (not a toy grid) using `osmnx`/`networkx`.
- Computes real-world distances with the Haversine formula (great-circle distance on a sphere, not flat-plane math).
- Finds routes with Dijkstra / A* using accessibility-aware weights — a route can be forced to avoid untagged stairs, temporary construction closures, or bad surfaces, not just minimize distance.
- Predicts accessibility for untagged edges with a hand-rolled Graph Neural Network (plain PyTorch, no PyTorch Geometric), compared against a Random Forest baseline on the exact same split.
- When real OSM accessibility-tag coverage turned out too sparse to validate that comparison properly (only 16 real `wheelchair: no` tags found across all of Downtown Toronto), built **Clearwell** — a fully synthetic, purpose-designed benchmark city with 8 neighborhoods, each isolating one specific test (data sparsity, balanced training, routing, compound penalties, construction closures, dead ends, untagged stairs, disconnected areas).
- Extended beyond physical accessibility into a **sensory/cognitive-load dimension** (crowding, noise) — a separate weighting layer for people who need to avoid overstimulating environments, not physical barriers. Crowding is built on real Toronto pedestrian-volume data (6,421 intersections) snapped onto the real OSM graph with a `scipy.spatial.cKDTree` index for fast lookups; noise is built on the City's own real ward-level noise-complaint report (there's no real point-level noise dataset for Toronto — confirmed by checking directly, not assumed) with real point-in-polygon ward lookups (`shapely`). Construction needed no new work — it's already a real OSM tag handled as a hard physical barrier, not a sensory preference. All dimensions stay deliberately separate (never blended into one score), only ever composed through an explicit, severity-tunable `profile`, so the system can always say *why* a route was avoided. See `research/sensory-accessibility-ontario.md` for the research behind this and `notes/11` onward for the build.
- Shipped as a real client/server pair: a thin **FastAPI** wrapper (`api/`) over this exact routing engine, deployed on Render, and a separate **SwiftUI iOS app** (zero third-party dependencies, native accessibility modifiers only) that calls it. The live API currently serves **Clearwell**, not the real Toronto graph — every attempt to fetch the real OSM graph into the live server hit a down/broken Overpass mirror, an external outage outside this project's control (see `notes/16`). Instead of waiting on that, gave Clearwell's 126 grid-coordinate node ids real, generated, collision-free place names (`"Lantern St & Cobblestone Ave, Old Town"`), exposed through the API so a person can route by name, not a raw id.

## Project structure

```
notes/        Learning notes, numbered from 00, one concept per file, in my own words
notebooks/    Jupyter notebooks — one per module, markdown explanation above every code cell
research/     Source-validated research behind the sensory/cognitive-load extension
src/
  data/       The Clearwell synthetic benchmark city (networkx graphs, JSON save/load)
  graph/      Turning OSM/graph tags into a weighted, accessibility-aware graph, plus
              real-world-to-graph snapping and sensory/crowding weighting
  routing/    Dijkstra / A* pathfinding, with accessibility/sensory weights and a
              severity-tunable profile that composes all three dimensions
  ml/         Accessibility prediction: Random Forest baseline + hand-rolled GCN
visualize/    Real rendered graph/route/matrix visualizations (PNGs), embedded in notes
data/         Committed real/synthetic datasets (clearwell.json, Toronto ward boundaries
              and noise-complaint counts) + dataset-coverage notes
tests/        pytest suite — 99 tests, all passing, fully offline
```

## Status

Built and tested end to end. The full physical-accessibility pipeline works: real-OSM graph construction → accessibility weighting → Dijkstra/A* routing → a baseline-vs-GNN accessibility-prediction comparison, validated against a custom-built 8-neighborhood synthetic city because real-world accessibility-tag coverage proved too sparse to rely on alone. Two real gaps in the weighting logic (temporary construction closures, untagged stairs) were found and fixed by deliberately designing adversarial test neighborhoods.

The sensory/cognitive-load extension is also built: real Toronto crowding data is pulled, bucketed, and turned into a routing weight (`sensory_weight()`), snapping made fast with a KD-tree spatial index after a real 42-minute-per-run bottleneck was found and fixed. Noise is a second sensory dimension, using real ward-level complaint data and real ward-boundary polygons since no point-level dataset exists. Physical accessibility, crowding, and noise are all composable through an explicit `profile`, each either a hard constraint or a severity in `[0, 1]`, with every component kept inspectable on its own, never blended into one opaque number.

See `PLAN.md` for the full roadmap and `notes/` for the reasoning behind every decision — including two honestly-reported ML debugging stories (a label/split leakage bug, and a checkerboard pattern that was simultaneously a trivial feature-proxy and adversarial for GNN message-passing).
