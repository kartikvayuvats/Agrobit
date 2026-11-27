
# Agrobit 🛰️🌾
> **Zero-Hardware Satellite Precision Farming & Autonomous Yield-Risk Engine**

[![License: MIT](https://img.shields.io/badge/License-MIT-emerald.svg)](https://opensource.org/licenses/MIT)
[![Satellite: Copernicus Sentinel-2](https://img.shields.io/badge/Satellite-Copernicus%20Sentinel--2B-blue.svg)](https://dataspace.copernicus.eu/)
[![Frontend: Next.js 15](https://img.shields.io/badge/Frontend-Next.js%2015-black.svg)](https://nextjs.org/)
[![Backend: FastAPI](https://img.shields.io/badge/Backend-FastAPI%20Python-009688.svg)](https://fastapi.tiangolo.com/)
[![Geospatial: Rasterio & NumPy](https://img.shields.io/badge/Geospatial-Rasterio%20%26%20NumPy-orange.svg)](https://rasterio.readthedocs.io/)

---

## 📌 Executive Summary

Agrobit is a browser-based precision agriculture platform designed to make satellite-powered field analysis more accessible to farmers.

The platform aims to use public Earth Observation data, including ESA Copernicus Sentinel-2 and NASA Landsat, to help users analyse agricultural fields, inspect vegetation health, identify potential water-stress anomalies, and support precision farming decisions without requiring dedicated on-field IoT hardware.

Users can draw field boundaries, view geospatial information, analyse vegetation indices such as NDVI and NDWI, and access agronomic insights through an interactive GIS interface.

---

## 🌟 Key Features

- **📐 Field Plotting & Boundary Measurement**
  - Draw agricultural field boundaries using an interactive map.
  - Capture polygon vertices and geographic coordinates.
  - Calculate field area and perimeter.
  - Support geographic coordinates using EPSG:4326 (WGS84).

- **🛰️ Multispectral Vegetation Analysis**
  - **NDVI (Normalized Difference Vegetation Index):** Helps assess vegetation density and crop vigour.
  - **NDWI (Normalized Difference Water Index):** Helps assess vegetation water content and potential water stress.

- **🚜 Equipment Guidance Tramlines**
  - Display parallel equipment guidance lines across field parcels.
  - Support 12-metre tramline spacing for field-operation planning.

- **📍 Field Scouting**
  - Place geo-tagged markers at locations that require inspection.
  - Associate field observations with geographic coordinates.

- **📊 Management Zones & Prescription Support**
  - Classify field regions based on vegetation-index values.
  - Support management-zone visualisation and future prescription exports.

---

## 🔬 Scientific Methodology

Healthy vegetation absorbs red light for photosynthesis and reflects near-infrared (NIR) radiation. Vegetation indices use differences in reflected wavelengths to help assess crop conditions.

### 1. Normalized Difference Vegetation Index (NDVI)

\[
NDVI = \frac{NIR - Red}{NIR + Red}
\]

For Sentinel-2:

- Band 8: Near-infrared (NIR)
- Band 4: Red

Indicative interpretation:

- **Above 0.75:** Dense vegetation
- **0.45–0.75:** Moderate vegetation
- **Below 0.45:** Potential vegetation stress or sparse canopy

These thresholds are indicative and depend on crop type, growth stage, and local conditions.

### 2. Normalized Difference Water Index (NDWI)

\[
NDWI = \frac{NIR - SWIR}{NIR + SWIR}
\]

For the Sentinel-2 formulation used here:

- Band 8: Near-infrared (NIR)
- Band 11: Short-wave infrared (SWIR)

NDWI can help identify changes in vegetation water content.

---

## 🏗️ System Architecture

The planned processing workflow is:

1. The user draws a field parcel in the frontend GIS interface.
2. The frontend sends the parcel geometry to the Python backend.
3. The backend queries satellite imagery through a SpatioTemporal Asset Catalog (STAC) API.
4. Sentinel-2 imagery is processed using geospatial libraries.
5. Vegetation indices and relevant field statistics are calculated.
6. Analysis results are returned to the frontend for visualisation.

**Technology workflow:**

`Browser / Next.js → FastAPI → STAC API → Sentinel-2 imagery → Raster processing → Agronomic analysis → GIS visualisation`

---

## 💻 Tech Stack

| Layer | Technologies |
|---|---|
| Frontend | Next.js 15, React 19, Tailwind CSS, Lucide React |
| Geospatial Map | Mapbox GL JS, Mapbox GL Draw |
| Geospatial Calculations | Turf.js |
| Backend | Python, FastAPI, Uvicorn |
| Raster Processing | Rasterio, NumPy, Shapely, GeoPandas |
| Satellite Data | Copernicus Sentinel-2, STAC APIs |
| Data Formats | GeoJSON, GeoTIFF, ESRI Shapefile, ISO-XML |

---

## 🚀 Getting Started

### Prerequisites

- Node.js 18 or higher
- npm
- Python 3.10 or higher (for backend development)
- A Mapbox public access token

### 1. Clone the repository

```bash
git clone https://github.com/kartikvayuvats/Agrobit.git
cd Agrobit
```

### 2. Frontend setup

The Next.js frontend is located in the repository root.

Install dependencies:

```bash
npm install
```

Create a `.env.local` file in the repository root and add your Mapbox public token:

```env
NEXT_PUBLIC_MAPBOX_ACCESS_TOKEN=pk.your_mapbox_public_token
```

Do not commit `.env.local` or expose secret Mapbox tokens.

Start the development server:

```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

### 3. Backend setup

If the backend directory is present, navigate to it:

```bash
cd backend
```

Create and activate a Python virtual environment.

**Windows PowerShell:**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python -m venv venv
source venv/bin/activate
```

Install the backend dependencies using the project's requirements file, if available:

```bash
pip install -r requirements.txt
```

Start the FastAPI development server using the project's configured entry point. For example, if the application is exposed as `app` in `main.py`:

```bash
uvicorn main:app --reload --port 8000
```

---

## 🎯 Hackathon Demo Flow

1. **Field Selection:** Open the interactive map and draw a parcel boundary.
2. **Field Measurements:** Inspect the calculated field area, perimeter, and polygon coordinates.
3. **Vegetation Analysis:** Toggle the NDVI layer to inspect vegetation-health patterns.
4. **Equipment Guidance:** Display tramlines over the selected field.
5. **Agronomic Insights:** Inspect the AI-generated field diagnosis and recommendations.

---

## 🗺️ Roadmap & Future Enhancements

- [ ] Automated drone mission waypoint generation.
- [ ] Offline-first Progressive Web App.
- [ ] Advanced field scouting and anomaly tracking.
- [ ] Variable-rate prescription generation.
- [ ] Tractor-terminal interoperability.
- [ ] Carbon-credit verification and audit logging.

---

## 📄 License

Distributed under the MIT License. See the `LICENSE` file for more information.
