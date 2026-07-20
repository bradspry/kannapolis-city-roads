"""
Draws a PNG map of city-maintained roads in Kannapolis, NC.

In North Carolina, NCDOT maintains interstates, US routes, NC routes, and
secondary state roads. Cities are responsible for local streets built within
their incorporated limits. This script fetches the city limits from NCDOT's
Powell Bill boundary layer and approximates the maintenance split using OSM
highway classification tags.

Dependencies:
    pip install -r requirements.txt
"""

import math
import requests
import osmnx as ox
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.lines as mlines
import contextily as ctx
import pandas as pd
from shapely.geometry import shape

PLACE = "Kannapolis, North Carolina, USA"
OUTPUT = "kannapolis_city_roads.png"

# Cities file this boundary with NCDOT under the Powell Bill Program to
# define which streets qualify for state-shared maintenance funding, so it's
# more current/complete than OSM's admin relation (which omits several
# annexed parcels, e.g. the Club at Irish Creek pocket near Lake Kannapolis).
BOUNDARY_URL = (
    "https://gis11.services.ncdot.gov/arcgis/rest/services/"
    "NCDOT_CityBdy_Poly/MapServer/0/query"
)
BOUNDARY_NAME = "KANNAPOLIS"


def fetch_city_boundary(name):
    """Fetch a city's Powell Bill boundary polygon from NCDOT's ArcGIS service."""
    params = {
        "where": f"MunicipalBoundaryNameUpperCase = '{name}'",
        "outFields": "*",
        "f": "geojson",
    }
    resp = requests.get(BOUNDARY_URL, params=params, timeout=30)
    resp.raise_for_status()
    features = resp.json()["features"]
    if not features:
        raise ValueError(f"No boundary found for {name!r}")
    return shape(features[0]["geometry"])

# NCDOT-maintained highway types in NC
STATE_TYPES = {
    "motorway", "motorway_link",
    "trunk", "trunk_link",
    "primary", "primary_link",
    "secondary", "secondary_link",
}

# Types worth labeling (most visible / navigable roads)
LABEL_TYPES = {"motorway", "trunk", "primary", "secondary", "tertiary"}

# highway tags that are not public streets at all
SKIP_TYPES = {"service", "footway", "cycleway", "path", "pedestrian", "steps"}


def normalize_highway(val):
    """Return an OSM highway tag (str or list) as a set of type strings."""
    if isinstance(val, list):
        return {str(v).strip() for v in val}
    return {str(val).strip()}


def is_state(val):
    """True if the highway tag matches an NCDOT-maintained road type."""
    return bool(normalize_highway(val) & STATE_TYPES)


def is_skip(val):
    """True if the highway tag is not a public street (path, footway, etc.)."""
    return bool(normalize_highway(val) & SKIP_TYPES)


def extract_name(val):
    """Return a single name string from an OSM name field (str, list, or NaN)."""
    if val is None:
        return None
    if isinstance(val, float) and math.isnan(val):
        return None
    if isinstance(val, list):
        return val[0] if val else None
    return str(val).strip() or None


def road_angle(geom):
    """Rotation angle (degrees) that follows the overall direction of a line."""
    coords = list(geom.coords)
    if len(coords) < 2:
        return 0
    x0, y0 = coords[0]
    x1, y1 = coords[-1]
    angle = math.degrees(math.atan2(y1 - y0, x1 - x0))
    if angle > 90:
        angle -= 180
    elif angle < -90:
        angle += 180
    return angle


def build_label_points(edges_wm, highway_filter):
    """
    For each unique road name among edges matching highway_filter, pick the
    longest segment and return (x, y, name, angle) label tuples.
    """
    mask = edges_wm["highway"].apply(
        lambda v: bool(normalize_highway(v) & highway_filter)
    )
    candidates = edges_wm[mask].copy()
    candidates["_name"] = candidates["name"].apply(extract_name)
    candidates = candidates[candidates["_name"].notna()]
    candidates["_len"] = candidates.geometry.length

    labels = []
    for name, group in candidates.groupby("_name"):
        row = group.loc[group["_len"].idxmax()]
        mid = row.geometry.interpolate(0.5, normalized=True)
        angle = road_angle(row.geometry)
        labels.append((mid.x, mid.y, name, angle))
    return labels


