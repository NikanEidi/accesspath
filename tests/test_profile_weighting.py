import networkx as nx

from src.graph.weighting import accessibility_weight
from src.graph.sensory_weighting import sensory_weight
from src.graph.noise_weighting import noise_weight
from src.graph.ward_lookup import load_wards
from src.routing.profile_weighting import compose_edge_weight
from src.routing.pathfinding import apply_profile_weights, find_profile_route

WARDS_PATH = "data/wards-4326.geojson"


# --- compose_edge_weight -----------------------------------------------------

def test_accessibility_only_matches_accessibility_weight_exactly():
    # The whole point of extracting penalty-only and adding base once: this
    # must come out EXACTLY equal to the standalone function, not base + base.
    attrs = {"length": 50, "wheelchair": "no"}
    profile = {"need_accessibility": True, "avoid_crowding": False}

    assert compose_edge_weight(attrs, crowding=None, profile=profile) == accessibility_weight(attrs)


def test_crowding_only_matches_sensory_weight_exactly():
    attrs = {"length": 50}
    profile = {"need_accessibility": False, "avoid_crowding": True}

    assert compose_edge_weight(attrs, crowding="high", profile=profile) == sensory_weight(attrs, "high")


def test_neither_flag_returns_just_the_base_length():
    attrs = {"length": 50, "wheelchair": "no"}  # a real barrier, but not asked for
    profile = {"need_accessibility": False, "avoid_crowding": False}

    assert compose_edge_weight(attrs, crowding="high", profile=profile) == 50


def test_missing_flags_default_to_false_same_as_explicit_false():
    attrs = {"length": 50, "wheelchair": "no"}
    assert compose_edge_weight(attrs, crowding="high", profile={}) == 50


def test_both_flags_add_base_only_once():
    # The core regression this whole module exists to prevent: naively
    # summing accessibility_weight() + sensory_weight() would double-count
    # base. Check the real arithmetic by hand instead of against either
    # function, so a bug that breaks both the same way can't hide.
    attrs = {"length": 50, "wheelchair": "no"}  # +1000 accessibility penalty
    crowding = "high"  # +200 sensory penalty
    profile = {"need_accessibility": True, "avoid_crowding": True}

    result = compose_edge_weight(attrs, crowding, profile)

    assert result == 50 + 1000 + 200  # base once, both penalties once each
    assert result != 2 * 50 + 1000 + 200  # the double-counting bug this guards against


def test_hard_physical_barrier_dominates_over_crowding_when_both_apply():
    # A real barrier (stairs/wheelchair:no/construction) must still make the
    # edge effectively unroutable even when crowding on top of it is also
    # being penalized -- the physical penalty (1000) should swamp the
    # crowding penalty (at most 200), matching the "wall vs. preference"
    # distinction from notes/11.
    attrs = {"length": 50, "highway": "steps"}
    profile = {"need_accessibility": True, "avoid_crowding": True}

    with_steps = compose_edge_weight(attrs, "high", profile)
    without_steps = compose_edge_weight({"length": 50}, "high", profile)

    assert with_steps - without_steps >= 1000


# --- avoid_crowding as a severity, not just True/False ----------------------

def test_severity_one_matches_full_strength_true():
    # Severity 1 must behave exactly like the old boolean True -- nobody's
    # existing profile dict should change behavior just because severity
    # exists now.
    attrs = {"length": 50}
    crowding = "high"  # +200 sensory penalty

    with_true = compose_edge_weight(attrs, crowding, {"avoid_crowding": True})
    with_severity_one = compose_edge_weight(attrs, crowding, {"avoid_crowding": 1})

    assert with_true == with_severity_one


def test_severity_zero_matches_false():
    attrs = {"length": 50}
    crowding = "high"

    with_false = compose_edge_weight(attrs, crowding, {"avoid_crowding": False})
    with_severity_zero = compose_edge_weight(attrs, crowding, {"avoid_crowding": 0})

    assert with_false == with_severity_zero == 50


def test_severity_scales_the_crowding_penalty_proportionally():
    # Half severity -> half the crowding penalty, hand-checked, not just
    # "less than full severity" (that alone wouldn't catch a wrong formula).
    attrs = {"length": 50}
    crowding = "high"  # sensory_weight gives base + 200
    profile = {"avoid_crowding": 0.5}

    result = compose_edge_weight(attrs, crowding, profile)

    assert result == 50 + 200 * 0.5


def test_higher_severity_never_gives_a_smaller_penalty():
    attrs = {"length": 50}
    crowding = "medium"

    low = compose_edge_weight(attrs, crowding, {"avoid_crowding": 0.2})
    high = compose_edge_weight(attrs, crowding, {"avoid_crowding": 0.9})

    assert high >= low


def test_find_profile_route_with_low_severity_takes_the_short_crowded_edge():
    # A low severity shouldn't be enough to justify a 4x-longer detour --
    # only a real physical barrier (need_accessibility) should ever force
    # that, per test_find_profile_route_avoids_the_short_stairs_edge_when_accessibility_needed.
    G = _toy_graph_with_steps_and_crowding()
    rows = _busy_everywhere_rows()
    # swap the steps for a plain crowded-but-walkable edge, since this test
    # is about crowding tolerance, not physical accessibility
    G["u"]["v"][0]["highway"] = "footway"
    profile = {"need_accessibility": False, "avoid_crowding": 0.1}

    path, cost = find_profile_route(G, "u", "v", rows, profile, max_distance_m=1000)

    assert path == ["u", "v"]


# --- apply_profile_weights / find_profile_route (graph-level) ---------------

