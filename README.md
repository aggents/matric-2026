# Myanmar 2026 Matriculation Exam Results

**Complete dataset + analysis of the 2025-2026 Myanmar University Entrance Examination.**

- **Source:** result.dme.gov.mm/matric/ (Department of Myanmar Examinations)
- **Total passed:** 133,673 students
- **National pass rate:** 52.37% (133,673 of 255,228 sat)
- **Roll prefix groups:** 255
- **Exam centers:** 864 (mapped)

## Quick Stats

| Region | Passed | Pass Rate | Distinction Rate |
|---|---|---|---|
| Mandalay | 28,393 | 62.22%* | 30.8% |
| Yangon | 23,203 | 49.48%* | 24.4% |
| Naypyitaw | 7,021 | 49.69%* | 23.2% |
| Bago | 14,315 | — | 20.8% |
| Magway | 12,390 | — | 29.5% |
| Ayeyarwady | 16,385 | — | 18.7% |
| Mon | 5,924 | — | 23.8% |
| Kachin | 6,330 | — | 21.0% |
| Shan | 7,998 | — | 21.7% |
| Sagaing | 5,905 | — | 21.9% |
| Tanintharyi | 2,764 | — | 24.0% |
| Kayin | 1,687 | — | 19.4% |
| Rakhine | 820 | — | 28.2% |
| Kayah | 234 | — | 23.5% |
| Chin | 161 | — | 13.0% |

\* Official figures from GNLM. Others estimated from roll number ranges.

## Repository Structure

```
matric-2026/
├── README.md
├── maps/                         # Choropleth maps (PNG + interactive HTML)
│   ├── region_passed.png         # Students passing by region (count)
│   ├── region_pass_rate.png      # Pass rate by region (%)
│   ├── region_distinction.png    # Distinction rate by region (%)
│   ├── district_passed.png       # Students passing by district (count)
│   ├── district_distinction.png  # Distinction rate by district (%)
│   ├── index.html                # Interactive map (hover tooltips)
│   └── map_combined.html         # Interactive map (all-in-one)
├── geojson/                      # For GIS / mapping tools
│   ├── myanmar_regions_choropleth.geojson   # 18 regions (dissolved)
│   └── myanmar_districts_choropleth.geojson # 80 districts (dissolved)
├── data/                         # Processed data
│   ├── region_stats.json         # Region-level summary statistics
│   ├── all_centers.json          # 864 exam centers with location
│   ├── prefix_center_full.json   # Roll prefix → exam centers mapping
│   └── filemap.json              # Roll prefix → JS chunk hash
└── scripts/                      # Extraction + generation pipeline
    ├── download.py               # Fetch raw JS chunks from dme.gov.mm
    ├── build_full_locations.py   # Scrape myanmarexam.org for locations
    ├── rebuild_choropleth.py     # Match to MIMU boundaries, GeoJSON output
    └── build_final_maps.py       # Generate choropleth PNG maps
```

## Maps

### Region Level

![Students Passing](maps/region_passed.png)  
![Pass Rate](maps/region_pass_rate.png)  
![Distinction Rate](maps/region_distinction.png)

### District Level

![Students Passing](maps/district_passed.png)  
![Distinction Rate](maps/district_distinction.png)

### Interactive Maps

Open `maps/index.html` or `maps/map_combined.html` in a browser for hover tooltips showing detailed stats per township.

## Data Granularity

| Level | Available? | Count | Notes |
|---|---|---|---|
| Region/State (admin1) | Yes | 15 | 3 official pass rates, rest estimated |
| District (admin2) | Yes | ~80 | **Finest reliable grain** — this is how the source aggregates |
| Exam Center | Partial | 864 | Know which exist, can't assign students to specific center |
| Township (admin3) | No | 330 | Chunks are keyed by district, not township |

## Methodology

1. **Download** 255 JS chunks from `result.dme.gov.mm/matric/Source_Do_Not_Open/`
2. **Parse** each `var _sd = [...]` — extract student records with roll number, name, distinction
3. **Scrape** `myanmarexam.org` — get exam center location per roll prefix (15 region pages)
4. **Match** our district names to MIMU Myanmar township boundaries (geonode.themimu.info)
5. **Dissolve** township polygons → districts → regions for aggregation
6. **Generate** choropleth maps (matplotlib + folium)

## Architecture Note

The source site uses a clever build-time compilation pattern: a Python script generates 255 content-addressed JS chunks, deployed to Cloudflare Pages (zero backend). See [architecture analysis](<a href="...) in our knowledge repo.</a>

## Re-use

```bash
# Regenerate everything from source
git clone https://github.com/aggents/matric-2026.git
cd scripts/
python3 download.py            # ~255 chunks, ~10 min (polite delays)
python3 build_full_locations.py # Scrape 15 region pages
python3 rebuild_choropleth.py   # Build GeoJSON
python3 build_final_maps.py     # Generate PNG maps
```

## License

Data: public domain (Myanmar government exam results).

Code: MIT.
