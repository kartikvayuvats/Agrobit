import type { AnalyzeFieldRequest, AnalyzeFieldResponse } from "@/types/field";

const API_ENDPOINT = "/api/analyze-field";

export class AnalyzeFieldError extends Error {
  readonly status?: number;

  constructor(message: string, status?: number) {
    super(message);
    this.name = "AnalyzeFieldError";
    this.status = status;
  }
}

function resolveAnalyzeUrl(): string {
  const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  if (!baseUrl) {
    return API_ENDPOINT;
  }
  return `${baseUrl.replace(/\/+$/, "")}${API_ENDPOINT}`;
}

/**
 * Sends the drawn field polygon and Turf-computed metrics to POST /api/analyze-field.
 * Expects the backend to return NDVI raster metadata, tramlines GeoJSON, and AI diagnosis.
 */
export async function postAnalyzeField(
  payload: AnalyzeFieldRequest,
  signal?: AbortSignal
): Promise<AnalyzeFieldResponse> {
  const response = await fetch(resolveAnalyzeUrl(), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
    signal,
  });

  if (!response.ok) {
    let detail = `Backend returned HTTP ${response.status}`;
    try {
      const errorBody = (await response.json()) as {
        error?: string;
        message?: string;
        detail?: string;
      };
      detail = errorBody.error || errorBody.message || errorBody.detail || detail;
    } catch {
      // Response body was not JSON; retain HTTP status message.
    }
    throw new AnalyzeFieldError(detail, response.status);
  }

  const data = (await response.json()) as Partial<AnalyzeFieldResponse>;

  return {
    ndvi: data.ndvi ?? null,
    tramlines: data.tramlines ?? null,
    diagnosis: data.diagnosis ?? null,
  };
}
