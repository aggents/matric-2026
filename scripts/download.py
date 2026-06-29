#!/usr/bin/env python3
"""Download all JS data chunks from result.dme.gov.mm/matric/ and merge into one JSON file."""

import json, re, os, urllib.request, sys, time

BASE = "https://result.dme.gov.mm/matric"
OUT_DIR = "/root/matric-raw"
os.makedirs(OUT_DIR, exist_ok=True)

# 1. Fetch main page and extract fileMap
print("Fetching main page...", file=sys.stderr)
req = urllib.request.Request(BASE + "/", headers={"User-Agent": "Mozilla/5.0"})
html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")

# Extract fileMap
m = re.search(r'const fileMap\s*=\s*\{(.*?)\};', html, re.DOTALL)
if not m:
    print("ERROR: fileMap not found", file=sys.stderr)
    sys.exit(1)

pairs = re.findall(r'"([^"]+)":\s*"([a-f0-9]+)"', m.group(1))
filemap = {k: v for k, v in pairs}
print(f"Found {len(filemap)} roll-prefix groups", file=sys.stderr)

# 2. Save fileMap
with open(f"{OUT_DIR}/filemap.json", "w", encoding="utf-8") as f:
    json.dump(filemap, f, ensure_ascii=False, indent=2)

# 3. Download each JS chunk
all_records = []
errors = []
for i, (prefix, fid) in enumerate(filemap.items()):
    url = f"{BASE}/Source_Do_Not_Open/{fid}.js"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        data = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
        
        # Extract the array: var _sd = [[...]];
        m2 = re.search(r'var\s+_sd\s*=\s*(\[\s*\[.*?\]\s*\]);', data, re.DOTALL)
        if m2:
            records = json.loads(m2.group(1))
            for rec in records:
                # rec = [seq_num, name, subjects_or_0]
                all_records.append({
                    "roll_prefix": prefix,
                    "roll_prefix_hash": fid,
                    "sequence": rec[0],
                    "name": rec[1],
                    "distinction": rec[2] if rec[2] != 0 else None
                })
            print(f"  [{i+1}/{len(filemap)}] {prefix} ({fid}): {len(records)} records", file=sys.stderr)
        else:
            errors.append(f"{prefix}: no _sd found")
            print(f"  [{i+1}/{len(filemap)}] {prefix} ({fid}): NO _sd FOUND", file=sys.stderr)
    except Exception as e:
        errors.append(f"{prefix}: {e}")
        print(f"  [{i+1}/{len(filemap)}] {prefix} ({fid}): ERROR {e}", file=sys.stderr)
    
    # Small delay to be polite
    if (i+1) % 10 == 0:
        time.sleep(0.2)

# 4. Save merged data
with open(f"{OUT_DIR}/all_students.json", "w", encoding="utf-8") as f:
    json.dump(all_records, f, ensure_ascii=False, indent=2)

# 5. Also save as CSV
import csv
with open(f"{OUT_DIR}/all_students.csv", "w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=["roll_prefix", "roll_prefix_hash", "sequence", "name", "distinction"])
    writer.writeheader()
    writer.writerows(all_records)

print(f"\nDone!", file=sys.stderr)
print(f"Total records: {len(all_records)}", file=sys.stderr)
print(f"Errors: {len(errors)}", file=sys.stderr)
if errors:
    for e in errors:
        print(f"  - {e}", file=sys.stderr)
print(f"Output: {OUT_DIR}/all_students.json & all_students.csv", file=sys.stderr)
