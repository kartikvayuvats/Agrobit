import type { Feature, FeatureCollection, LineString, MultiLineString, Polygon } from "geojson";

export type PolygonFeature = Feature<Polygon>;

export interface ParcelMetrics {
  areaHectares: number;
  perimeterMeters: number;
  vertexCount: number;
  centroid: [number, number];
  coordinates: number[][][];
}

export interface LayerVisibility {
  satellite: boolean;
  ndvi: boolean;
  tramlines: boolean;
  ndviOpacity: number;
  is3dEarth: boolean;
}

/**
 * Configurable NDVI overlay source returned by the backend.
 * Supports either XYZ raster tile templates or a georeferenced image + 4-corner bounds.
 */
export type NdviOverlaySource =
  | {
      kind: "raster";
      tiles: string[];
      tileSize?: number;
      bounds?: [number, number, number, number];
    }
  | {
      kind: "image";
      url: string;
      coordinates: [
        [number, number],
        [number, number],
        [number, number],
        [number, number]
      ];
    };

export type TramlinesGeoJson = FeatureCollection<LineString | MultiLineString>;

export interface AgronomistDiagnosis {
  summary: string;
  recommendations?: string[];
  ndviMean?: number | null;
  stressLevel?: string | null;
  updatedAt?: string;
}

export interface AnalyzeFieldRequest {
  geometry: Polygon;
  coordinates: number[][][];
  areaHectares: number;
  perimeterMeters: number;
}

export interface AnalyzeFieldResponse {
  ndvi: NdviOverlaySource | null;
  tramlines: TramlinesGeoJson | null;
  diagnosis: AgronomistDiagnosis | string | null;
}

export type AnalysisStatus = "idle" | "loading" | "success" | "error";
