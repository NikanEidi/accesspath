"""Mapping a lat/lon point to a real Toronto ward, using the City's own
ward-boundary polygons (package "city-wards", AREA_SHORT_CODE = "01".."25").

Kept as its own small module because it's a different kind of lookup than
snapping.py's nearest-point search -- this is "which polygon contains this
point", not "what's the nearest recorded point to this point".
"""

import json

from shapely.geometry import Point, shape


def load_wards(geojson_path):
    """Load ward polygons from a City Wards GeoJSON file into a list of
    (ward_short_code, ward_name, shapely_geometry) tuples.

    Done once per run (like build_spatial_index()), not per point -- the 25
    ward polygons don't change between lookups.
    """
    with open(geojson_path) as f:
        data = json.load(f)

    wards = []
    for feature in data["features"]:
        props = feature["properties"]
        wards.append((
            props["AREA_SHORT_CODE"],
            props["AREA_NAME"],
            shape(feature["geometry"]),
        ))
    return wards


def ward_for_point(lat, lon, wards):
    """Return the (ward_short_code, ward_name) containing (lat, lon), or
    None if the point falls outside all 25 ward polygons (e.g. over water,
    or just outside city limits).

    GeoJSON coordinates are (longitude, latitude), the opposite order from
    the (lat, lon) convention used everywhere else in this project -- easy
    to get backwards, so it's isolated here in one place.
    """
    point = Point(lon, lat)
    for ward_short_code, ward_name, geometry in wards:
        if geometry.contains(point):
            return ward_short_code, ward_name
    return None
