import random

import networkx as nx

from src.graph.snapping import (
    build_spatial_index,
    nearest_node_id,
    nearest_row,
    nearest_row_indexed,
)


def _toy_graph():
    """Three nodes spread out in both latitude and longitude."""
    G = nx.MultiDiGraph()
    G.add_node("north", y=43.80, x=-79.40)
    G.add_node("south", y=43.60, x=-79.40)
    G.add_node("east", y=43.70, x=-79.20)
    return G


def test_nearest_node_finds_closest_of_several():
    G = _toy_graph()
    # Clearly closest to "south" (same longitude, nearby latitude).
    target = (43.61, -79.40)
    assert nearest_node_id(G, target) == "south"


def test_nearest_node_handles_point_exactly_on_a_node():
    G = _toy_graph()
    target = (43.70, -79.20)  # exact coordinates of "east"
    assert nearest_node_id(G, target) == "east"


def test_nearest_node_is_correct_in_both_directions():
    G = nx.MultiDiGraph()
    # "lat_close" matches the target's latitude exactly but is far in longitude.
    G.add_node("lat_close", y=43.70, x=-79.60)
    # "balanced" is moderately close in both latitude and longitude --
    # the true nearest point, not just the best match on a single axis.
    G.add_node("balanced", y=43.705, x=-79.405)

    target = (43.70, -79.40)
    assert nearest_node_id(G, target) == "balanced"


def test_nearest_node_returns_none_beyond_max_distance():
    G = _toy_graph()
    # Real Scarborough coordinates, ~16km from any node in the toy graph --
    # the exact kind of out-of-coverage match that produced a bad snap earlier.
    target = (43.7732636699038, -79.2200726425321)
    assert nearest_node_id(G, target, max_distance_m=200) is None


def test_nearest_node_within_max_distance_still_returns_the_match():
    G = _toy_graph()
    target = (43.61, -79.40)  # same as the basic closest-of-several case
    assert nearest_node_id(G, target, max_distance_m=5000) == "south"


def _toy_rows():
    return [
        {"location_name": "quiet corner", "latitude": 43.80, "longitude": -79.40, "total_pedestrian": 50},
        {"location_name": "busy corner", "latitude": 43.60, "longitude": -79.40, "total_pedestrian": 3000},
    ]


def test_nearest_row_finds_the_closest_record():
    rows = _toy_rows()
    target = (43.61, -79.40)  # close to "busy corner"
    match = nearest_row(target, rows)
    assert match["location_name"] == "busy corner"


def test_nearest_row_returns_none_beyond_max_distance():
    rows = _toy_rows()
    # Real Scarborough coordinates, far from either toy row.
    target = (43.7732636699038, -79.2200726425321)
    assert nearest_row(target, rows, max_distance_m=200) is None


def test_nearest_row_returns_none_for_empty_candidates():
    target = (43.61, -79.40)
    assert nearest_row(target, []) is None


# --- build_spatial_index / nearest_row_indexed -----------------------------
#
# These exist to speed up nearest_row() (see notes/12) -- the correctness bar
# is that nearest_row_indexed() must return the exact same row nearest_row()
# would, just faster. Every test below checks the indexed version against
# toy cases first, then a larger randomized comparison against the linear
# version directly, since a subtly wrong KD-tree projection could still look
# plausible on a couple of hand-picked points.

def test_nearest_row_indexed_matches_linear_search_on_toy_rows():
    rows = _toy_rows()
    index = build_spatial_index(rows)
    target = (43.61, -79.40)  # close to "busy corner"

    linear_match = nearest_row(target, rows)
    indexed_match = nearest_row_indexed(target, index)

    assert indexed_match["location_name"] == linear_match["location_name"]


def test_nearest_row_indexed_respects_max_distance():
    rows = _toy_rows()
    index = build_spatial_index(rows)
    # Same out-of-coverage Scarborough point used in the linear-search test above.
    target = (43.7732636699038, -79.2200726425321)

    assert nearest_row_indexed(target, index, max_distance_m=200) is None


def test_nearest_row_indexed_within_max_distance_still_matches():
    rows = _toy_rows()
    index = build_spatial_index(rows)
    target = (43.61, -79.40)

    linear_match = nearest_row(target, rows, max_distance_m=5000)
    indexed_match = nearest_row_indexed(target, index, max_distance_m=5000)

    assert indexed_match["location_name"] == linear_match["location_name"]


def test_nearest_row_indexed_matches_linear_search_on_many_random_points():
    # A bigger, randomized check: build a few hundred rows scattered around
    # Downtown Toronto's real coordinate range, then compare the indexed vs.
    # linear result on 50 random query points. If the index's projection or
    # tree logic were subtly wrong, this is the kind of test likely to catch
    # it even when the small hand-picked cases above happen to pass.
    rng = random.Random(42)  # fixed seed -- same reasoning as notes/09's GNN comparison

    rows = [
        {
            "location_name": f"row-{i}",
            "latitude": rng.uniform(43.63, 43.72),
            "longitude": rng.uniform(-79.45, -79.35),
            "total_pedestrian": rng.randint(0, 5000),
        }
        for i in range(300)
    ]
    index = build_spatial_index(rows)

    for _ in range(50):
        target = (rng.uniform(43.63, 43.72), rng.uniform(-79.45, -79.35))
        linear_match = nearest_row(target, rows)
        indexed_match = nearest_row_indexed(target, index)
        assert indexed_match["location_name"] == linear_match["location_name"]
