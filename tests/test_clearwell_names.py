import pytest

from src.data.synthetic_city import load_clearwell
from src.data.clearwell_names import name_for_node, build_name_maps


def test_every_real_clearwell_node_gets_a_name():
    G = load_clearwell()
    id_to_name, _ = build_name_maps(G)
    assert len(id_to_name) == G.number_of_nodes()


def test_names_are_unique_across_the_real_graph():
    G = load_clearwell()
    id_to_name, name_to_id = build_name_maps(G)
    # Same count both directions -- if any two ids produced the same name,
    # name_to_id would have fewer entries than id_to_name.
    assert len(id_to_name) == len(name_to_id)


def test_round_trip_id_to_name_and_back():
    G = load_clearwell()
    id_to_name, name_to_id = build_name_maps(G)
    for node_id, name in id_to_name.items():
        assert name_to_id[name] == node_id


def test_grid_name_includes_the_real_district():
    assert "Old Town" in name_for_node("ot_0_0")
    assert "University Quarter" in name_for_node("uq_3_2")
    assert "Industrial Row" in name_for_node("ir_1_4")
    assert "Riverside District" in name_for_node("rv_4_5")
    assert "Construction Zone" in name_for_node("cz_1_0")


def test_grid_name_differs_by_row_and_by_column():
    # Same column, different row -> different name.
    assert name_for_node("ot_0_0") != name_for_node("ot_1_0")
    # Same row, different column -> different name.
    assert name_for_node("ot_0_0") != name_for_node("ot_0_1")


def test_non_grid_neighborhoods_get_literal_names():
    assert name_for_node("so_bottom") == "Stairfoot Landing, Stairs-Only Zone"
    assert name_for_node("so_top") == "Stairhead Landing, Stairs-Only Zone"
    assert name_for_node("so_ramp_mid") == "Ramp Bend, Stairs-Only Zone"


def test_dead_end_spine_and_branch_both_named():
    assert "Dead-End District" in name_for_node("de_spine_2")
    assert "Cul-de-Sac" in name_for_node("de_branch_0_1")


def test_disconnected_island_named():
    assert "Disconnected Island" in name_for_node("di_0")


def test_unrecognized_node_id_raises_instead_of_guessing():
    with pytest.raises(KeyError):
        name_for_node("not_a_real_node")