def main():
    """Fetch the Kannapolis road network, classify it, and render the map PNG."""
    print(f"Fetching Powell Bill city boundary for {BOUNDARY_NAME} …")
    boundary = fetch_city_boundary(BOUNDARY_NAME)

    print(f"Fetching road network for {PLACE} …")
    G = ox.graph_from_polygon(boundary, network_type="drive", retain_all=True, simplify=True)
    nodes, edges = ox.graph_to_gdfs(G)
    print(f"  Total edges: {len(edges)}")

    mask_state = edges["highway"].apply(is_state)
    mask_skip  = edges["highway"].apply(is_skip)

    city_roads  = edges[~mask_state & ~mask_skip]
    state_roads = edges[mask_state]
    print(f"  City-maintained : {len(city_roads)}")
    print(f"  State-maintained: {len(state_roads)}")

    # Reproject to Web Mercator for tile basemap alignment
    city_roads_wm  = city_roads.to_crs(epsg=3857)
    state_roads_wm = state_roads.to_crs(epsg=3857)

    # ── Figure ───────────────────────────────────────────────────────────────
    BG       = "#0d1117"
    CITY_C   = "#58a6ff"
    STATE_C  = "#e06c75"   # warm red so major roads pop against the basemap
    LABEL_C  = "#ffffff"
    TITLE_C  = "#e6edf3"
    SHADOW_C = "#000000"

    fig, ax = plt.subplots(figsize=(18, 18), facecolor=BG)
    ax.set_facecolor(BG)

    # Plot roads first so matplotlib sets the axes extent from the road bounds,
    # then add the basemap (contextily uses the current extent to pick tiles).
    if not state_roads_wm.empty:
        state_roads_wm.plot(ax=ax, color=STATE_C, linewidth=1.4, alpha=0.85, zorder=2)
    city_roads_wm.plot(ax=ax, color=CITY_C, linewidth=0.8, alpha=0.85, zorder=3)

    print("Fetching basemap tiles …")
    ctx.add_basemap(
        ax,
        source=ctx.providers.CartoDB.DarkMatter,
        zoom=14,
        zorder=1,
    )

    # ── Road labels ──────────────────────────────────────────────────────────
    print("Placing road labels …")
    all_edges_wm = edges.to_crs(epsg=3857)

    label_pts = build_label_points(all_edges_wm, LABEL_TYPES)
    for x, y, name, angle in label_pts:
        # Shadow stroke for readability over the basemap
        ax.annotate(
            name, xy=(x, y),
            rotation=angle, rotation_mode="anchor",
            fontsize=7, fontweight="bold",
            color=SHADOW_C, ha="center", va="center",
            zorder=4,
            annotation_clip=True,
            bbox=dict(boxstyle="round,pad=0.1", fc=SHADOW_C, ec="none", alpha=0.45),
        )
        ax.annotate(
            name, xy=(x, y),
            rotation=angle, rotation_mode="anchor",
            fontsize=7, fontweight="bold",
            color=LABEL_C, ha="center", va="center",
            zorder=5,
            annotation_clip=True,
        )

    print(f"  Labeled {len(label_pts)} named roads")

    # ── Legend ───────────────────────────────────────────────────────────────
    handles = [
        mlines.Line2D([], [], color=CITY_C,  linewidth=2,
                      label=f"City-maintained  ({len(city_roads_wm):,} segments)"),
        mlines.Line2D([], [], color=STATE_C, linewidth=2,
                      label=f"State-maintained / NCDOT  ({len(state_roads_wm):,} segments)"),
    ]
    ax.legend(
        handles=handles,
        loc="lower right",
        framealpha=0.45,
        facecolor="#161b22",
        edgecolor="#30363d",
        labelcolor=TITLE_C,
        fontsize=11,
    )

    ax.set_title(
        "City-Maintained Roads — Kannapolis, NC",
        color=TITLE_C, fontsize=20, fontweight="bold", pad=14,
    )
    ax.annotate(
        "Basemap © CartoDB / OpenStreetMap contributors  |  Road data: OpenStreetMap  |  "
        "City boundary: NCDOT Powell Bill Program",
        xy=(0.5, 0.005), xycoords="axes fraction",
        ha="center", fontsize=8, color="#8b949e",
    )

    ax.set_axis_off()
    plt.tight_layout(pad=0.5)
    fig.savefig(OUTPUT, dpi=180, bbox_inches="tight", facecolor=BG)
    print(f"\nSaved → {OUTPUT}")


if __name__ == "__main__":
    main()
