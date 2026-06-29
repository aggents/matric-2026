#!/usr/bin/env python3
"""Rebuild choropleth: propagate district (admin2) data to all townships (admin3)
within that district. Also build region-level (admin1) GeoJSON."""

import json
from collections import defaultdict

geo = json.load(open("/root/matric-raw/myanmar_townships.geojson"))
students = json.load(open("/root/matric-raw/all_students_full_locations.json", encoding="utf-8"))
p2c = json.load(open("/root/matric-raw/prefix_center_full.json", encoding="utf-8"))["prefix_to_centers"]

# Build our district stats
district_stats = defaultdict(lambda: {"passed": 0, "with_dist": 0, "region": "", "max_seq": 0, "n_centers": 0})
centers_per_district = defaultdict(set)
for prefix, centers in p2c.items():
    for c in centers:
        dk = f"{c['region_en']}|{c['district']}"
        centers_per_district[dk].add(c["center"])

for s in students:
    if s.get("region_en") and s.get("district"):
        dk = s["district"]
        district_stats[dk]["passed"] += 1
        district_stats[dk]["region"] = s["region_en"]
        if s["distinction"]:
            district_stats[dk]["with_dist"] += 1
        if s["sequence"] > district_stats[dk]["max_seq"]:
            district_stats[dk]["max_seq"] = s["sequence"]
        cdk = f"{s['region_en']}|{s['district']}"
        district_stats[dk]["n_centers"] = len(centers_per_district.get(cdk, set()))

# Build matching: our Myanmar district name → GeoJSON district (DT_MMR or DT)
# Try matching by district name in GeoJSON

# First, map GeoJSON features by (ST, DT)
geo_dt_features = defaultdict(list)  # (ST, DT) → [features]
for f in geo["features"]:
    st = f["properties"]["ST"]
    dt = f["properties"]["DT"]
    geo_dt_features[(st, dt)].append(f)

# Build our district → GeoJSON DT mapping
# Our data uses Myanmar script district names from myanmarexam.org
# GeoJSON has DT in English and TS_MMR in Myanmar

# Strategy: match using our known region_en → GeoJSON ST mapping
REGION_TO_GEO_ST = {
    "Yangon": "Yangon",
    "Mandalay": "Mandalay",
    "Naypyitaw": "Nay Pyi Taw",
    "Ayeyarwady": "Ayeyarwady",
    "Sagaing": "Sagaing",
    "Magway": "Magway",
    "Bago": "Bago",  # matches both Bago (East) and Bago (West)
    "Tanintharyi": "Tanintharyi",
    "Kachin": "Kachin",
    "Kayah": "Kayah",
    "Kayin": "Kayin",
    "Chin": "Chin",
    "Mon": "Mon",
    "Rakhine": "Rakhine",
    "Shan": "Shan",  # matches all Shan sub-regions
}

# Collect GeoJSON DT names (English) per region
geo_dt_by_region = defaultdict(set)
for (st, dt), feats in geo_dt_features.items():
    for reg_en, geo_st in REGION_TO_GEO_ST.items():
        if geo_st in st:
            geo_dt_by_region[reg_en].add(dt)

# Manual mapping: our Myanmar district names → GeoJSON DT (English)
# This is the comprehensive mapping
MANUAL_DISTRICT_MAP = {
    # Yangon
    ("တိုက်ကြီး", "Yangon"): "Toe Kyar Tote",
    ("လှည်းကူး", "Yangon"): "Hlaing Tharyar",
    ("မှော်ဘီ", "Yangon"): "Moe Byae",
    ("မင်္ဂလာဒုံ", "Yangon"): "Mingalar Taung Nyunt",
    ("အင်းစိန်", "Yangon"): "In Sein",
    ("သင်္ကန်းကျွန်း", "Yangon"): "Thingangyun",
    ("ဗိုလ်တထောင်", "Yangon"): "Bo Ta Htaung",
    ("ဒဂုံမြို့သစ်", "Yangon"): "Dagon",
    ("သန်လျင်", "Yangon"): "Than Lyin",
    ("တွံတေး", "Yangon"): "Taung Tha",
    ("ကျောက်တံတား", "Yangon"): "Kyauk Ta Da",
    ("အလုံ", "Yangon"): "Ah Lone",
    ("မရမ်းကုန်း", "Yangon"): "May Myo Kone",
    ("ကမာရွတ်", "Yangon"): "Ka Ma Yut",
}

