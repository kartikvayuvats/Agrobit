export interface GeocodedPlace {
  id: string;
  name: string;
  subtitle: string;
  center: [number, number];
  bbox?: [number, number, number, number];
}

interface MapboxGeocodeFeature {
  id: string;
  text?: string;
  place_name: string;
  center: [number, number];
  bbox?: [number, number, number, number];
}

interface NominatimResult {
  place_id: number;
  display_name: string;
  lat: string;
  lon: string;
  boundingbox?: [string, string, string, string];
}

export async function searchPlaces(
  query: string,
  signal?: AbortSignal
): Promise<GeocodedPlace[]> {
  const trimmed = query.trim();
  if (trimmed.length < 2) return [];

  const token = process.env.NEXT_PUBLIC_MAPBOX_ACCESS_TOKEN?.trim();

  if (token) {
    try {
      const url = `https://api.mapbox.com/geocoding/v5/mapbox.places/${encodeURIComponent(
        trimmed
      )}.json?access_token=${encodeURIComponent(token)}&limit=5&autocomplete=true`;
      const res = await fetch(url, { signal });
      if (res.ok) {
        const json = (await res.json()) as { features?: MapboxGeocodeFeature[] };
        if (json.features && json.features.length > 0) {
          return json.features.map((f) => ({
            id: f.id,
            name: f.text || f.place_name.split(",")[0] || f.place_name,
            subtitle: f.place_name,
            center: f.center,
            bbox: f.bbox,
          }));
        }
      }
    } catch (err) {
      if (signal?.aborted) throw err;
    }
  }

  // Fallback to OpenStreetMap Nominatim if Mapbox Geocoding is unavailable or rate-limited
  const nomUrl = `https://nominatim.openstreetmap.org/search?format=json&limit=5&q=${encodeURIComponent(
    trimmed
  )}`;
  const nomRes = await fetch(nomUrl, {
    signal,
    headers: { Accept: "application/json" },
  });

  if (!nomRes.ok) {
    throw new Error(`Geocoding failed (HTTP ${nomRes.status})`);
  }

  const nomData = (await nomRes.json()) as NominatimResult[];
  return nomData.map((item) => {
    const parts = item.display_name.split(",");
    const lng = Number(item.lon);
    const lat = Number(item.lat);
    let bbox: [number, number, number, number] | undefined;

    if (item.boundingbox && item.boundingbox.length === 4) {
      const [south, north, west, east] = item.boundingbox.map(Number);
      if ([south, north, west, east].every(Number.isFinite)) {
        bbox = [west, south, east, north];
      }
    }

    return {
      id: `nom-${item.place_id}`,
      name: parts[0]?.trim() || item.display_name,
      subtitle: item.display_name,
      center: [lng, lat],
      bbox,
    };
  });
}
