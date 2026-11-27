import type {
  AIDiagnosticSummary,
  AgronomistDiagnosis,
  AnalyzeFieldRequest,
  AnalyzeFieldResponse,
  BackendFieldAnalysisResponse,
  ParcelPinResponse,
  ScoutingPin,
} from "@/types/field";

const ANALYZE_ENDPOINT = "/api/analyze-field";

export class AnalyzeFieldError extends Error {
  readonly status?: number;

  constructor(message: string, status?: number) {
    super(message);
    this.name = "AnalyzeFieldError";
    this.status = status;
  }
}

function resolveApiUrl(path: string): string {
  const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  return baseUrl ? `${baseUrl.replace(/\/+$/, "")}${path}` : path;
}

function toDiagnosis(
  diagnostic: AIDiagnosticSummary | null,
  stats: BackendFieldAnalysisResponse["stats"]
): AgronomistDiagnosis | null {
  if (!diagnostic) return null;
  return {
    summary: diagnostic.root_cause,
    recommendations: diagnostic.action_steps,
    ndviMean: stats?.mean_ndvi ?? null,
    stressLevel: diagnostic.urgency_level,
    projectedLossUsd: diagnostic.projected_loss_usd,
    equipmentOverrideCommand: diagnostic.equipment_override_command,
    diagnosticSource: diagnostic.diagnostic_source ?? "DETERMINISTIC",
  };
}

async function readError(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: string; message?: string; error?: string };
    return body.detail || body.message || body.error || `Backend returned HTTP ${response.status}`;
  } catch {
    return `Backend returned HTTP ${response.status}`;
  }
}

async function loadStoredPins(fieldCode: string, signal?: AbortSignal): Promise<ScoutingPin[]> {
  const url = new URL(resolveApiUrl("/api/parcels/pins"), typeof window === "undefined" ? "http://localhost" : window.location.origin);
  url.searchParams.set("field_code", fieldCode);

  try {
    const response = await fetch(url.toString(), { signal });
    if (!response.ok) return [];

    const result = (await response.json()) as ParcelPinResponse;
    // The backend's local fallback fixture belongs only to the named demo parcel.
    if (result.source === "LOCAL_FALLBACK" && fieldCode !== "MP_DEMO_PARCEL") return [];

    return (result.pins ?? []).map((pin) => ({
      id: pin.id,
      pin_number: pin.pin_number,
      pin_type: pin.pin_type,
      severity: pin.severity,
      coordinates: pin.coordinates,
      title: pin.title || `Saved field pin #${pin.pin_number}`,
      description: pin.notes || "Saved scouting observation.",
      estimated_loss_usd: pin.estimated_loss_usd ?? null,
      loss_percentage: null,
      origin: "DATABASE" as const,
      is_resolved: pin.is_resolved ?? false,
    }));
  } catch {
    return [];
  }
}

export async function postAnalyzeField(
  payload: AnalyzeFieldRequest,
  signal?: AbortSignal
): Promise<AnalyzeFieldResponse> {
  const requestBody = {
    field_code: payload.field_code ?? "MP_CUSTOM",
    name: payload.name ?? "Madhya Pradesh Field",
    crop_type: payload.crop_type ?? "Soybean",
    geometry: { type: "Polygon", coordinates: payload.geometry.coordinates },
    max_cloud_cover: payload.max_cloud_cover ?? 10,
    force_cache: payload.force_cache ?? false,
  };

  const response = await fetch(resolveApiUrl(ANALYZE_ENDPOINT), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(requestBody),
    signal,
  });

  if (!response.ok) {
    throw new AnalyzeFieldError(await readError(response), response.status);
  }

  const data = (await response.json()) as BackendFieldAnalysisResponse;
  const analysisPins: ScoutingPin[] = (data.scouting_pins ?? []).map((pin) => ({
    ...pin,
    origin: "ANALYSIS",
  }));
  const storedPins = await loadStoredPins(data.field_code || requestBody.field_code, signal);

  return {
    field_code: data.field_code || requestBody.field_code,
    ndvi:
      data.raster_overlay?.png_url && data.raster_overlay.bounds?.length === 4
        ? {
            kind: "image",
            url: data.raster_overlay.png_url,
            coordinates: data.raster_overlay.bounds,
          }
        : null,
    tramlines: data.ab_tramlines_geojson ?? null,
    diagnosis: toDiagnosis(data.ai_diagnostic ?? null, data.stats),
    stats: data.stats ?? null,
    management_zones: data.management_zones ?? [],
    scouting_pins: [...analysisPins, ...storedPins],
    source: data.source ?? "SYNTHETIC_DEMO",
    fallback_reason: data.fallback_reason ?? null,
    sensing_date: data.sensing_date,
    satellite: data.satellite,
    cloud_cover_pct: data.cloud_cover_pct,
  };
}
