# 16 — Giving Clearwell real place names

Real Overpass mirrors kept failing (timeouts, then one even served back an
HTML error page instead of API data) every time I tried to fetch the real
Downtown Toronto graph into the live API. Rather than keep burning time on
an external service I don't control, I picked a smaller, fully achievable
improvement instead: make the city I already have (Clearwell) feel like a
real place to use, not a grid of ids.

## What this doesn't change

No new nodes, no new edges, no routing logic touched. `name_for_node()` is
a pure function from an existing node id to a name -- the graph, weights,
and tests from every earlier module are untouched.

## How the names are generated, not typed

126 nodes is too many to hand-author one by one without typos or
inconsistent style creeping in. Instead, each grid neighborhood (Old Town,
University Quarter, Industrial Row, Riverside District, Construction Zone)
gets two themed word lists -- one per grid axis -- long enough to cover
every row and column that neighborhood actually has. A node's name is just
its row-word and column-word combined like a real grid city's
cross-streets: `"Lantern St & Cobblestone Ave, Old Town"`. Since every
(row, col) pair in a grid is already unique by construction, this
guarantees every node gets its own name without ever checking for
collisions by hand -- `build_name_maps()` still verifies this at runtime
(raises on any real collision) rather than assuming the design is correct
forever.

The three non-grid neighborhoods (Dead-End District, Stairs-Only Zone,
Disconnected Island) don't have row/column coordinates, so they get their
own small, literal name sets that match their actual shape -- a spine
street name, a "Cul-de-Sac" for branches, "Stairfoot"/"Stairhead" for the
two ends of the one staircase.

## Why raise on an unrecognized id, not fall back to the raw id

`name_for_node()` raises `KeyError` for anything it doesn't recognize,
on purpose. A silent fallback to the raw id would mean a real gap in the
naming scheme (a new node added to synthetic_city.py without updating this
module) shows up as a random `ot_4_7`-looking string buried in otherwise
nice names -- confusing, and easy to miss. Raising turns that gap into an
immediate, loud test failure instead.

## Wiring it into the API

`GET /places` lists every real node's name, for a client to build a
search/picker instead of asking someone to type a raw id. `GET /route`
now accepts either a name or a raw id for `source`/`target` (name lookup
tried first, since that's what a person actually typed), and the response
includes both the raw `path` (ids, for debugging) and a new `named_path`
(the same route, in real names) so the UI can show something a person
would actually want to read.

## What this does *not* do yet

- No fuzzy/partial matching -- `/route` needs an exact name or id right
  now. A real search UI would want substring matching against `/places`.
- Still Clearwell, not a real map. This makes the synthetic city feel more
  real to use, but it's still the honest synthetic test city it always
  was -- see notes/08 and the app's own "Schematic view of Clearwell, a
  synthetic test city" disclaimer, which stays accurate and unchanged.
