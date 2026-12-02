"""Human-readable, creative place names for Clearwell's node ids.

Clearwell is a synthetic benchmark city (see synthetic_city.py) -- its real
identifiers are grid coordinates like "ot_1_2", which work fine for code but
read as nothing to a person using the app. This module is a pure naming
layer on top: every node id maps to one deterministic, readable name, and
back. It changes nothing about the graph itself -- no new nodes, no changed
routing -- it's purely "what do I call this place".

Names are generated, not hand-typed one by one, so they stay consistent and
collision-free as Clearwell's 126 nodes grow: each grid neighborhood gets
two themed word lists (one per grid axis) long enough that every (row, col)
pair gets a genuinely distinct combination, styled like a real grid city's
cross-streets ("Lantern St & Cobblestone Ave"). The few non-grid
neighborhoods (Dead-End District, Stairs-Only Zone, Disconnected Island)
get their own small, literal name sets matching their actual shape.
"""

# --- Grid neighborhoods: two themed word lists per neighborhood -----------
# List lengths must be >= that neighborhood's row/col count (see
# synthetic_city.py for the real grid sizes: ot 4x4, uq 6x6, ir 3x6,
# rv 5x6, cz 2x5) so every (row, col) gets its own combination, never a
# repeat from wraparound.

_GRID_NEIGHBORHOODS = {
    "ot": {
        "district": "Old Town",
        "avenues": ["Cobblestone", "Lantern", "Chapel", "Guild", "Tanner", "Candlewick"],
        "streets": ["Market", "Abbey", "Wool", "Pewter", "Hearth", "Thatch"],
    },
    "uq": {
        "district": "University Quarter",
        "avenues": ["Scholar", "Lecture", "Archive", "Quadrangle", "Observatory", "Alumni"],
        "streets": ["Ivy", "Beacon", "Founders", "Sage", "Hadley", "Birch"],
    },
    "ir": {
        "district": "Industrial Row",
        "avenues": ["Foundry", "Freight", "Rivet", "Smelter", "Conveyor", "Depot"],
        "streets": ["Boiler", "Ironside", "Gantry", "Culvert", "Furnace", "Dockyard"],
    },
    "rv": {
        "district": "Riverside District",
        "avenues": ["Towpath", "Millrace", "Driftwood", "Heron", "Floodplain", "Weir"],
        "streets": ["Ferry", "Shoal", "Reed", "Causeway", "Backwater", "Estuary"],
    },
    "cz": {
        "district": "Construction Zone",
        "avenues": ["Scaffold", "Rebar", "Detour"],
        "streets": ["Barricade", "Girder", "Hardhat", "Excavation", "Cone"],
    },
}

# --- Non-grid neighborhoods: literal, shape-matched names -----------------

_DEAD_END_SPINE = ["Longacre", "Fenwick", "Garrow", "Pike", "Thornbury"]
_DEAD_END_BRANCH = ["Hollow", "Nook"]

_STAIRS_ONLY_LITERAL = {
    "so_bottom": "Stairfoot Landing, Stairs-Only Zone",
    "so_top": "Stairhead Landing, Stairs-Only Zone",
    "so_ramp_mid": "Ramp Bend, Stairs-Only Zone",
}

_ISLAND_NAMES = ["Driftcay", "Sparrow", "Mossreef", "Farpoint"]


def _grid_name(prefix, row, col):
    theme = _GRID_NEIGHBORHOODS[prefix]
    avenue = theme["avenues"][row]
    street = theme["streets"][col]
    return f"{street} St & {avenue} Ave, {theme['district']}"


def name_for_node(node_id):
    """Return the one creative, human-readable name for a Clearwell node id.

    Raises KeyError for anything not recognized -- never guesses or
    silently falls back to the raw id, so a naming gap surfaces immediately
    as a test failure instead of a confusing placeholder in the app.
    """
    if node_id in _STAIRS_ONLY_LITERAL:
        return _STAIRS_ONLY_LITERAL[node_id]

    parts = node_id.split("_")

    if parts[0] in _GRID_NEIGHBORHOODS and len(parts) == 3:
        row, col = int(parts[1]), int(parts[2])
        return _grid_name(parts[0], row, col)

    if node_id.startswith("de_spine_"):
        i = int(parts[2])
        return f"{_DEAD_END_SPINE[i]} Road, Dead-End District"

    if node_id.startswith("de_branch_"):
        branch, depth = int(parts[2]), int(parts[3])
        return f"{_DEAD_END_BRANCH[branch]} Cul-de-Sac {depth + 1}, Dead-End District"

    if node_id.startswith("di_"):
        i = int(parts[1])
        return f"{_ISLAND_NAMES[i]} Islet, Disconnected Island"

    raise KeyError(f"No name mapping for Clearwell node id: {node_id!r}")


def build_name_maps(graph):
    """Build both directions at once from an actual Clearwell graph, so the
    name set always matches the real nodes -- never a hand-maintained list
    that can silently drift out of sync with synthetic_city.py.

    Returns (id_to_name, name_to_id). Raises ValueError if two different
    node ids ever produced the same name (a real naming-scheme bug, not
    something to paper over).
    """
    id_to_name = {}
    name_to_id = {}
    for node_id in graph.nodes:
        name = name_for_node(node_id)
        if name in name_to_id:
            raise ValueError(
                f"Name collision: {node_id!r} and {name_to_id[name]!r} "
                f"both produced {name!r}"
            )
        id_to_name[node_id] = name
        name_to_id[name] = node_id
    return id_to_name, name_to_id
