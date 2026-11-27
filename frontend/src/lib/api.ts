import {
  FieldAnalysisRequest,
  FieldAnalysisResponse,
  GeoJSONFeatureCollection,
  GeoJSONPolygon,
  HealthResponse,
} from "@/types/agrobit";

export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

async function parseErrorDetail(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body?.detail === "string") return body.detail;
    if (Array.isArray(body?.detail)) {
      return body.detail
        .map((d: { msg?: string }) => d?.msg || JSON.stringify(d))
        .join("; ");
    }
    return JSON.stringify(body);
  } catch {
    return `HTTP ${res.status} ${res.statusText}`;
  }
}

function assertValidAnalysisResponse(data: unknown): asserts data is FieldAnalysisResponse {
  if (!data || typeof data !== "object") {
    throw new Error("Invalid response payload from /api/analyze-field.");
  }
  const obj = data as Partial<FieldAnalysisResponse>;
  if (!obj.stats || !obj.raster_overlay || !Array.isArray(obj.management_zones)) {
    throw new Error("Incomplete field analysis payload returned by backend.");
  }
}

export async function checkHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE_URL}/api/health`, {
    method: "GET",
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res));
  }
  return res.json();
}

export async function analyzeField(
  payload: FieldAnalysisRequest
): Promise<FieldAnalysisResponse> {
  const res = await fetch(`${API_BASE_URL}/api/analyze-field`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res));
  }
  const data = await res.json();
  assertValidAnalysisResponse(data);
  return data;
}

export async function generateTramlines(params: {
  geometry: GeoJSONPolygon;
  spacing_meters?: number;
  heading_deg?: number | null;
}): Promise<GeoJSONFeatureCollection> {
  const res = await fetch(`${API_BASE_URL}/api/tramlines`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      geometry: params.geometry,
      spacing_meters: params.spacing_meters ?? 12.0,
      heading_deg: params.heading_deg ?? null,
    }),
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res));
  }
  const data = await res.json();
  if (data?.type !== "FeatureCollection" || !Array.isArray(data?.features)) {
    throw new Error("Invalid GeoJSON FeatureCollection returned by /api/tramlines.");
  }
  return data;
}

export async function downloadPrescriptionFile(
  format: "geojson" | "csv" | "shapefile",
  analysis: FieldAnalysisResponse,
  fieldMeta: { name: string; crop_type: string; geometry: GeoJSONPolygon }
): Promise<string> {
  const res = await fetch(`${API_BASE_URL}/api/export/${format}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      field_code: analysis.field_code,
      name: fieldMeta.name,
      crop_type: fieldMeta.crop_type,
      sensing_date: analysis.sensing_date,
      satellite: analysis.satellite,
      source: analysis.source,
      geometry: fieldMeta.geometry,
      stats: analysis.stats,
      management_zones: analysis.management_zones,
      management_zones_geojson: analysis.management_zones_geojson,
      ab_tramlines_geojson: analysis.ab_tramlines_geojson,
    }),
  });

  if (!res.ok) {
    throw new Error(await parseErrorDetail(res));
  }

  const blob = await res.blob();
  const disposition = res.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="?([^"]+)"?/i);
  const ext = format === "shapefile" ? "zip" : format;
  const filename = match?.[1] || `${analysis.field_code}_prescription.${ext}`;

  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);

  return filename;
}

