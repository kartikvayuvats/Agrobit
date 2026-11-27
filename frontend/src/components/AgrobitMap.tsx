"use client";

import React, { useEffect, useRef, useState } from "react";
import maplibregl, { Map as MapLibreMap, Marker, Popup } from "maplibre-gl";
import {
  Compass,
  Globe2,
  Layers,
  Map as MapIcon,
  Pencil,
  RotateCcw,
  Check,
  X,
  Eye,
  EyeOff,
} from "lucide-react";
import {
  FieldAnalysisResponse,
  GeoJSONFeatureCollection,
  GeoJSONPolygon,
  ScoutingPin,
} from "@/types/agrobit";
import { ZONE_COLORS } from "@/lib/presets";

export type BasemapId = "satellite" | "streets" | "dark";

export interface LayerVisibility {
  boundary: boolean;
  ndvi: boolean;
  ndwi: boolean;
  zones: boolean;
  tramlines: boolean;
  pins: boolean;
}

interface AgrobitMapProps {
  activeGeometry: GeoJSONPolygon;
  fieldLabel: { field_code: string; name: string; crop_type: string };
  analysis: FieldAnalysisResponse | null;
  tramlines: GeoJSONFeatureCollection | null;
  layers: LayerVisibility;
  onToggleLayer: (key: keyof LayerVisibility) => void;
  overlayOpacity: number;
  onChangeOpacity: (val: number) => void;
  selectedZoneId: number | null;
  onSelectZone: (zoneId: number) => void;
  selectedPinNumber: number | null;
  onSelectPin: (pinNumber: number) => void;
  flyToTarget: { center: [number, number]; zoom: number; nonce: number } | null;
  fitPolygonNonce: number;
  isDrawing: boolean;
  onToggleDrawing: (drawing: boolean) => void;
  onCompleteDrawnPolygon: (geometry: GeoJSONPolygon) => void;
}

const BASE_STYLE: maplibregl.StyleSpecification = {
  version: 8,
  sources: {
    "basemap-satellite": {
      type: "raster",
      tiles: [
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
      ],
      tileSize: 256,
      attribution: "Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics",
    },
    "basemap-streets": {
      type: "raster",
      tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
      tileSize: 256,
      attribution: "&copy; OpenStreetMap contributors",
    },
    "basemap-dark": {
      type: "raster",
      tiles: ["https://basemaps.cartocdn.com/dark_all/{z}/{x}/{y}.png"],
      tileSize: 256,
      attribution: "&copy; OpenStreetMap &copy; CARTO",
    },
  },
  layers: [
    {
      id: "layer-basemap-satellite",
      type: "raster",
      source: "basemap-satellite",
      layout: { visibility: "visible" },
    },
    {
      id: "layer-basemap-streets",
      type: "raster",
      source: "basemap-streets",
      layout: { visibility: "none" },
    },
    {
      id: "layer-basemap-dark",
      type: "raster",
      source: "basemap-dark",
      layout: { visibility: "none" },
    },
  ],
};

function computePolygonBounds(geometry: GeoJSONPolygon): [[number, number], [number, number]] {
  const ring = geometry.coordinates[0] || [];
  let minLng = Infinity;
  let minLat = Infinity;
  let maxLng = -Infinity;
  let maxLat = -Infinity;
  for (const [lng, lat] of ring) {
    if (lng < minLng) minLng = lng;
    if (lng > maxLng) maxLng = lng;
    if (lat < minLat) minLat = lat;
    if (lat > maxLat) maxLat = lat;
  }
  return [
    [minLng, minLat],
    [maxLng, maxLat],
  ];
}

function emptyFeatureCollection(): GeoJSONFeatureCollection {
  return { type: "FeatureCollection", features: [] };
}

