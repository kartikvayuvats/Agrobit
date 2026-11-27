import type { LayerVisibility } from "@/types/field";

export const MAPBOX_STYLE_URL = "mapbox://styles/mapbox/satellite-streets-v12";
export const MAPBOX_STREETS_STYLE_URL = "mapbox://styles/mapbox/streets-v12";

export const SALINAS_VALLEY_CENTER: [number, number] = [-121.6558, 36.6781];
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
