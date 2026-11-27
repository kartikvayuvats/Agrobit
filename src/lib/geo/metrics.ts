import { area, centroid, length, polygonToLine } from "@turf/turf";
import type { ParcelMetrics, PolygonFeature } from "@/types/field";

const SQUARE_METERS_PER_HECTARE = 10_000;

/**
 * Computes parcel area (hectares), perimeter (meters), vertex count,
 * and centroid from a GeoJSON Polygon feature using @turf/turf primitives.
 */
export function computeParcelMetrics(
  feature: PolygonFeature | null
): ParcelMetrics | null {
  if (!feature || feature.geometry.type !== "Polygon") {
    return null;
  }

  const exteriorRing = feature.geometry.coordinates[0];
  if (!exteriorRing || exteriorRing.length < 4) {
    return null;
  }

  const areaSqMeters = area(feature);
  const perimeterLine = polygonToLine(feature);
  const perimeterMeters = length(perimeterLine, { units: "meters" });
  const center = centroid(feature);
  const [lng, lat] = center.geometry.coordinates;

  return {
    areaHectares: areaSqMeters / SQUARE_METERS_PER_HECTARE,
    perimeterMeters,
    // GeoJSON rings close by repeating the first coordinate at the end
    vertexCount: Math.max(0, exteriorRing.length - 1),
    centroid: [lng, lat],
    coordinates: feature.geometry.coordinates,
  };
}

export function formatHectares(hectares: number): string {
  if (hectares < 1) {
    return `${hectares.toFixed(3)} ha`;
  }
  return `${hectares.toFixed(2)} ha`;
}

export function formatMeters(meters: number): string {
  if (meters >= 10_000) {
    return `${(meters / 1000).toFixed(2)} km`;
  }
  return `${Math.round(meters).toLocaleString("en-US")} m`;
}

export function formatCoordinate(value: number, axis: "lat" | "lng"): string {
  const suffix =
    axis === "lat" ? (value >= 0 ? "N" : "S") : value >= 0 ? "E" : "W";
  return `${Math.abs(value).toFixed(4)}° ${suffix}`;
}
