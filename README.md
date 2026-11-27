# TerraLens AgGIS 🛰️🌾
> **Zero-Hardware Satellite Precision Farming & Autonomous Yield-Risk Engine**

[![License: MIT](https://img.shields.io/badge/License-MIT-emerald.svg)](https://opensource.org/licenses/MIT)
[![Satellite: Copernicus Sentinel-2](https://img.shields.io/badge/Satellite-Copernicus%20Sentinel--2B-blue.svg)](https://dataspace.copernicus.eu/)
[![Framework: Next.js 15](https://img.shields.io/badge/Frontend-Next.js%2015-black.svg)](https://nextjs.org/)
[![Backend: FastAPI](https://img.shields.io/badge/Backend-FastAPI%20Python-009688.svg)](https://fastapi.tiangolo.com/)
[![Geospatial: Rasterio & NumPy](https://img.shields.io/badge/Geospatial-Rasterio%20%26%20NumPy-orange.svg)](https://rasterio.readthedocs.io/)
a
---

## 📌 Executive Summary

Every year, mid-sized farmers lose **up to 30% of their crop yields** to undetected irrigation leaks, sub-surface drip chokes, and nutrient deficiencies. Today, precision agriculture solutions are locked behind **\$20,000+ hardware installations** (IoT soil sensors, dedicated multispectral drones, and proprietary enterprise paywalls).

**TerraLens AgGIS** democratizes precision agriculture with a **zero-hardware, browser-based GIS platform**. Powered by free public Earth Observation satellites (ESA Copernicus Sentinel-2 and NASA Landsat), TerraLens allows growers to draw field boundaries, calculate multi-spectral crop vigor indices (NDVI/NDWI), detect water-stress anomalies up to 14 days before visible leaf discoloration occurs, and generate tractor-ready variable-rate prescription files.

---

## 🌟 Key Features

* **📐 Vector Field Plotting & Boundary Measurement**:
  * Click-to-draw polygon plotting with vertex coordinates (P1–P5) and real-time edge length measurement in meters.
  * Standard CRS reprojection support (`EPSG:4326 WGS84` & `EPSG:32610 UTM Zone 10N`).
* **🛰️ Automated Multispectral Index Computation**:
  * **NDVI (Normalized Difference Vegetation Index)**: Measures photosynthetic canopy density and biomass vigor.
  * **NDWI (Normalized Difference Water Index)**: Measures internal leaf water content to detect drought stress before wilting occurs.
* **🚜 Equipment Guidance Tramlines (AB Lines)**:
  * Overlays parallel 12m equipment passes across farm parcels for optimized sprayer, seeder, and combine navigation.
* **📍 Field Scouting Pins**:
  * Drop geo-tagged scouting markers on anomalies (`Pin #01: Drip Line Deficit`, `Pin #02: Nutrient Lag`) synced directly to mobile devices.
* **📊 Zonal Classification & Prescription Export**:
  * Auto-clusters parcel acreage into discrete management zones (Zone 1: Optimal > 0.75, Zone 2: Moderate, Zone 3: Caution, Zone 4: Severe Stress).
  * One-click export to machine-ready formats: **ESRI Shapefile (.SHP)**, **GeoJSON**, and **ISO-XML / ISOBUS** for tractor terminals.

---

## 🔬 Scientific Methodology

Healthy vegetation absorbs red light for photosynthesis while strongly reflecting Near-Infrared (NIR) radiation due to the cellular structure of healthy mesophyll leaves. Stressed vegetation does the opposite.

### 1. Normalized Difference Vegetation Index (NDVI)
$$\text{NDVI} = \frac{\text{Band 8 (NIR)} - \text{Band 4 (Red)}}{\text{Band 8 (NIR)} + \text{Band 4 (Red)}}$$
* **$> 0.75$**: Dense, optimal canopy vigor (High biomass)
* **$0.45 - 0.75$**: Moderate vegetative growth
* **$< 0.45$**: Severe vegetative stress / canopy thinning

### 2. Normalized Difference Water Index (NDWI)
$$\text{NDWI} = \frac{\text{Band 8 (NIR)} - \text{Band 11 (SWIR)}}{\text{Band 8 (NIR)} + \text{Band 11 (SWIR)}}$$
* Detects sub-surface irrigation choke-points days before plants experience irreversible cellular wilting.

---

## 🏗️ System Architecture

```
[ User Browser / Next.js Client ]
       │  (1) Draws parcel polygon & submits GeoJSON
       ▼
[ Python / FastAPI Backend ]
       │  (2) Queries public SpatioTemporal Asset Catalog (STAC API)
       ▼
[ Copernicus Data Space / AWS Earth Search ]
       │  (3) Downloads Sentinel-2 Level-2A BOA Reflectance (B04, B08, B11)
       ▼
[ Geospatial Engine (Rasterio + NumPy) ]
       │  (4) Clips raster to polygon, computes NDVI/NDWI arrays, & clusters zones
       ▼
[ Automated Agronomic Diagnostic ]
       │  (5) Generates financial yield-risk assessment & anomaly coordinates
       ▼
[ Frontend GIS Map Canvas ] ──▶ Displays vector boundary, AB lines, & export options
```

---

## 💻 Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend UI** | **Next.js 15 (React 19)**, **Tailwind CSS**, **Lucide Icons** |
| **Geospatial Canvas** | **Mapbox GL JS** / **OpenLayers**, **SVG Vector Rendering** |
| **Backend API** | **FastAPI (Python 3.11+)**, **Uvicorn** |
| **Raster Processing** | **Rasterio**, **Shapely**, **GeoPandas**, **NumPy** |
| **Satellite Data Source**| **Copernicus Sentinel-2 Level-2A (ESA)** & **AWS Earth Search STAC API** |
| **File Standards** | **GeoJSON**, **ESRI Shapefile (.SHP)**, **GeoTIFF**, **ISO-XML** |

---

## 🚀 Quickstart Guide

### Prerequisites
* **Node.js**: v18.0.0 or higher
* **Python**: v3.10 or higher
* **GDAL** (optional, recommended for local raster processing)

### 1. Clone & Setup Repository
```bash
git clone https://github.com/your-team/terralens-aggis.git
cd terralens-aggis
```

### 2. Backend Setup (FastAPI & Geospatial Engine)
```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

pip install fastapi uvicorn rasterio shapely geopandas numpy pystac-client requests

# Run backend development server
uvicorn main:app --reload --port 8000
```

### 3. Frontend Setup (Next.js & GIS Canvas)
```bash
cd ../frontend
npm install

# Run frontend development server
npm run dev
```
Open [http://localhost:3000](http://localhost:3000) in your browser.

---

## 🎯 2-Minute Hackathon Demo Script

* **0:00 - 0:30 (The Hook)**:
  > *"Every season, family farms lose up to \$30,000 to hidden irrigation failures. Enterprise precision ag systems cost tens of thousands in hardware. We built TerraLens: zero-hardware precision agriculture powered entirely by public orbiters."*
* **0:30 - 1:15 (Live Map Plotting)**:
  * Select or draw a parcel over Salinas Valley on the map.
  * Show the immediate calculation of edge distances (e.g., 842 m, 516 m) and surface area (184.2 ha).
* **1:15 - 1:45 (Zonal Stress & Anomaly Identification)**:
  * Toggle on the **NDVI Management Zones** to expose the red drought anomaly on the eastern boundary.
  * Click on **Pin #01 (Drip Blockage Flag)** to show the root-cause diagnosis and projected yield loss: `-$9,450 (-14.2%)`.
* **1:45 - 2:00 (Prescription Export & Close)**:
  * Click **"Export Shapefile"** to show instant interoperability with commercial tractor displays (John Deere, Case IH).
  * Highlight the global scalability: zero hardware, works for any field on the planet today.

---

## 🗺️ Roadmap & Future Enhancements

- [x] Vector parcel plotting with real-time metric edge dimensions
- [x] Multi-spectral NDVI & NDWI band arithmetic
- [x] AB equipment tramline generation
- [x] ESRI Shapefile and GeoJSON export
- [ ] Automated drone flyover mission waypoint generator (.KML)
- [ ] Offline-first Progressive Web App (PWA) with WebAssembly raster processing
- [ ] Carbon offset verification and audit logging for green credits

---

## 📄 License
Distributed under the **MIT License**. See `LICENSE` for more information.
