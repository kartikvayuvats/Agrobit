import { bbox, booleanPointInPolygon, lineString, point } from "@turf/turf";
import type {
  AnalyzeFieldResponse,
  PolygonFeature,
  TramlinesGeoJson,
} from "@/types/field";

function createNdviGradientDataUrl(): string {
  if (typeof document === "undefined") {
    return "";
  }
  const canvas = document.createElement("canvas");
  canvas.width = 128;
  canvas.height = 128;
  const ctx = canvas.getContext("2d");
  if (!ctx) return "";

  const gradient = ctx.createLinearGradient(0, 0, 128, 128);
  gradient.addColorStop(0, "rgba(239, 68, 68, 0.75)");
  gradient.addColorStop(0.35, "rgba(245, 158, 11, 0.78)");
  gradient.addColorStop(0.7, "rgba(34, 197, 94, 0.82)");
  gradient.addColorStop(1, "rgba(16, 185, 129, 0.88)");

  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, 128, 128);

  return canvas.toDataURL("image/png");
}

function createSampleTramlines(polygon: PolygonFeature): TramlinesGeoJson {
  const [minLng, minLat, maxLng, maxLat] = bbox(polygon);
  const features: TramlinesGeoJson["features"] = [];
  const passCount = 10;
  const lngSpan = maxLng - minLng;

  for (let i = 1; i < passCount; i++) {
    const x = minLng + (lngSpan * i) / passCount;
    const steps = 24;
    const insideCoords: [number, number][] = [];

    for (let s = 0; s <= steps; s++) {
      const y = minLat + ((maxLat - minLat) * s) / steps;
      if (booleanPointInPolygon(point([x, y]), polygon)) {
        insideCoords.push([x, y]);
      } else if (insideCoords.length >= 2) {
        features.push(lineString([...insideCoords], { passIndex: i }));
        insideCoords.length = 0;
      } else {
        insideCoords.length = 0;
      }
    }

    if (insideCoords.length >= 2) {
      features.push(lineString(insideCoords, { passIndex: i }));
    }
  }

  return {
    type: "FeatureCollection",
    features,
  };
}

/**
 * Generates configurable client-side mock NDVI & tramline overlays for UI verification
 * before the real POST /api/analyze-field backend is available.
 */
export function buildMockPreviewResponse(
  polygon: PolygonFeature
): AnalyzeFieldResponse {
  const [minLng, minLat, maxLng, maxLat] = bbox(polygon);
  const url = createNdviGradientDataUrl();

  return {
    field_code: "MOCK_PREVIEW",
    ndvi: url
      ? {
          kind: "image",
          url,
          coordinates: [
            [minLng, maxLat],
            [maxLng, maxLat],
            [maxLng, minLat],
            [minLng, minLat],
          ],
        }
      : null,
    tramlines: createSampleTramlines(polygon),
    diagnosis: {
      summary:
        "Sample preview only (not live backend analysis): Simulated canopy vigor shows mild moisture stress along the western headland and strong uniformity across the eastern block.",
      recommendations: [
        "Sample preview only; connect POST /api/analyze-field for live field analysis.",
        "The tramlines shown here are generated locally for preview purposes.",
      ],
      ndviMean: 0.68,
      stressLevel: "Sample Preview",
      projectedLossUsd: null,
      equipmentOverrideCommand: "",
      diagnosticSource: "DETERMINISTIC",
    },
    stats: null,
    management_zones: [],
    scouting_pins: [],
    source: "MOCK_PREVIEW",
    fallback_reason: null,
  };
}
