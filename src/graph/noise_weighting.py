"""Noise-aware weighting -- a second sensory dimension alongside crowding
(sensory_weighting.py), kept in its own module because its real data has a
fundamentally different shape: a ward-level bucket (coarse, polygon-based),
not a point-level nearest-match like crowding's pedestrian-volume data.

See notes/15 for why noise couldn't use the same point-snapping approach as
crowding, and why a model trained on ward-level labels can't manufacture
point-level accuracy that the real data doesn't have.
"""

from src.graph.ward_lookup import ward_for_point
from data.ward_noise_complaints import average_noise_complaints

# Real quartile boundaries (25th/75th percentile) over the 25 wards' average
# 2020-2023 noise-complaint counts (see data/ward_noise_complaints.py).
NOISE_BINS = [-1, 412, 803.25, float("inf")]
NOISE_LABELS = ["low", "medium", "high"]

# Same penalty scale as CROWDING_PENALTIES (sensory_weighting.py) -- noise is
# also a preference to avoid, not a hard physical barrier, so it stays well
# below accessibility_weight()'s 1000-point wall penalties.
NOISE_PENALTIES = {"low": 0, "medium": 20, "high": 200}

# A small, real-data-grounded nudge for within-ward differentiation: busier
# OSM road classes correlate with more traffic noise than a quiet residential
# street, even inside the same ward. Deliberately small relative to the ward
# bucket penalty above -- this is a secondary correction, not a replacement
# for the real ward-level signal, and never claims point-level precision on
# its own.
ROAD_TYPE_NOISE_NUDGE = {
    "motorway": 15, "trunk": 15,
    "primary": 10, "primary_link": 10,
    "secondary": 5, "secondary_link": 5,
}


def noise_level(lat, lon, wards, ward_noise_averages):
    """Return the noise bucket ("low"/"medium"/"high") for a point, or None
    if the point falls outside every ward polygon (e.g. over water).
    """
    match = ward_for_point(lat, lon, wards)
    if match is None:
        return None
    ward_short_code, _ward_name = match
    avg_complaints = ward_noise_averages.get(ward_short_code)
    if avg_complaints is None:
        return None

    import pandas as pd
    bucket = pd.cut([avg_complaints], bins=NOISE_BINS, labels=NOISE_LABELS)
    return bucket[0]


def edge_noise(G, u, v, wards, ward_noise_averages=None):
    """Return the noise level for edge (u, v), or None if the edge has no
    real ward match at all.

    Uses the edge's MIDPOINT, not its two endpoints, to pick a ward -- the
    right representative point for ward-level data. Averaging the two
    endpoints' ward averages (the way crowding averages its two endpoints,
    module 11) would be wrong here: a short real edge's two endpoints are
    almost always in the same ward anyway, but a long edge that genuinely
    crosses a ward boundary would get its noise level dragged toward
    whichever endpoint's ward happens to be more extreme, rather than
    reflecting where most of the edge actually sits. The midpoint is simply
    "where the edge mostly is."

    Falls back to checking each endpoint individually only if the midpoint
    itself resolves to no ward at all (e.g. the edge straddles open water).
    """
    if ward_noise_averages is None:
        ward_noise_averages = average_noise_complaints()

    u_lat, u_lon = G.nodes[u]["y"], G.nodes[u]["x"]
    v_lat, v_lon = G.nodes[v]["y"], G.nodes[v]["x"]

    mid_level = noise_level((u_lat + v_lat) / 2, (u_lon + v_lon) / 2, wards, ward_noise_averages)
    if mid_level is not None:
        return mid_level

    u_level = noise_level(u_lat, u_lon, wards, ward_noise_averages)
    v_level = noise_level(v_lat, v_lon, wards, ward_noise_averages)
    return u_level if u_level is not None else v_level


def noise_weight(attrs, noise, road_type=None):
    """Turn an edge's attrs, its ward-level noise bucket, and (optionally)
    its OSM road type into a real routing weight.

    Mirrors accessibility_weight()/sensory_weight()'s shape (base length +
    penalty), kept on its own weight attribute, combined later by a profile
    -- never blended into the crowding weight, even though both are
    "sensory" dimensions, so a route decision can still say which one
    mattered.
    """
    base = attrs.get("length", 1)
    penalty = NOISE_PENALTIES.get(noise, 0)

    # osmnx sometimes stores "highway" as a list when OSM tagged a way with
    # multiple road classes -- take the first (its primary classification)
    # rather than letting an unhashable list reach dict.get().
    if isinstance(road_type, list):
        road_type = road_type[0] if road_type else None
    penalty += ROAD_TYPE_NOISE_NUDGE.get(road_type, 0)

    return base + penalty
