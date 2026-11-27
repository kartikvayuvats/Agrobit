import type { LayerVisibility } from "@/types/field";

export const FREE_SATELLITE_STYLE = {
  version: 8 as const,
  sources: {
    "esri-satellite": {
      type: "raster" as const,
      tiles: [
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
      ],
      tileSize: 256,
      maxzoom: 19,
      attribution: "Esri, Maxar, Earthstar Geographics",
    },
    "esri-boundaries-places": {
      type: "raster" as const,
      tiles: [
        "https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
      ],
      tileSize: 256,
      maxzoom: 19,
    },
    "esri-transportation": {
      type: "raster" as const,
      tiles: [
        "https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Transportation/MapServer/tile/{z}/{y}/{x}",
      ],
      tileSize: 256,
      maxzoom: 19,
    },
  },
  layers: [
    {
      id: "satellite-tiles",
      type: "raster" as const,
      source: "esri-satellite",
      paint: {
        "raster-saturation": 0.2,
        "raster-contrast": 0.05,
      },
    },
    {
      id: "satellite-roads",
      type: "raster" as const,
      source: "esri-transportation",
      paint: {
        "raster-opacity": 0.75,
      },
    },
    {
      id: "satellite-labels",
      type: "raster" as const,
      source: "esri-boundaries-places",
    },
  ],
};

export const FREE_STREETS_STYLE = {
  version: 8 as const,
  sources: {
    "osm-streets": {
      type: "raster" as const,
      tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
      tileSize: 256,
      maxzoom: 19,
      attribution: "© OpenStreetMap contributors",
    },
  },
  layers: [
    {
      id: "osm-tiles",
      type: "raster" as const,
      source: "osm-streets",
    },
  ],
};

export const BHOPAL_MP_CENTER: [number, number] = [77.4126, 23.2599];
export const INITIAL_MAP_ZOOM = 11.8;

export const MAP_SOURCE_IDS = {
  ndvi: "agrobit-ndvi-source",
  tramlines: "agrobit-tramlines-source",
  satelliteFallback: "agrobit-satellite-fallback-source",
  terrainDem: "agrobit-mapbox-dem",
} as const;

export const MAP_LAYER_IDS = {
  ndvi: "agrobit-ndvi-layer",
  tramlinesCasing: "agrobit-tramlines-casing",
  tramlines: "agrobit-tramlines-layer",
  satelliteFallback: "agrobit-satellite-fallback-layer",
} as const;

export const DEFAULT_LAYER_VISIBILITY: LayerVisibility = {
  satellite: true,
  ndvi: true,
  tramlines: true,
  ndviOpacity: 0.72,
  is3dEarth: true,
};