export default function AgrobitMap({
  activeGeometry,
  fieldLabel,
  analysis,
  tramlines,
  layers,
  onToggleLayer,
  overlayOpacity,
  onChangeOpacity,
  selectedZoneId,
  onSelectZone,
  selectedPinNumber,
  onSelectPin,
  flyToTarget,
  fitPolygonNonce,
  isDrawing,
  onToggleDrawing,
  onCompleteDrawnPolygon,
}: AgrobitMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const markersRef = useRef<Marker[]>([]);
  const popupRef = useRef<Popup | null>(null);
  const [mapReady, setMapReady] = useState(false);
  const [isGlobe, setIsGlobe] = useState(true);
  const [basemap, setBasemap] = useState<BasemapId>("satellite");
  const [layersPanelOpen, setLayersPanelOpen] = useState(true);
  const [drawPoints, setDrawPoints] = useState<[number, number][]>([]);

  const latestPropsRef = useRef({
    isDrawing,
    fieldLabel,
    analysis,
    onSelectZone,
  });
  latestPropsRef.current = { isDrawing, fieldLabel, analysis, onSelectZone };

  // Initialize MapLibre GL JS once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: BASE_STYLE,
      center: [77.4, 22.8],
      zoom: 3.6,
      pitch: 0,
      bearing: 0,
    });

    map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "top-right");
    map.addControl(new maplibregl.ScaleControl({ maxWidth: 120, unit: "metric" }), "bottom-left");

    map.on("style.load", () => {
      try {
        map.setProjection({ type: "globe" });
      } catch {
        // Fallback silently if globe projection unsupported on a software GL context
      }

      // 1. Management zones GeoJSON
      map.addSource("src-zones", {
        type: "geojson",
        data: emptyFeatureCollection() as unknown as GeoJSON.FeatureCollection,
      });
      map.addLayer({
        id: "layer-zones-fill",
        type: "fill",
        source: "src-zones",
        paint: {
          "fill-color": [
            "match",
            ["get", "zone_id"],
            1, ZONE_COLORS[1].fill,
            2, ZONE_COLORS[2].fill,
            3, ZONE_COLORS[3].fill,
            4, ZONE_COLORS[4].fill,
            "#64748b",
          ],
          "fill-opacity": 0.52,
        },
      });
      map.addLayer({
        id: "layer-zones-outline",
        type: "line",
        source: "src-zones",
        paint: {
          "line-color": [
            "match",
            ["get", "zone_id"],
            1, ZONE_COLORS[1].stroke,
            2, ZONE_COLORS[2].stroke,
            3, ZONE_COLORS[3].stroke,
            4, ZONE_COLORS[4].stroke,
            "#94a3b8",
          ],
          "line-width": 1.2,
        },
      });

      // 2. Field Boundary GeoJSON
      map.addSource("src-boundary", {
        type: "geojson",
        data: emptyFeatureCollection() as unknown as GeoJSON.FeatureCollection,
      });
      map.addLayer({
        id: "layer-boundary-fill",
        type: "fill",
        source: "src-boundary",
        paint: {
          "fill-color": "#10b981",
          "fill-opacity": 0.08,
        },
      });
      map.addLayer({
        id: "layer-boundary-line",
        type: "line",
        source: "src-boundary",
        paint: {
          "line-color": "#34d399",
          "line-width": 2.5,
        },
      });

      // 3. AB Tractor Tramlines GeoJSON
      map.addSource("src-tramlines", {
        type: "geojson",
        data: emptyFeatureCollection() as unknown as GeoJSON.FeatureCollection,
      });
      map.addLayer({
        id: "layer-tramlines",
        type: "line",
        source: "src-tramlines",
        paint: {
          "line-color": "#38bdf8",
          "line-width": 1.8,
          "line-opacity": 0.9,
          "line-dasharray": [3, 2],
        },
      });

      // 4. Custom Drawing Preview GeoJSON
      map.addSource("src-draw", {
        type: "geojson",
        data: emptyFeatureCollection() as unknown as GeoJSON.FeatureCollection,
      });
      map.addLayer({
        id: "layer-draw-fill",
        type: "fill",
        source: "src-draw",
        filter: ["==", ["geometry-type"], "Polygon"],
        paint: {
          "fill-color": "#facc15",
          "fill-opacity": 0.18,
        },
      });
      map.addLayer({
        id: "layer-draw-line",
        type: "line",
        source: "src-draw",
        filter: ["in", ["geometry-type"], ["literal", ["LineString", "Polygon"]]],
        paint: {
          "line-color": "#facc15",
          "line-width": 2.5,
          "line-dasharray": [2, 2],
        },
      });
      map.addLayer({
        id: "layer-draw-points",
        type: "circle",
        source: "src-draw",
        filter: ["==", ["geometry-type"], "Point"],
        paint: {
          "circle-radius": 5,
          "circle-color": "#facc15",
          "circle-stroke-color": "#090d0b",
          "circle-stroke-width": 1.5,
        },
      });

      // Click handlers
      map.on("click", (e) => {
        if (latestPropsRef.current.isDrawing) {
          const pt: [number, number] = [
            Number(e.lngLat.lng.toFixed(6)),
            Number(e.lngLat.lat.toFixed(6)),
          ];
          setDrawPoints((prev) => [...prev, pt]);
          return;
        }

        const zoneFeatures = map.queryRenderedFeatures(e.point, {
          layers: ["layer-zones-fill"],
        });
        if (zoneFeatures.length > 0) {
          const props = zoneFeatures[0].properties || {};
          const zId = Number(props.zone_id || 0);
          if (zId > 0) {
            latestPropsRef.current.onSelectZone(zId);
            const zInfo = latestPropsRef.current.analysis?.management_zones.find(
              (z) => z.zone_id === zId
            );
            const html = `
              <div style="min-width:210px;font-size:12px;line-height:1.45;">
                <div style="font-weight:700;color:#fff;margin-bottom:4px;">
                  ${zInfo?.name || props.name || `Zone ${zId}`}
                </div>
                <div style="color:#9cb3a4;">NDVI Range: <strong style="color:#e2e8f0;">${zInfo?.ndvi_range || props.ndvi_range || "N/A"}</strong></div>
                <div style="color:#9cb3a4;">Area: <strong style="color:#e2e8f0;">${zInfo?.hectares ?? props.hectares ?? 0} ha (${zInfo?.percentage ?? props.percentage ?? 0}%)</strong></div>
                <div style="margin-top:6px;padding-top:6px;border-top:1px solid #24362c;color:#a7f3d0;">
                  ${zInfo?.prescription || props.prescription || ""}
                </div>
              </div>
            `;
            popupRef.current?.remove();
            popupRef.current = new maplibregl.Popup({ closeButton: true })
              .setLngLat(e.lngLat)
              .setHTML(html)
              .addTo(map);
            return;
          }
        }

        const boundaryFeatures = map.queryRenderedFeatures(e.point, {
          layers: ["layer-boundary-fill"],
        });
        if (boundaryFeatures.length > 0) {
          const lbl = latestPropsRef.current.fieldLabel;
          const st = latestPropsRef.current.analysis?.stats;
          const html = `
            <div style="min-width:200px;font-size:12px;line-height:1.45;">
              <div style="font-weight:700;color:#fff;">${lbl.name}</div>
              <div style="color:#6ee7b7;font-size:11px;margin-bottom:4px;">${lbl.field_code} &bull; ${lbl.crop_type}</div>
              ${
                st
                  ? `<div style="color:#9cb3a4;">Area: <strong style="color:#fff;">${st.area_hectares} ha</strong> &bull; Mean NDVI: <strong style="color:#fff;">${st.mean_ndvi}</strong></div>`
                  : `<div style="color:#9cb3a4;">Click "Analyze Live Sentinel-2" to compute vegetation metrics.</div>`
              }
            </div>
          `;
          popupRef.current?.remove();
          popupRef.current = new maplibregl.Popup({ closeButton: true })
            .setLngLat(e.lngLat)
            .setHTML(html)
            .addTo(map);
        }
      });

      map.on("mousemove", (e) => {
        if (latestPropsRef.current.isDrawing) {
          map.getCanvas().style.cursor = "crosshair";
          return;
        }
        const hits = map.queryRenderedFeatures(e.point, {
          layers: ["layer-zones-fill", "layer-boundary-fill"],
        });
        map.getCanvas().style.cursor = hits.length > 0 ? "pointer" : "";
      });

      setMapReady(true);
    });

    mapRef.current = map;
    return () => {
      markersRef.current.forEach((m) => m.remove());
      markersRef.current = [];
      popupRef.current?.remove();
      map.remove();
      mapRef.current = null;
      setMapReady(false);
    };
  }, []);

  // Toggle 3D Globe vs 2D Mercator
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    try {
      map.setProjection({ type: isGlobe ? "globe" : "mercator" });
    } catch {
      // Ignore if unsupported
    }
  }, [isGlobe, mapReady]);

  // Switch Basemap visibility
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const ids: BasemapId[] = ["satellite", "streets", "dark"];
    for (const id of ids) {
      const layerId = `layer-basemap-${id}`;
      if (map.getLayer(layerId)) {
        map.setLayoutProperty(layerId, "visibility", id === basemap ? "visible" : "none");
      }
    }
  }, [basemap, mapReady]);

  // Sync active field boundary
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const src = map.getSource("src-boundary") as maplibregl.GeoJSONSource | undefined;
    if (src) {
      src.setData({
        type: "FeatureCollection",
        features: [
          {
            type: "Feature",
            geometry: activeGeometry as unknown as GeoJSON.Polygon,
            properties: { ...fieldLabel },
          },
        ],
      });
    }
  }, [activeGeometry, fieldLabel, mapReady]);

  // Fit bounds when requested
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady || fitPolygonNonce === 0) return;
    const bounds = computePolygonBounds(activeGeometry);
    map.fitBounds(bounds, { padding: 70, duration: 1100, maxZoom: 16 });
  }, [fitPolygonNonce, activeGeometry, mapReady]);

  // Fly to region bookmark
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady || !flyToTarget) return;
    map.flyTo({
      center: flyToTarget.center,
      zoom: flyToTarget.zoom,
      duration: 1200,
    });
  }, [flyToTarget, mapReady]);

  // Sync raster image overlays (NDVI and NDWI)
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;

    const syncRasterOverlay = (
      sourceId: string,
      layerId: string,
      overlay: { png_url: string; bounds: number[][] } | null | undefined,
      visible: boolean,
      beforeId: string
    ) => {
      if (map.getLayer(layerId)) map.removeLayer(layerId);
      if (map.getSource(sourceId)) map.removeSource(sourceId);

      if (!overlay?.png_url || !overlay?.bounds || overlay.bounds.length !== 4) return;

      const coords = overlay.bounds.map((pt) => [pt[0], pt[1]]) as [
        [number, number],
        [number, number],
        [number, number],
        [number, number]
      ];

      map.addSource(sourceId, {
        type: "image",
        url: overlay.png_url,
        coordinates: coords,
      });

      map.addLayer(
        {
          id: layerId,
          type: "raster",
          source: sourceId,
          layout: { visibility: visible ? "visible" : "none" },
          paint: {
            "raster-opacity": overlayOpacity,
            "raster-fade-duration": 150,
          },
        },
        map.getLayer(beforeId) ? beforeId : undefined
      );
    };

    syncRasterOverlay(
      "src-ndvi-raster",
      "layer-ndvi-raster",
      analysis?.raster_overlay,
      layers.ndvi,
      "layer-zones-fill"
    );
    syncRasterOverlay(
      "src-ndwi-raster",
      "layer-ndwi-raster",
      analysis?.ndwi_overlay,
      layers.ndwi,
      "layer-zones-fill"
    );
  }, [analysis, mapReady]);

  // Update raster visibility & opacity dynamically without recreating sources
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;

    const setVis = (id: string, visible: boolean) => {
      if (map.getLayer(id)) {
        map.setLayoutProperty(id, "visibility", visible ? "visible" : "none");
      }
    };

    setVis("layer-boundary-fill", layers.boundary);
    setVis("layer-boundary-line", layers.boundary);
    setVis("layer-ndvi-raster", layers.ndvi);
    setVis("layer-ndwi-raster", layers.ndwi);
    setVis("layer-zones-fill", layers.zones);
    setVis("layer-zones-outline", layers.zones);
    setVis("layer-tramlines", layers.tramlines);

    if (map.getLayer("layer-ndvi-raster")) {
      map.setPaintProperty("layer-ndvi-raster", "raster-opacity", overlayOpacity);
    }
    if (map.getLayer("layer-ndwi-raster")) {
      map.setPaintProperty("layer-ndwi-raster", "raster-opacity", overlayOpacity);
    }
    if (map.getLayer("layer-zones-fill")) {
      map.setPaintProperty(
        "layer-zones-fill",
        "fill-opacity",
        selectedZoneId
          ? ["case", ["==", ["get", "zone_id"], selectedZoneId], 0.78, 0.28]
          : Math.min(0.65, overlayOpacity * 0.7)
      );
    }
  }, [layers, overlayOpacity, selectedZoneId, mapReady]);

  // Sync Management Zone GeoJSON
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const src = map.getSource("src-zones") as maplibregl.GeoJSONSource | undefined;
    if (src) {
      src.setData(
        (analysis?.management_zones_geojson || emptyFeatureCollection()) as unknown as GeoJSON.FeatureCollection
      );
    }
  }, [analysis?.management_zones_geojson, mapReady]);

  // Sync AB Tractor Tramlines GeoJSON
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const src = map.getSource("src-tramlines") as maplibregl.GeoJSONSource | undefined;
    if (src) {
      src.setData(
        (tramlines || emptyFeatureCollection()) as unknown as GeoJSON.FeatureCollection
      );
    }
  }, [tramlines, mapReady]);

  // Sync Scouting Pin Markers
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;

    markersRef.current.forEach((m) => m.remove());
    markersRef.current = [];

    if (!layers.pins || !analysis?.scouting_pins?.length) return;

    const createPinMarker = (pin: ScoutingPin) => {
      const el = document.createElement("button");
      el.type = "button";
      const isHigh = pin.severity?.toUpperCase() === "HIGH";
      const isSelected = selectedPinNumber === pin.pin_number;
      el.className = [
        "flex items-center justify-center rounded-full font-bold text-xs shadow-lg transition-transform cursor-pointer border-2",
        isHigh
          ? "bg-red-600 text-white border-red-200"
          : "bg-amber-500 text-slate-950 border-amber-100",
        isSelected ? "w-8 h-8 scale-115 ring-4 ring-white/40" : "w-7 h-7 hover:scale-110",
      ].join(" ");
      el.textContent = String(pin.pin_number);
      el.title = pin.title;

      const popupHtml = `
        <div style="min-width:220px;font-size:12px;line-height:1.45;">
          <div style="font-weight:700;color:#fff;margin-bottom:4px;">
            Pin #${pin.pin_number}: ${pin.title}
          </div>
          <div style="color:${isHigh ? "#fca5a5" : "#fcd34d"};font-weight:600;margin-bottom:4px;">
            Severity: ${pin.severity} &bull; ${pin.pin_type}
          </div>
          <div style="color:#cbd5e1;">${pin.description}</div>
          <div style="margin-top:6px;color:#94a3b8;font-size:11px;">
            Coord: ${pin.coordinates[0].toFixed(5)}, ${pin.coordinates[1].toFixed(5)}
          </div>
        </div>
      `;

      const popup = new maplibregl.Popup({ offset: 18 }).setHTML(popupHtml);
      const marker = new maplibregl.Marker({ element: el })
        .setLngLat(pin.coordinates)
        .setPopup(popup)
        .addTo(map);

      el.addEventListener("click", () => {
        onSelectPin(pin.pin_number);
      });

      if (isSelected) {
        marker.togglePopup();
      }
      return marker;
    };

    markersRef.current = analysis.scouting_pins.map(createPinMarker);
  }, [analysis?.scouting_pins, layers.pins, selectedPinNumber, mapReady, onSelectPin]);

  // Sync Drawing Preview GeoJSON
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const src = map.getSource("src-draw") as maplibregl.GeoJSONSource | undefined;
    if (!src) return;

    const features: GeoJSON.Feature[] = drawPoints.map((pt, idx) => ({
      type: "Feature",
      geometry: { type: "Point", coordinates: pt },
      properties: { idx },
    }));

    if (drawPoints.length === 2) {
      features.push({
        type: "Feature",
        geometry: { type: "LineString", coordinates: drawPoints },
        properties: {},
      });
    } else if (drawPoints.length >= 3) {
      features.push({
        type: "Feature",
        geometry: {
          type: "Polygon",
          coordinates: [[...drawPoints, drawPoints[0]]],
        },
        properties: {},
      });
    }

    src.setData({ type: "FeatureCollection", features });
  }, [drawPoints, mapReady]);

  const handleFinishDraw = () => {
    if (drawPoints.length < 3) return;
    const closed: GeoJSONPolygon = {
      type: "Polygon",
      coordinates: [[...drawPoints, drawPoints[0]]],
    };
    setDrawPoints([]);
    onToggleDrawing(false);
    onCompleteDrawnPolygon(closed);
  };

  const handleCancelDraw = () => {
    setDrawPoints([]);
    onToggleDrawing(false);
  };

  return (
    <div className="relative h-full w-full overflow-hidden bg-slate-950">
      <div ref={containerRef} className="h-full w-full" />

      {/* Top-Left Map Controls: Globe/2D + Basemap + Draw Field */}
      <div className="pointer-events-none absolute left-3 top-3 z-10 flex flex-wrap items-center gap-2">
        <div className="pointer-events-auto flex items-center gap-1 rounded-xl border border-emerald-900/60 bg-slate-950/90 p-1 backdrop-blur">
          <button
            type="button"
            onClick={() => setIsGlobe(true)}
            className={`flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium transition ${
              isGlobe
                ? "bg-emerald-600 text-white"
                : "text-slate-300 hover:bg-slate-800"
            }`}
          >
            <Globe2 className="h-3.5 w-3.5" />
            3D Globe
          </button>
          <button
            type="button"
            onClick={() => setIsGlobe(false)}
            className={`flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium transition ${
              !isGlobe
                ? "bg-emerald-600 text-white"
                : "text-slate-300 hover:bg-slate-800"
            }`}
          >
            <MapIcon className="h-3.5 w-3.5" />
            2D Map
          </button>
        </div>

        <div className="pointer-events-auto flex items-center gap-1 rounded-xl border border-emerald-900/60 bg-slate-950/90 p-1 backdrop-blur">
          {(["satellite", "streets", "dark"] as BasemapId[]).map((id) => (
            <button
              key={id}
              type="button"
              onClick={() => setBasemap(id)}
              className={`rounded-lg px-2.5 py-1.5 text-xs font-medium capitalize transition ${
                basemap === id
                  ? "bg-slate-800 text-emerald-300"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              {id}
            </button>
          ))}
        </div>

        <button
          type="button"
          onClick={() => {
            if (isDrawing) {
              handleCancelDraw();
            } else {
              setDrawPoints([]);
              onToggleDrawing(true);
            }
          }}
          className={`pointer-events-auto flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold backdrop-blur transition ${
            isDrawing
              ? "border-amber-400 bg-amber-500/20 text-amber-200"
              : "border-emerald-900/60 bg-slate-950/90 text-slate-200 hover:border-emerald-500/50"
          }`}
        >
          <Pencil className="h-3.5 w-3.5" />
          {isDrawing ? "Drawing Field..." : "Draw Field Polygon"}
        </button>

        <button
          type="button"
          onClick={() => {
            const map = mapRef.current;
            if (!map) return;
            map.fitBounds(computePolygonBounds(activeGeometry), {
              padding: 70,
              duration: 900,
              maxZoom: 16,
            });
          }}
          className="pointer-events-auto flex items-center gap-1.5 rounded-xl border border-emerald-900/60 bg-slate-950/90 px-3 py-2 text-xs font-medium text-slate-200 backdrop-blur hover:border-emerald-500/50"
        >
          <Compass className="h-3.5 w-3.5 text-emerald-400" />
          Focus Field
        </button>
      </div>

      {/* Custom Drawing Banner */}
      {isDrawing && (
        <div className="absolute bottom-14 left-1/2 z-20 flex -translate-x-1/2 items-center gap-2 rounded-xl border border-amber-400/50 bg-slate-950/95 px-4 py-2.5 text-xs shadow-xl backdrop-blur">
          <span className="font-medium text-amber-200">
            Click map to place vertices ({drawPoints.length} placed)
          </span>
          <button
            type="button"
            disabled={drawPoints.length === 0}
            onClick={() => setDrawPoints((p) => p.slice(0, -1))}
            className="flex items-center gap-1 rounded-lg bg-slate-800 px-2.5 py-1 text-slate-200 hover:bg-slate-700 disabled:opacity-40"
          >
            <RotateCcw className="h-3 w-3" />
            Undo
          </button>
          <button
            type="button"
            disabled={drawPoints.length < 3}
            onClick={handleFinishDraw}
            className="flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1 font-semibold text-white hover:bg-emerald-500 disabled:opacity-40"
          >
            <Check className="h-3.5 w-3.5" />
            Use Field
          </button>
          <button
            type="button"
            onClick={handleCancelDraw}
            className="flex items-center gap-1 rounded-lg bg-slate-800 px-2 py-1 text-slate-300 hover:bg-slate-700"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Bottom-Right Layer Controls */}
      <div className="absolute bottom-4 right-3 z-10 w-60 rounded-xl border border-emerald-900/60 bg-slate-950/92 shadow-xl backdrop-blur">
        <button
          type="button"
          onClick={() => setLayersPanelOpen((o) => !o)}
          className="flex w-full items-center justify-between px-3 py-2 text-xs font-semibold text-slate-200"
        >
          <span className="flex items-center gap-1.5">
            <Layers className="h-3.5 w-3.5 text-emerald-400" />
            Map Layers
          </span>
          <span className="text-[11px] text-slate-400">
            {layersPanelOpen ? "Hide" : "Show"}
          </span>
        </button>

        {layersPanelOpen && (
          <div className="space-y-1.5 border-t border-emerald-950 px-3 py-2.5 text-xs">
            {(
              [
                { key: "boundary", label: "Field Boundary", swatch: "bg-emerald-400" },
                { key: "ndvi", label: "NDVI Heatmap", swatch: "bg-gradient-to-r from-red-500 via-yellow-400 to-green-500" },
                { key: "ndwi", label: "NDWI Moisture", swatch: "bg-gradient-to-r from-orange-500 via-amber-200 to-blue-500" },
                { key: "zones", label: "Management Zones", swatch: "bg-lime-500" },
                { key: "tramlines", label: "12m AB Tramlines", swatch: "bg-sky-400" },
                { key: "pins", label: "Scouting Pins", swatch: "bg-red-500" },
              ] as const
            ).map((item) => {
              const active = layers[item.key];
              return (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => onToggleLayer(item.key)}
                  className={`flex w-full items-center justify-between rounded-lg px-2 py-1.5 transition ${
                    active ? "bg-slate-900 text-slate-100" : "text-slate-500 hover:bg-slate-900/50"
                  }`}
                >
                  <span className="flex items-center gap-2">
                    <span className={`h-2.5 w-4 rounded-sm ${item.swatch}`} />
                    {item.label}
                  </span>
                  {active ? (
                    <Eye className="h-3.5 w-3.5 text-emerald-400" />
                  ) : (
                    <EyeOff className="h-3.5 w-3.5 text-slate-600" />
                  )}
                </button>
              );
            })}

            <div className="pt-1.5">
              <div className="mb-1 flex justify-between text-[11px] text-slate-400">
                <span>Overlay Opacity</span>
                <span>{Math.round(overlayOpacity * 100)}%</span>
              </div>
              <input
                type="range"
                min={0.15}
                max={1}
                step={0.05}
                value={overlayOpacity}
                onChange={(e) => onChangeOpacity(Number(e.target.value))}
                className="w-full accent-emerald-500"
              />
            </div>
          </div>
        )}
      </div>

      {/* Color Legends (bottom-left above scale) */}
      {analysis && (layers.ndvi || layers.ndwi) && (
        <div className="pointer-events-none absolute bottom-12 left-3 z-10 flex flex-col gap-1.5">
          {layers.ndvi && (
            <div className="rounded-lg border border-emerald-900/60 bg-slate-950/90 px-2.5 py-1.5 text-[10px] backdrop-blur">
              <div className="mb-1 font-semibold text-slate-200">NDVI Vigor Scale</div>
              <div className="h-2 w-40 rounded-full bg-gradient-to-r from-red-600 via-yellow-400 to-green-600" />
              <div className="mt-0.5 flex justify-between text-slate-400">
                <span>0.20 (Bare/Stress)</span>
                <span>0.85+ (Dense)</span>
              </div>
            </div>
          )}
          {layers.ndwi && (
            <div className="rounded-lg border border-emerald-900/60 bg-slate-950/90 px-2.5 py-1.5 text-[10px] backdrop-blur">
              <div className="mb-1 font-semibold text-slate-200">NDWI Leaf Water Scale</div>
              <div className="h-2 w-40 rounded-full bg-gradient-to-r from-red-600 via-amber-200 to-blue-600" />
              <div className="mt-0.5 flex justify-between text-slate-400">
                <span>-0.30 (Dry)</span>
                <span>+0.55 (Moist)</span>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