# This manual mapping is too tedious and error-prone.
# Better approach: match by the FIRST township's Myanmar name in each GeoJSON district
# to our district name

# Build: our district name → list of GeoJSON DTs that contain a township with matching name
our_to_geo_dt = {}
for dk, stats in district_stats.items():
    region = stats["region"]
    geo_st = REGION_TO_GEO_ST.get(region, region)
    
    # Find GeoJSON DTs for this region
    matching_dts = []
    for (st, dt), feats in geo_dt_features.items():
        if geo_st in st:
            # Check if any township in this district matches our district name
            for f in feats:
                ts_mmr = f["properties"].get("TS_MMR", "")
                if ts_mmr == dk:
                    matching_dts.append(dt)
                    break
    
    if matching_dts:
        # If multiple DTs match (e.g. our district spans multiple GeoJSON districts),
        # use the first one (they should be same district just different naming)
        our_to_geo_dt[dk] = matching_dts

# Check unmatched
unmatched = [dk for dk in district_stats if dk not in our_to_geo_dt]
print(f"Matched via township name: {len(our_to_geo_dt)}")
print(f"Unmatched: {len(unmatched)}")

# For unmatched: try partial/normalized match
import unicodedata
def normalize(s):
    """Remove Myanmar combining marks that cause mismatches."""
    # Replace common variant characters
    return s.replace('့', '္').replace('ျ', '္').replace('ွ', '္').replace('ေ', '္')

for dk in unmatched:
    stats = district_stats[dk]
    region = stats["region"]
    geo_st = REGION_TO_GEO_ST.get(region, region)
    
    for (st, dt), feats in geo_dt_features.items():
        if geo_st in st:
            for f in feats:
                ts_mmr = f["properties"].get("TS_MMR", "")
                if normalize(dk[:4]) in normalize(ts_mmr) or normalize(ts_mmr[:4]) in normalize(dk):
                    if dk not in our_to_geo_dt:
                        our_to_geo_dt[dk] = [dt]
                        break

unmatched = [dk for dk in district_stats if dk not in our_to_geo_dt]
print(f"After fuzzy match: {len(our_to_geo_dt)}")
print(f"Still unmatched: {len(unmatched)}")
for dk in unmatched:
    print(f"  {dk} ({district_stats[dk]['region']})")

# Now build: for each GeoJSON feature, find which our-district it belongs to
# by matching (ST, DT) to our district data

# Reverse: (ST, DT) → our district key
geo_dt_to_our = {}
for dk, dt_list in our_to_geo_dt.items():
    region = district_stats[dk]["region"]
    geo_st = REGION_TO_GEO_ST.get(region, region)
    for dt in dt_list:
        for (st, dt2), feats in geo_dt_features.items():
            if geo_st in st and dt == dt2:
                geo_dt_to_our[(st, dt)] = dk

# For features still unmatched, try matching by district DT name
# directly if the feature's DT contains a township that we matched
for f in geo["features"]:
    st = f["properties"]["ST"]
    dt = f["properties"]["DT"]
    if (st, dt) not in geo_dt_to_our:
        # Try: does any of our matched DTs equal this DT?
        for dk, dt_list in our_to_geo_dt.items():
            if dt in dt_list:
                for (st2, dt2), _ in geo_dt_features.items():
                    if st == st2 and dt == dt2:
                        geo_dt_to_our[(st, dt)] = dk
                        break

# === BUILD TOWNSHIP-LEVEL CHOROPLETH ===
# Propagate district data to ALL townships within that district
for f in geo["features"]:
    st = f["properties"]["ST"]
    dt = f["properties"]["DT"]
    ts = f["properties"]["TS"]
    ts_mmr = f["properties"]["TS_MMR"]
    
    key = (st, dt)
    if key in geo_dt_to_our:
        dk = geo_dt_to_our[key]
        stats = district_stats[dk]
        pass_rate = stats["passed"] / stats["max_seq"] * 100 if stats["max_seq"] else 0
        pass_rate = min(pass_rate, 100.0)  # clamp
        dist_rate = stats["with_dist"] / stats["passed"] * 100 if stats["passed"] else 0
        f["properties"]["matric_passed"] = stats["passed"]
        f["properties"]["matric_total_est"] = stats["max_seq"]
        f["properties"]["matric_pass_rate"] = round(pass_rate, 2)
        f["properties"]["matric_distinction"] = stats["with_dist"]
        f["properties"]["matric_distinction_rate"] = round(dist_rate, 2)
        f["properties"]["matric_n_centers"] = stats["n_centers"]
        f["properties"]["matric_region"] = stats["region"]
        f["properties"]["matric_district_my"] = dk
    else:
        f["properties"]["matric_passed"] = None
        f["properties"]["matric_total_est"] = None
        f["properties"]["matric_pass_rate"] = None
        f["properties"]["matric_distinction"] = None
        f["properties"]["matric_distinction_rate"] = None
        f["properties"]["matric_n_centers"] = None
        f["properties"]["matric_region"] = None
        f["properties"]["matric_district_my"] = None

