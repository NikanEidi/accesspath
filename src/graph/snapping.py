"""Snapping a real-world (lat, lon) point onto the nearest graph node."""

import math

from geopy.distance import distance
from scipy.spatial import cKDTree

# Meters per degree of latitude -- close enough everywhere on Earth for a
# small-area approximation (it only varies ~0.5% pole to equator).
METERS_PER_DEGREE = 111_320


def nearest_node_id(G, target_latlon, max_distance_m=None):
    """Return the id of G's node closest to target_latlon = (lat, lon).

    Works on any graph whose nodes carry "y" (latitude) and "x" (longitude)
    attributes -- the same convention accessibility_weight() already relies on.

    If max_distance_m is given and even the closest node is farther than
    that, returns None instead of a misleading match -- real-world points
    outside the graph's coverage area (e.g. a Scarborough intersection
    snapped onto a Downtown-Toronto-only graph) would otherwise silently
    "snap" to a node kilometers away.
    """
    best_id = min(
        G.nodes,
        key=lambda node_id: distance(
            target_latlon,
            (G.nodes[node_id]["y"], G.nodes[node_id]["x"])
        ).meters
    )

    if max_distance_m is not None:
        best_distance = distance(
            target_latlon,
            (G.nodes[best_id]["y"], G.nodes[best_id]["x"])
        ).meters
        if best_distance > max_distance_m:
            return None

    return best_id


def nearest_row(target_latlon, candidate_rows, lat_key="latitude", lon_key="longitude",
                 max_distance_m=None):
    """Return the candidate_rows dict closest to target_latlon, or None.

    The reverse direction of nearest_node_id: here the candidates are real
    external data rows (e.g. Toronto pedestrian-volume records), and the
    target is usually a graph node's own (y, x) coordinates -- used to find
    which real-world record, if any, applies to a given graph node.
    """
    if not candidate_rows:
        return None

    best_row = min(
        candidate_rows,
        key=lambda row: distance(target_latlon, (row[lat_key], row[lon_key])).meters
    )

    if max_distance_m is not None:
        best_distance = distance(
            target_latlon, (best_row[lat_key], best_row[lon_key])
        ).meters
        if best_distance > max_distance_m:
            return None

    return best_row


def _project_to_meters(lat, lon, reference_lat, reference_lon):
    """Approximate (lat, lon) as flat (x, y) meters relative to a reference point.

    This is an equirectangular projection: longitude degrees are scaled by
    cos(reference_lat) because a degree of longitude covers less real ground
    the farther you are from the equator, while a degree of latitude is
    treated as a constant width everywhere. Accurate for a small area (a few
    km across, like Downtown Toronto) -- not meant for continent-scale
    distances, where the Earth's curvature would actually matter.
    """
    x = (lon - reference_lon) * math.cos(math.radians(reference_lat)) * METERS_PER_DEGREE
    y = (lat - reference_lat) * METERS_PER_DEGREE
    return (x, y)


def build_spatial_index(candidate_rows, lat_key="latitude", lon_key="longitude"):
    """Build a KD-tree spatial index over candidate_rows for fast nearest-neighbor lookups.

    nearest_row() above checks every single candidate row (O(n) per call) --
    fine for a handful of rows, but apply_sensory_weights() calls it twice
    per edge against all 6,421 real Toronto pedestrian rows, which is what
    made the real-graph run take ~42 minutes (see notes/11). A KD-tree turns
    each lookup into an O(log n) search instead, by pre-sorting the points
    into a tree that lets most of the data be skipped per query.

    cKDTree itself only knows flat Euclidean (x, y) distance, not real
    geodesic lat/lon distance, so every row is first projected onto a local
    flat plane in meters via _project_to_meters(), centered on this data's
    own mean latitude/longitude -- accurate enough for a small area, and it
    means tree distances come back already in meters, with no need to call
    geopy per query.

    Returns a dict carrying everything nearest_row_indexed() needs: the
    tree, the reference lat/lon used for the projection (so a lookup target
    gets projected the same way), and the original candidate_rows (so a
    tree result -- just a position -- can be mapped back to the real row).
    """
    reference_lat = sum(row[lat_key] for row in candidate_rows) / len(candidate_rows)
    reference_lon = sum(row[lon_key] for row in candidate_rows) / len(candidate_rows)

    points = [
        _project_to_meters(row[lat_key], row[lon_key], reference_lat, reference_lon)
        for row in candidate_rows
    ]

    return {
        "tree": cKDTree(points),
        "reference_lat": reference_lat,
        "reference_lon": reference_lon,
        "rows": candidate_rows,
    }


def nearest_row_indexed(target_latlon, index, max_distance_m=None):
    """Like nearest_row(), but uses a prebuilt spatial index (build_spatial_index())
    instead of scanning every candidate row.

    Same behavior/contract as nearest_row() -- returns the closest row, or
    None if it's farther than max_distance_m -- just backed by an O(log n)
    tree query instead of an O(n) scan.
    """
    lat, lon = target_latlon
    point = _project_to_meters(lat, lon, index["reference_lat"], index["reference_lon"])

    distance_m, position = index["tree"].query(point, k=1)

    if max_distance_m is not None and distance_m > max_distance_m:
        return None

    return index["rows"][position]
