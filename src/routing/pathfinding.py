"""Accessibility-aware shortest-path routing over a graph."""

import networkx as nx

from src.graph.weighting import accessibility_weight
from src.graph.sensory_weighting import edge_crowding, sensory_weight
from src.graph.noise_weighting import edge_noise, noise_weight
from src.graph.snapping import build_spatial_index
from src.routing.profile_weighting import compose_edge_weight


def apply_accessibility_weights(G, weight_fn=accessibility_weight, attr_name="acc_weight"):
    """Compute and store a routing weight on every edge of G, in place."""
    weights = {
        (u, v, k): weight_fn(data)
        for u, v, k, data in G.edges(keys=True, data=True)
    }
    nx.set_edge_attributes(G, weights, attr_name)
    return G


def find_accessible_route(G, source, target, weight_fn=accessibility_weight, attr_name="acc_weight"):
    """Apply accessibility weights to G and return the shortest accessible route."""
    apply_accessibility_weights(G, weight_fn=weight_fn, attr_name=attr_name)
    path = nx.shortest_path(G, source=source, target=target, weight=attr_name)
    cost = nx.shortest_path_length(G, source=source, target=target, weight=attr_name)
    return path, cost


def apply_sensory_weights(G, candidate_rows, max_distance_m=200, attr_name="sensory_weight"):
    """Compute and store a crowding-based routing weight on every edge of G, in place.

    Unlike apply_accessibility_weights(), this needs real-world data per edge
    (candidate_rows, e.g. Toronto pedestrian-volume rows) since crowding isn't
    an OSM tag -- each edge's endpoints get snapped to the nearest real record.

    Builds the spatial index ONCE here, before the loop, and reuses it for
    every edge -- building it per-edge would defeat the point (it's the same
    6,421 rows every time). This is what turned the real ~14,123-node
    Downtown Toronto graph run from ~42 minutes down to a fraction of a
    second (see notes/12).
    """
    index = build_spatial_index(candidate_rows) if candidate_rows else None

    weights = {}
    for u, v, k, data in G.edges(keys=True, data=True):
        crowding = edge_crowding(
            G, u, v, candidate_rows, max_distance_m=max_distance_m, index=index
        )
        weights[(u, v, k)] = sensory_weight(data, crowding)
    nx.set_edge_attributes(G, weights, attr_name)
    return G


def find_low_sensory_route(G, source, target, candidate_rows, max_distance_m=200, attr_name="sensory_weight"):
    """Apply sensory weights to G and return the shortest low-crowding route."""
    apply_sensory_weights(G, candidate_rows, max_distance_m=max_distance_m, attr_name=attr_name)
    path = nx.shortest_path(G, source=source, target=target, weight=attr_name)
    cost = nx.shortest_path_length(G, source=source, target=target, weight=attr_name)
    return path, cost


def apply_profile_weights(G, candidate_rows, profile, max_distance_m=200, attr_name="profile_weight", wards=None):
    """Compute and store a combined routing weight on every edge of G, in place,
    according to a profile = {"need_accessibility": bool, "avoid_crowding":
    bool | float, "avoid_noise": bool | float}.

    Stores the accessibility, sensory, and noise components as their OWN
    separate edge attributes too (acc_weight / sensory_weight / noise_weight,
    only for the dimensions the profile actually asked for) -- never just the
    combined number -- so a route decision can always be explained ("avoided
    because of stairs" vs. "avoided because of crowding" vs. "avoided
    because of noise"), the same explainability principle accessibility_weight(),
    sensory_weight(), and noise_weight() already follow on their own.

    wards is the output of ward_lookup.load_wards() -- only needed (and only
    built once, outside the edge loop, by the caller) when avoid_noise is
    active, since noise is looked up by ward polygon, not by candidate_rows.
    """
    want_accessibility = bool(profile.get("need_accessibility"))
    # avoid_crowding/avoid_noise can be True/False or a severity in [0, 1] --
    # either way, any non-zero/non-False value means the dimension is active.
    want_crowding = bool(profile.get("avoid_crowding"))
    want_noise = bool(profile.get("avoid_noise")) and wards is not None

    index = build_spatial_index(candidate_rows) if (want_crowding and candidate_rows) else None

    acc_weights = {}
    sensory_weights = {}
    noise_weights = {}
    combined_weights = {}

    for u, v, k, data in G.edges(keys=True, data=True):
        if want_accessibility:
            acc_weights[(u, v, k)] = accessibility_weight(data)

        crowding = None
        if want_crowding:
            crowding = edge_crowding(G, u, v, candidate_rows, max_distance_m=max_distance_m, index=index)
            sensory_weights[(u, v, k)] = sensory_weight(data, crowding)

        noise = None
        if want_noise:
            noise = edge_noise(G, u, v, wards)
            noise_weights[(u, v, k)] = noise_weight(data, noise, road_type=data.get("highway"))

        combined_weights[(u, v, k)] = compose_edge_weight(data, crowding, profile, noise=noise)

    if want_accessibility:
        nx.set_edge_attributes(G, acc_weights, "acc_weight")
    if want_crowding:
        nx.set_edge_attributes(G, sensory_weights, "sensory_weight")
    if want_noise:
        nx.set_edge_attributes(G, noise_weights, "noise_weight")
    nx.set_edge_attributes(G, combined_weights, attr_name)

    return G


def find_profile_route(G, source, target, candidate_rows, profile, max_distance_m=200, attr_name="profile_weight", wards=None):
    """Apply profile weights to G and return the shortest route for that profile."""
    apply_profile_weights(G, candidate_rows, profile, max_distance_m=max_distance_m, attr_name=attr_name, wards=wards)
    path = nx.shortest_path(G, source=source, target=target, weight=attr_name)
    cost = nx.shortest_path_length(G, source=source, target=target, weight=attr_name)
    return path, cost
