#!/usr/bin/env python3
"""Re-scrape myanmarexam.org preserving ALL centers per roll prefix (one-to-many).
Then build full hierarchical location data."""

import json, re, urllib.request, sys
from collections import defaultdict

REGIONS = {
    "ygn": ("ရန်ကုန်တိုင်းဒေသကြီး", "Yangon"),
    "mdy": ("မန္တလေးတိုင်းဒေသကြီး", "Mandalay"),
    "npw": ("နေပြည်တော်", "Naypyitaw"),
    "ayy": ("ဧရာဝတီတိုင်းဒေသကြီး", "Ayeyarwady"),
    "sgg": ("စစ်ကိုင်းတိုင်းဒေသကြီး", "Sagaing"),
    "mgy": ("မကွေးတိုင်းဒေသကြီး", "Magway"),
    "bgo": ("ပဲခူးတိုင်းဒေသကြီး", "Bago"),
    "tni": ("တနင်္သာရီတိုင်းဒေသကြီး", "Tanintharyi"),
    "kcn": ("ကချင်ပြည်နယ်", "Kachin"),
    "kyh": ("ကယားပြည်နယ်", "Kayah"),
    "kyn": ("ကရင်ပြည်နယ်", "Kayin"),
    "chn": ("ချင်းပြည်နယ်", "Chin"),
    "mon": ("မွန်ပြည်နယ်", "Mon"),
    "rke": ("ရခိုင်ပြည်နယ်", "Rakhine"),
    "shn": ("ရှမ်းပြည်နယ်", "Shan"),
}

BASE = "https://www.myanmarexam.org"

# Build comprehensive mapping:
# prefix → list of {region, district, township, center}
# Also: center → {prefix, region, district, township}

prefix_all_centers = defaultdict(list)  # prefix → [center_info, ...]
all_centers = []  # flat list of all centers
center_by_region = defaultdict(list)

total_centers = 0

for code, (name_my, name_en) in REGIONS.items():
    url = f"{BASE}/{code}.html"
    print(f"Fetching {name_en} ({code})...", file=sys.stderr)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
        
        # Parse ALL table rows
        rows = re.findall(
            r'<tr><td>(.*?)</td><td>(.*?)</td><td>(.*?)</td><td>\s*(.*?)\s*</td><td',
            html
        )
        
        region_centers = set()
        for seq, district, center, prefix in rows:
            prefix = prefix.strip()
            district = district.strip()
            center = center.strip()
            
            if not prefix:
                continue
            
            center_info = {
                "region_code": code,
                "region_my": name_my,
                "region_en": name_en,
                "district": district,
                "center": center,
                "prefix": prefix,
                "pdf_url": None,  # could extract but not needed now
            }
            
            prefix_all_centers[prefix].append(center_info)
            
            center_key = f"{name_en}|{district}|{center}"
            if center_key not in region_centers:
                region_centers.add(center_key)
                all_centers.append(center_info)
                center_by_region[name_en].append(center_info)
            
            total_centers += 1
        
        unique_prefixes = len(set(r[3].strip() for r in rows if r[3].strip()))
        print(f"  {len(rows)} center entries, {unique_prefixes} unique prefixes, {len(region_centers)} unique centers", file=sys.stderr)
    except Exception as e:
        print(f"  ERROR: {e}", file=sys.stderr)

print(f"\nTotal center entries: {total_centers}", file=sys.stderr)
print(f"Unique centers: {len(all_centers)}", file=sys.stderr)
print(f"Unique prefixes: {len(prefix_all_centers)}", file=sys.stderr)

# Analyze prefix → center cardinality
prefix_1 = sum(1 for v in prefix_all_centers.values() if len(v) == 1)
prefix_multi = sum(1 for v in prefix_all_centers.values() if len(v) > 1)
max_centers = max(len(v) for v in prefix_all_centers.values())
print(f"1:1 prefix→center: {prefix_1}", file=sys.stderr)
print(f"1:N prefix→center: {prefix_multi}", file=sys.stderr)
print(f"Max centers per prefix: {max_centers}", file=sys.stderr)

# Show distribution of centers per prefix
dist = defaultdict(int)
for v in prefix_all_centers.values():
    dist[len(v)] += 1
print("\nCenters per prefix distribution:", file=sys.stderr)
for k in sorted(dist.keys()):
    print(f"  {k} center(s): {dist[k]} prefixes", file=isinstance(sys.stderr, type(sys.stderr)) and sys.stderr)

# For multi-center prefixes, check if they all share the same district/township
same_district = 0
diff_district = 0
for prefix, centers in prefix_all_centers.items():
    if len(centers) > 1:
        districts = set(c["district"] for c in centers)
        if len(districts) == 1:
            same_district += 1
        else:
            diff_district += 1

print(f"\nMulti-center prefixes:", file=sys.stderr)
print(f"  Same district: {same_district}", file=sys.stderr)
print(f"  Different districts: {diff_district}", file=sys.stderr)

# Save comprehensive mapping
with open("/root/matric-raw/prefix_center_full.json", "w", encoding="utf-8") as f:
    json.dump({
        "prefix_to_centers": {k: v for k, v in prefix_all_centers.items()},
    }, f, ensure_ascii=False, indent=2)

with open("/root/matric-raw/all_centers.json", "w", encoding="utf-8") as f:
    json.dump(all_centers, f, ensure_ascii=False, indent=2)

# === Build enriched student data with full location hierarchy ===
students = json.load(open("/root/matric-raw/all_students.json", encoding="utf-8"))

# For each student, add location using FIRST center for their prefix
# (since we can't distinguish which specific center they're in)
for s in students:
    p = s["roll_prefix"]
    if p in prefix_all_centers and prefix_all_centers[p]:
        # Use first center as representative
        c = prefix_all_centers[p][0]
        s["region_code"] = c["region_code"]
        s["region_en"] = c["region_en"]
        s["region_my"] = c["region_my"]
        s["district"] = c["district"]
        s["center_representative"] = c["center"]
        # How many centers share this prefix?
        s["n_centers_in_prefix"] = len(prefix_all_centers[p])
        # List all centers for this prefix
        s["all_centers"] = [ci["center"] for ci in prefix_all_centers[p]]
    else:
        s["region_code"] = None
        s["region_en"] = None
        s["region_my"] = None
        s["district"] = None
        s["center_representative"] = None
        s["n_centers_in_prefix"] = 0
        s["all_centers"] = []

with open("/root/matric-raw/all_students_full_locations.json", "w", encoding="utf-8") as f:
    json.dump(students, f, ensure_ascii=False, indent=2)

print(f"\nSaved enriched data with full locations.", file=sys.stderr)
