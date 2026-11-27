import type { GeoJSONSource, ImageSource, Map as MapboxMap } from "mapbox-gl";
import { MAP_LAYER_IDS, MAP_SOURCE_IDS } from "@/lib/geo/constants";
import type { NdviOverlaySource, TramlinesGeoJson } from "@/types/field";

function findFirstSymbolOrDrawLayerId(map: MapboxMap): string | undefined {
  const layers = map.getStyle()?.layers;
  if (!layers) return undefined;

  const drawLayer = layers.find((layer) => layer.id.startsWith("gl-draw-"));
  if (drawLayer) return drawLayer.id;

  const labelLayer = layers.find(
    (layer) => layer.type === "symbol" && Boolean(layer.layout?.["text-field"])
  );
  return labelLayer?.id;
}

export function removeNdviLayer(map: MapboxMap): void {
  if (map.getLayer(MAP_LAYER_IDS.ndvi)) {
    map.removeLayer(MAP_LAYER_IDS.ndvi);
  }
  if (map.getSource(MAP_SOURCE_IDS.ndvi)) {
    map.removeSource(MAP_SOURCE_IDS.ndvi);
  }
}

export function syncNdviLayer(
  map: MapboxMap,
  ndvi: NdviOverlaySource | null,
  visible: boolean,
  opacity: number
): void {
  if (!ndvi) {
    removeNdviLayer(map);
    return;
  }

  const beforeId = findFirstSymbolOrDrawLayerId(map);
  const existingSource = map.getSource(MAP_SOURCE_IDS.ndvi);
  const desiredType = ndvi.kind;

  if (existingSource && existingSource.type !== desiredType) {
    removeNdviLayer(map);
  }

  if (!map.getSource(MAP_SOURCE_IDS.ndvi)) {
    if (ndvi.kind === "raster") {
      map.addSource(MAP_SOURCE_IDS.ndvi, {
        type: "raster",
        tiles: ndvi.tiles,
        tileSize: ndvi.tileSize ?? 256,
        ...(ndvi.bounds ? { bounds: ndvi.bounds } : {}),
      });
    } else {
      map.addSource(MAP_SOURCE_IDS.ndvi, {
        type: "image",
        url: ndvi.url,
        coordinates: ndvi.coordinates,
      });
    }
  } else if (ndvi.kind === "image") {
    const imgSource = map.getSource(MAP_SOURCE_IDS.ndvi) as ImageSource;
    imgSource.updateImage({
      url: ndvi.url,
      coordinates: ndvi.coordinates,
    });
  }

  if (!map.getLayer(MAP_LAYER_IDS.ndvi)) {
    map.addLayer(
      {
        id: MAP_LAYER_IDS.ndvi,
        type: "raster",
        source: MAP_SOURCE_IDS.ndvi,
        layout: {
          visibility: visible ? "visible" : "none",
        },
        paint: {
          "raster-opacity": opacity,
          "raster-fade-duration": 150,
        },
      },
      beforeId
    );
  } else {
    map.setLayoutProperty(
      MAP_LAYER_IDS.ndvi,
      "visibility",
      visible ? "visible" : "none"
    );
    map.setPaintProperty(MAP_LAYER_IDS.ndvi, "raster-opacity", opacity);
  }
}

export function removeTramlinesLayer(map: MapboxMap): void {
  if (map.getLayer(MAP_LAYER_IDS.tramlines)) {
    map.removeLayer(MAP_LAYER_IDS.tramlines);
  }
  if (map.getLayer(MAP_LAYER_IDS.tramlinesCasing)) {
    map.removeLayer(MAP_LAYER_IDS.tramlinesCasing);
  }
  if (map.getSource(MAP_SOURCE_IDS.tramlines)) {
    map.removeSource(MAP_SOURCE_IDS.tramlines);
  }
}