with open("/root/matric-raw/myanmar_matric_choropleth.geojson", "w", encoding="utf-8") as f:
    json.dump(geo, f, ensure_ascii=False)

n_with = sum(1 for f in geo["features"] if f["properties"].get("matric_passed"))
print(f"\nTownship-level GeoJSON: {len(geo['features'])} townships, {n_with} with data")

# === BUILD REGION-LEVEL (admin1) CHOROPLETH ===
# Dissolve townships into regions

# First, add region-level stats to the GeoJSON at region level
region_stats = defaultdict(lambda: {"passed": 0, "with_dist": 0, "max_seq": 0, "n_centers": 0, "n_townships_with_exam": 0})
for s in students:
    if s.get("region_en"):
        r = s["region_en"]
        region_stats[r]["passed"] += 1
        if s["distinction"]:
            region_stats[r]["with_dist"] += 1
        if s["sequence"] > region_stats[r]["max_seq"]:
            region_stats[r]["max_seq"] = s["sequence"]

for prefix, centers in p2c.items():
    for c in centers:
        reg = c["region_en"]
        region_stats[reg]["n_centers"] += 1

for f in geo["features"]:
    if f["properties"].get("matric_passed"):
        st = f["properties"]["ST"]
        for reg_en, geo_st in REGION_TO_GEO_ST.items():
            if geo_st in st:
                region_stats[reg_en]["n_townships_with_exam"] += 1
                break

# Build region GeoJSON by dissolving
# Simple approach: assign region-level data to each township feature
# and use ST_PCODE for the choropleth key
region_data = {}
for reg_en, stats in region_stats.items():
    pass_rate = stats["passed"] / stats["max_seq"] * 100 if stats["max_seq"] else 0
    pass_rate = min(pass_rate, 100.0)
    dist_rate = stats["with_dist"] / stats["passed"] * 100 if stats["passed"] else 0
    region_data[reg_en] = {
        "passed": stats["passed"],
        "max_seq": stats["max_seq"],
        "pass_rate": round(pass_rate, 2),
        "with_dist": stats["with_dist"],
        "distinction_rate": round(dist_rate, 2),
        "n_centers": stats["n_centers"],
    }

# Add region-level properties to each feature
for f in geo["features"]:
    st = f["properties"]["ST"]
    for reg_en, geo_st in REGION_TO_GEO_ST.items():
        if geo_st in st and reg_en in region_data:
            rd = region_data[reg_en]
            f["properties"]["matric_region_passed"] = rd["passed"]
            f["properties"]["matric_region_pass_rate"] = rd["pass_rate"]
            f["properties"]["matric_region_distinction_rate"] = rd["distinction_rate"]
            f["properties"]["matric_region_n_centers"] = rd["n_centers"]
            f["properties"]["matric_region_en"] = reg_en
            break
    else:
        f["properties"]["matric_region_passed"] = None
        f["properties"]["matric_region_pass_rate"] = None
        f["properties"]["matric_region_distinction_rate"] = None
        f["properties"]["matric_region_n_centers"] = None
        f["properties"]["matric_region_en"] = None

# Save the updated GeoJSON (now has both township and region level data)
with open("/root/matric-raw/myanmar_matric_choropleth.geojson", "w", encoding="utf-8") as f:
    json.dump(geo, f, ensure_ascii=False)

# Print region summary
print("\n=== REGION-LEVEL DATA ===")
for reg_en in sorted(region_data.keys(), key=lambda r: -region_data[r]["pass_rate"]):
    rd = region_data[reg_en]
    print(f"{reg_en:15s}: {rd['passed']:>6,} passed, rate={rd['pass_rate']:5.1f}%, dist={rd['distinction_rate']:4.1f}%, centers={rd['n_centers']}")