def _toy_graph_with_steps_and_crowding():
    """A 3-node graph: u->v is short but has stairs and is crowded; u->w->v
    is longer but has neither -- the real-world case this feature is for.
    """
    G = nx.MultiDiGraph()
    G.add_node("u", y=43.700, x=-79.400)
    G.add_node("v", y=43.705, x=-79.405)
    G.add_node("w", y=43.703, x=-79.403)

    G.add_edge("u", "v", 0, length=10, highway="steps")
    G.add_edge("u", "w", 0, length=40)
    G.add_edge("w", "v", 0, length=40)
    return G


def _busy_everywhere_rows():
    # High pedestrian counts near every node, so every edge in the toy graph
    # snaps to a real "high" crowding match -- keeps the crowding component
    # from silently dropping out via a missed snap.
    return [
        {"latitude": 43.700, "longitude": -79.400, "total_pedestrian": 5000},
        {"latitude": 43.705, "longitude": -79.405, "total_pedestrian": 5000},
        {"latitude": 43.703, "longitude": -79.403, "total_pedestrian": 5000},
    ]


def test_apply_profile_weights_stores_combined_and_component_attributes():
    G = _toy_graph_with_steps_and_crowding()
    rows = _busy_everywhere_rows()
    profile = {"need_accessibility": True, "avoid_crowding": True}

    apply_profile_weights(G, rows, profile, max_distance_m=1000)

    uv_data = G.get_edge_data("u", "v")[0]
    assert "profile_weight" in uv_data
    assert "acc_weight" in uv_data  # component kept separate, for explainability
    assert "sensory_weight" in uv_data
    assert uv_data["profile_weight"] == uv_data["acc_weight"] + uv_data["sensory_weight"] - uv_data["length"]


def test_apply_profile_weights_omits_component_not_requested():
    G = _toy_graph_with_steps_and_crowding()
    rows = _busy_everywhere_rows()
    profile = {"need_accessibility": True, "avoid_crowding": False}

    apply_profile_weights(G, rows, profile, max_distance_m=1000)

    uv_data = G.get_edge_data("u", "v")[0]
    assert "acc_weight" in uv_data
    assert "sensory_weight" not in uv_data  # not asked for, so not computed/stored


def test_find_profile_route_avoids_the_short_stairs_edge_when_accessibility_needed():
    G = _toy_graph_with_steps_and_crowding()
    rows = _busy_everywhere_rows()
    profile = {"need_accessibility": True, "avoid_crowding": True}

    path, cost = find_profile_route(G, "u", "v", rows, profile, max_distance_m=1000)

    assert path == ["u", "w", "v"]  # longer route, but no real physical barrier


def test_find_profile_route_takes_the_short_edge_when_neither_flag_is_set():
    # Sanity check: with no preferences active, plain shortest-by-length
    # wins, same as nx.shortest_path with no special weight would.
    G = _toy_graph_with_steps_and_crowding()
    rows = _busy_everywhere_rows()
    profile = {"need_accessibility": False, "avoid_crowding": False}

    path, cost = find_profile_route(G, "u", "v", rows, profile, max_distance_m=1000)

    assert path == ["u", "v"]
    assert cost == 10


# --- avoid_noise, the third dimension (real wards, real complaint counts) --

def _toy_graph_loud_and_quiet_ward():
    """u->v sits inside real ward 10 (Spadina-Fort York, the real busiest
    noise ward); u->w->v detours through real ward 23 (Scarborough North,
    the real quietest ward) -- genuine coordinates, not hand-tuned numbers.
    """
    G = nx.MultiDiGraph()
    G.add_node("u", y=43.6426, x=-79.3871)   # CN Tower area, ward 10
    G.add_node("v", y=43.6534, x=-79.3839)   # City Hall area, ward 10
    G.add_node("w", y=43.8097, x=-79.2547)   # Scarborough North centroid, ward 23

    G.add_edge("u", "v", 0, length=10)
    G.add_edge("u", "w", 0, length=40)
    G.add_edge("w", "v", 0, length=40)
    return G


def test_compose_edge_weight_scales_noise_penalty_by_severity():
    attrs = {"length": 50}
    full = compose_edge_weight(attrs, crowding=None, profile={"avoid_noise": 1}, noise="high")
    half = compose_edge_weight(attrs, crowding=None, profile={"avoid_noise": 0.5}, noise="high")

    assert full == 50 + 200  # NOISE_PENALTIES["high"]
    assert half == 50 + 100


def test_compose_edge_weight_without_avoid_noise_ignores_noise_entirely():
    attrs = {"length": 50}
    result = compose_edge_weight(attrs, crowding=None, profile={}, noise="high")
    assert result == 50


def test_apply_profile_weights_stores_noise_component_only_when_requested():
    G = _toy_graph_loud_and_quiet_ward()
    wards = load_wards(WARDS_PATH)
    profile = {"avoid_noise": True}

    apply_profile_weights(G, candidate_rows=[], profile=profile, wards=wards)

    uv_data = G.get_edge_data("u", "v")[0]
    assert "noise_weight" in uv_data
    assert "acc_weight" not in uv_data
    assert "sensory_weight" not in uv_data


def test_find_profile_route_avoids_the_loud_ward_when_noise_matters():
    G = _toy_graph_loud_and_quiet_ward()
    wards = load_wards(WARDS_PATH)
    profile = {"avoid_noise": True}

    path, cost = find_profile_route(G, "u", "v", candidate_rows=[], profile=profile, wards=wards)

    assert path == ["u", "w", "v"]  # longer, but through the real quiet ward


def test_find_profile_route_takes_short_edge_when_noise_not_requested():
    G = _toy_graph_loud_and_quiet_ward()
    wards = load_wards(WARDS_PATH)
    profile = {"avoid_noise": False}

    path, cost = find_profile_route(G, "u", "v", candidate_rows=[], profile=profile, wards=wards)

    assert path == ["u", "v"]
    assert cost == 10