export function syncTramlinesLayer(
  map: MapboxMap,
  tramlines: TramlinesGeoJson | null,
  visible: boolean
): void {
  if (!tramlines || tramlines.features.length === 0) {
    removeTramlinesLayer(map);
    return;
  }

  const existingSource = map.getSource(MAP_SOURCE_IDS.tramlines) as
    | GeoJSONSource
    | undefined;

  if (!existingSource) {
    map.addSource(MAP_SOURCE_IDS.tramlines, {
      type: "geojson",
      data: tramlines,
    });
  } else {
    existingSource.setData(tramlines);
  }

  const beforeId = findFirstSymbolOrDrawLayerId(map);
  const visibility = visible ? "visible" : "none";

  if (!map.getLayer(MAP_LAYER_IDS.tramlinesCasing)) {
    map.addLayer(
      {
        id: MAP_LAYER_IDS.tramlinesCasing,
        type: "line",
        source: MAP_SOURCE_IDS.tramlines,
        layout: {
          visibility,
          "line-cap": "round",
          "line-join": "round",
        },
        paint: {
          "line-color": "#090d0b",
          "line-width": 3.5,
          "line-opacity": 0.65,
        },
      },
      beforeId
    );
  } else {
    map.setLayoutProperty(MAP_LAYER_IDS.tramlinesCasing, "visibility", visibility);
  }

  if (!map.getLayer(MAP_LAYER_IDS.tramlines)) {
    map.addLayer(
      {
        id: MAP_LAYER_IDS.tramlines,
        type: "line",
        source: MAP_SOURCE_IDS.tramlines,
        layout: {
          visibility,
          "line-cap": "round",
          "line-join": "round",
        },
        paint: {
          "line-color": "#34d399",
          "line-width": 1.6,
          "line-dasharray": [2.5, 1.5],
          "line-opacity": 0.95,
        },
      },
      beforeId
    );
  } else {
    map.setLayoutProperty(MAP_LAYER_IDS.tramlines, "visibility", visibility);
  }
}

export function enableSatelliteFallback(
  map: MapboxMap,
  visible: boolean
): void {
  if (!map.getSource(MAP_SOURCE_IDS.satelliteFallback)) {
    map.addSource(MAP_SOURCE_IDS.satelliteFallback, {
      type: "raster",
      tiles: [
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
      ],
      tileSize: 256,
      maxzoom: 19,
      attribution: "Esri, Maxar, Earthstar Geographics",
    });
  }

  if (!map.getLayer(MAP_LAYER_IDS.satelliteFallback)) {
    const layers = map.getStyle()?.layers ?? [];
    const firstOverlayOrVector = layers.find(
      (layer) =>
        layer.id !== "background" &&
        layer.type !== "background"
    );

    map.addLayer(
      {
        id: MAP_LAYER_IDS.satelliteFallback,
        type: "raster",
        source: MAP_SOURCE_IDS.satelliteFallback,
        layout: {
          visibility: visible ? "visible" : "none",
        },
        paint: {
          "raster-saturation": 0.28,
          "raster-contrast": 0.06,
          "raster-brightness-min": 0.02,
        },
      },
      firstOverlayOrVector?.id
    );
  } else {
    map.setLayoutProperty(
      MAP_LAYER_IDS.satelliteFallback,
      "visibility",
      visible ? "visible" : "none"
    );
  }
}

export function syncEarth3dMode(map: MapboxMap, enabled3d: boolean): void {
  try {
    map.setProjection(enabled3d ? "globe" : "mercator");

    if (enabled3d) {
      map.setFog({
        color: "rgb(186, 210, 235)",
        "high-color": "rgb(36, 92, 223)",
        "horizon-blend": 0.03,
        "space-color": "rgb(11, 15, 25)",
        "star-intensity": 0.5,
      });

      if (!map.getSource(MAP_SOURCE_IDS.terrainDem)) {
        map.addSource(MAP_SOURCE_IDS.terrainDem, {
          type: "raster-dem",
          url: "mapbox://mapbox.mapbox-terrain-dem-v1",
          tileSize: 512,
          maxzoom: 14,
        });
      }
      map.setTerrain({ source: MAP_SOURCE_IDS.terrainDem, exaggeration: 1.4 });
    } else {
      map.setTerrain(null);
      map.setFog({});
    }
  } catch {
    // Ignore if style is still initializing or DEM tiles are unavailable.
  }
}

export function syncSatelliteVisibility(map: MapboxMap, visible: boolean): void {
  const layers = map.getStyle()?.layers;
  if (!layers) return;

  for (const layer of layers) {
    if (
      layer.id === "satellite" ||
      layer.id === MAP_LAYER_IDS.satelliteFallback ||
      layer.source === "mapbox://mapbox.satellite"
    ) {
      map.setLayoutProperty(
        layer.id,
        "visibility",
        visible ? "visible" : "none"
      );
    }
  }
}
