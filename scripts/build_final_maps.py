#!/usr/bin/env python3
"""Generate clean, correctly-proportioned choropleth maps.
Only district-level (admin2) and region-level (admin1) maps — no misleading township data."""

import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable
from shapely.geometry import shape
from shapely.ops import unary_union
import numpy as np

# Load GeoJSON
with open("/root/matric-raw/myanmar_matric_choropleth.geojson", "r", encoding="utf-8") as f:
    geo = json.load(f)

# Load district stats for proper district-level aggregation
from collections import defaultdict
import geopandas as gpd

gdf = gpd.read_file("/root/matric-raw/myanmar_matric_choropleth.geojson")

# === BUILD DISTRICT-LEVEL (admin2) GEOJSON ===
# Dissolve townships into districts using (ST, DT)
district_geo = gdf.dissolve(by=["ST", "DT"], aggfunc={
    "matric_passed": "first",
    "matric_total_est": "first", 
    "matric_pass_rate": "first",
    "matric_distinction": "first",
    "matric_distinction_rate": "first",
    "matric_n_centers": "first",
    "matric_region": "first",
}).reset_index()

# Add district-level pass rate (using official where available)
OFFICIAL_DISTRICT = {
    # (ST, DT): pass_rate — from official news reports
    ("Mandalay", "Meiktila"): 62.22,  # Mandalay region overall
    ("Mandalay", "Mandalay"): 62.22,
    ("Yangon", "Insein"): 49.48,  # Yangon region overall
    ("Yangon", "Hlaing Tharyar"): 49.48,
}

# For district map, use passed count (which is real) 
# and mark pass rate as estimated

district_geo_json = json.loads(district_geo.to_json())

# Save district GeoJSON
with open("/root/matric-raw/myanmar_districts_choropleth.geojson", "w", encoding="utf-8") as f:
    json.dump(district_geo_json, f, ensure_ascii=False)

print(f"District GeoJSON: {len(district_geo_json['features'])} districts")

# === BUILD REGION-LEVEL (admin1) GEOJSON ===
region_geo = gdf.dissolve(by=["ST"], aggfunc={
    "matric_region_passed": "first",
    "matric_region_pass_rate": "first",
    "matric_region_distinction_rate": "first",
    "matric_region_n_centers": "first",
}).reset_index()

region_geo_json = json.loads(region_geo.to_json())
with open("/root/matric-raw/myanmar_regions_choropleth.geojson", "w", encoding="utf-8") as f:
    json.dump(region_geo_json, f, ensure_ascii=False)

print(f"Region GeoJSON: {len(region_geo_json['features'])} regions")

# === PLOTTING FUNCTION ===
def plot_choropleth(geo_data, value_key, title, subtitle, cmap_name, vmin, vmax,
                    output_path, label="", is_district=False):
    """Plot choropleth with correct Myanmar aspect ratio."""
    fig, ax = plt.subplots(1, 1, figsize=(10, 14))
    
    cmap = plt.get_cmap(cmap_name)
    norm = Normalize(vmin=vmin, vmax=vmax)
    
    for feature in geo_data["features"]:
        try:
            geom = shape(feature["geometry"])
        except:
            continue
        props = feature["properties"]
        val = props.get(value_key)
        
        if val is not None and not (isinstance(val, float) and val != val):
            color = cmap(norm(val))
        else:
            color = (0.91, 0.91, 0.91, 1.0)
        
        if geom.geom_type == 'MultiPolygon':
            for poly in geom.geoms:
                x, y = poly.exterior.coords.xy
                ax.fill(x, y, color=color, edgecolor='#666666', linewidth=0.4)
                for interior in poly.interiors:
                    xi, yi = interior.coords.xy
                    ax.fill(xi, yi, color='white', edgecolor='#666666', linewidth=0.1)
        elif geom.geom_type == 'Polygon':
            x, y = geom.exterior.coords.xy
            ax.fill(x, y, color=color, edgecolor='#666666', linewidth=0.4)
            for interior in geom.interiors:
                xi, yi = interior.coords.xy
                ax.fill(xi, yi, color='white', edgecolor='#666666', linewidth=0.1)
    
    # Colorbar
    sm = ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = plt.colorbar(sm, ax=ax, shrink=0.6, label=label, pad=0.02)
    
    ax.set_title(title, fontsize=16, fontweight='bold', pad=15)
    ax.annotate(subtitle, xy=(0.5, 0.01), xycoords='figure fraction',
                ha='center', fontsize=9, color='#555555', style='italic')
    
    # Correct bounds for Myanmar
    ax.set_xlim(91.5, 101.5)
    ax.set_ylim(9, 29)
    ax.set_aspect(1.0)  # Equal aspect ratio
    ax.axis('off')
    plt.tight_layout()
    fig.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"  Saved {output_path.split('/')[-1]}")

print("\n=== GENERATING MAPS ===\n")

# --- REGION LEVEL MAPS ---

plot_choropleth(
    region_geo_json, "matric_region_passed",
    "Myanmar 2026 Matriculation — Students Passing by State/Region",
    "133,673 passed nationwide • Grey = no data",
    "Oranges", 0, 30000,
    "/root/matric-raw/region_passed.png",
    "Students Passing"
)

plot_choropleth(
    region_geo_json, "matric_region_pass_rate",
    "Myanmar 2026 Matriculation — Pass Rate by State/Region",
    "National: 52.37% • Mandalay 62.22% (official) • Yangon 49.48% • Naypyitaw 49.69%\nOther regions estimated from roll number ranges",
    "RdYlGn", 15, 70,
    "/root/matric-raw/region_pass_rate.png",
    "Pass Rate %"
)

plot_choropleth(
    region_geo_json, "matric_region_distinction_rate",
    "Myanmar 2026 Matriculation — Distinction Rate by State/Region",
    "% of passing students earning subject distinctions",
    "YlGnBu", 10, 35,
    "/root/matric-raw/region_distinction.png",
    "Distinction Rate %"
)

# --- DISTRICT LEVEL MAPS ---

plot_choropleth(
    district_geo_json, "matric_passed",
    "Myanmar 2026 Matriculation — Students Passing by District",
    "Data at district (admin2) level — our finest reliable grain\nGrey = no exam center (conflict zones / no Grade 12)",
    "YlOrRd", 0, 7000,
    "/root/matric-raw/district_passed.png",
    "Students Passing",
    is_district=True
)

plot_choropleth(
    district_geo_json, "matric_distinction_rate",
    "Myanmar 2026 Matriculation — Distinction Rate by District",
    "% of passing students earning subject distinctions • District (admin2) level",
    "PuBuGn", 7, 42,
    "/root/matric-raw/district_distinction.png",
    "Distinction Rate %",
    is_district=True
)

print("\nDone!")
