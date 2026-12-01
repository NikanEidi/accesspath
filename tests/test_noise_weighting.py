import networkx as nx

from src.graph.ward_lookup import load_wards, ward_for_point
from src.graph.noise_weighting import (
    noise_level,
    edge_noise,
    noise_weight,
    NOISE_PENALTIES,
)
from data.ward_noise_complaints import average_noise_complaints

WARDS_PATH = "data/wards-4326.geojson"


def test_load_wards_returns_all_25_real_toronto_wards():
    wards = load_wards(WARDS_PATH)
    assert len(wards) == 25


def test_ward_for_point_matches_a_known_real_landmark():
    # CN Tower is a real, well-known point inside the real Spadina-Fort York
    # ward boundary -- a sanity check against the actual polygon data, not
    # a hand-picked synthetic point.
    wards = load_wards(WARDS_PATH)
    match = ward_for_point(43.6426, -79.3871, wards)
    assert match is not None
    ward_short_code, ward_name = match
    assert ward_short_code == "10"
    assert ward_name == "Spadina-Fort York"


def test_ward_for_point_returns_none_outside_toronto():
    wards = load_wards(WARDS_PATH)
    # Over Lake Ontario, well south of any ward polygon.
    assert ward_for_point(43.30, -79.40, wards) is None


def test_average_noise_complaints_covers_all_25_wards():
    averages = average_noise_complaints()
    assert len(averages) == 25
    # Ward 10 (Spadina-Fort York) is the real top-complaint ward in the
    # source report -- its average must be the highest, not just "a number".
    assert averages["10"] == max(averages.values())


def test_noise_level_is_high_for_the_known_busiest_ward():
    wards = load_wards(WARDS_PATH)
    averages = average_noise_complaints()
    assert noise_level(43.6426, -79.3871, wards, averages) == "high"


def test_noise_level_none_when_point_outside_all_wards():
    wards = load_wards(WARDS_PATH)
    averages = average_noise_complaints()
    assert noise_level(43.30, -79.40, wards, averages) is None


def test_edge_noise_uses_whichever_endpoint_resolves():
    # One endpoint real (CN Tower), one deliberately outside every ward --
    # edge_noise should still return the real match rather than discarding
    # it just because the OTHER endpoint had none.
    wards = load_wards(WARDS_PATH)
    G = nx.MultiDiGraph()
    G.add_node("real_point", y=43.6426, x=-79.3871)
    G.add_node("over_the_lake", y=43.30, x=-79.40)
    G.add_edge("real_point", "over_the_lake", 0, length=100)

    assert edge_noise(G, "real_point", "over_the_lake", wards) == "high"


def test_edge_noise_none_when_neither_endpoint_resolves():
    wards = load_wards(WARDS_PATH)
    G = nx.MultiDiGraph()
    G.add_node("a", y=43.30, x=-79.40)
    G.add_node("b", y=43.31, x=-79.41)
    G.add_edge("a", "b", 0, length=100)

    assert edge_noise(G, "a", "b", wards) is None


# --- noise_weight -------------------------------------------------------

def test_noise_weight_matches_penalty_table_with_no_road_type():
    attrs = {"length": 50}
    assert noise_weight(attrs, "high") == 50 + NOISE_PENALTIES["high"]
    assert noise_weight(attrs, "low") == 50 + NOISE_PENALTIES["low"]
    assert noise_weight(attrs, None) == 50  # unresolved -> no penalty, not a guess


def test_noise_weight_adds_a_small_nudge_for_busy_road_types():
    attrs = {"length": 50}
    quiet = noise_weight(attrs, "low", road_type="residential")
    busy = noise_weight(attrs, "low", road_type="primary")
    assert busy > quiet


def test_noise_weight_handles_osmnx_list_valued_highway_tag():
    # osmnx sometimes stores "highway" as a list, e.g. ["primary", "secondary"]
    # -- must not crash on an unhashable dict key.
    attrs = {"length": 50}
    result = noise_weight(attrs, "low", road_type=["primary", "secondary"])
    assert result == 50 + NOISE_PENALTIES["low"] + 10  # uses the first entry
