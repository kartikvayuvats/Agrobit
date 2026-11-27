"use client";

import {
  forwardRef,
  useEffect,
  useImperativeHandle,
  useRef,
  useState,
} from "react";
import mapboxgl from "mapbox-gl";
import MapboxDraw from "@mapbox/mapbox-gl-draw";
import { AlertTriangle, KeyRound } from "lucide-react";
import {
  INITIAL_MAP_ZOOM,
  MAPBOX_STREETS_STYLE_URL,
  MAPBOX_STYLE_URL,
  SALINAS_VALLEY_CENTER,
} from "@/lib/geo/constants";
import {
  enableSatelliteFallback,
  syncEarth3dMode,
  syncNdviLayer,
  syncSatelliteVisibility,
  syncTramlinesLayer,
} from "@/lib/map/layers";
import type {
  LayerVisibility,
  NdviOverlaySource,
  PolygonFeature,
  TramlinesGeoJson,
} from "@/types/field";

export type DrawMode = "simple_select" | "draw_polygon" | "direct_select";

export interface FieldMapHandle {
  startDrawing: () => void;
  clearDrawing: () => void;
  flyToLocation: (
    center: [number, number],
    bbox?: [number, number, number, number]
  ) => void;
}

interface FieldMapProps {
  onPolygonChange: (polygon: PolygonFeature | null) => void;
  onDrawModeChange?: (mode: DrawMode) => void;
  layerVisibility: LayerVisibility;
  ndviSource: NdviOverlaySource | null;
  tramlinesGeoJson: TramlinesGeoJson | null;
}

const DRAW_STYLES = [
  {
    id: "gl-draw-polygon-fill-inactive",
    type: "fill",
    filter: ["all", ["==", "active", "false"], ["==", "$type", "Polygon"]],
    paint: {
      "fill-color": "#10b981",
      "fill-opacity": 0.14,
    },
  },
  {
    id: "gl-draw-polygon-fill-active",
    type: "fill",
    filter: ["all", ["==", "active", "true"], ["==", "$type", "Polygon"]],
    paint: {
      "fill-color": "#34d399",
      "fill-opacity": 0.2,
    },
  },
  {
    id: "gl-draw-polygon-stroke-inactive",
    type: "line",
    filter: ["all", ["==", "active", "false"], ["==", "$type", "Polygon"]],
    layout: { "line-cap": "round", "line-join": "round" },
    paint: {
      "line-color": "#10b981",
      "line-width": 2.25,
    },
  },
  {
    id: "gl-draw-polygon-stroke-active",
    type: "line",
    filter: ["all", ["==", "active", "true"], ["==", "$type", "Polygon"]],
    layout: { "line-cap": "round", "line-join": "round" },
    paint: {
      "line-color": "#6ee7b7",
      "line-dasharray": [0.2, 2],
      "line-width": 2.5,
    },
  },
  {
    id: "gl-draw-line-active",
    type: "line",
    filter: ["all", ["==", "$type", "LineString"], ["==", "active", "true"]],
    layout: { "line-cap": "round", "line-join": "round" },
    paint: {
      "line-color": "#6ee7b7",
      "line-dasharray": [0.2, 2],
      "line-width": 2,
    },
  },
  {
    id: "gl-draw-polygon-and-line-vertex-halo-active",
    type: "circle",
    filter: ["all", ["==", "meta", "vertex"], ["==", "$type", "Point"]],
    paint: {
      "circle-radius": 6,
      "circle-color": "#090d0b",
    },
  },
  {
    id: "gl-draw-polygon-and-line-vertex-active",
    type: "circle",
    filter: ["all", ["==", "meta", "vertex"], ["==", "$type", "Point"]],
    paint: {
      "circle-radius": 4,
      "circle-color": "#34d399",
    },
  },
  {
    id: "gl-draw-polygon-midpoint",
    type: "circle",
    filter: ["all", ["==", "$type", "Point"], ["==", "meta", "midpoint"]],
    paint: {
      "circle-radius": 3,
      "circle-color": "#a7f3d0",
    },
  },
];

export const FieldMap = forwardRef<FieldMapHandle, FieldMapProps>(
  function FieldMap(
    {
      onPolygonChange,
      onDrawModeChange,
      layerVisibility,
      ndviSource,
      tramlinesGeoJson,
    },
    ref
  ) {
    const containerRef = useRef<HTMLDivElement | null>(null);
    const mapRef = useRef<mapboxgl.Map | null>(null);
    const drawRef = useRef<MapboxDraw | null>(null);
    const mapLoadedRef = useRef(false);

    const onPolygonChangeRef = useRef(onPolygonChange);
    onPolygonChangeRef.current = onPolygonChange;

    const onDrawModeChangeRef = useRef(onDrawModeChange);
    onDrawModeChangeRef.current = onDrawModeChange;

    const latestLayersRef = useRef({
      layerVisibility,
      ndviSource,
      tramlinesGeoJson,
    });
    latestLayersRef.current = {
      layerVisibility,
      ndviSource,
      tramlinesGeoJson,
    };

    const accessToken = process.env.NEXT_PUBLIC_MAPBOX_ACCESS_TOKEN?.trim() ?? "";
    const [mapError, setMapError] = useState<string | null>(null);
    const fallbackEnabledRef = useRef(false);
    const prev3dRef = useRef(layerVisibility.is3dEarth);
    const prevSatelliteRef = useRef(layerVisibility.satellite);

    useImperativeHandle(
      ref,
      () => ({
        startDrawing: () => {
          const draw = drawRef.current;
          if (!draw) return;
          draw.changeMode("draw_polygon");
          onDrawModeChangeRef.current?.("draw_polygon");
        },
        clearDrawing: () => {
          const draw = drawRef.current;
          if (!draw) return;
          draw.deleteAll();
          draw.changeMode("simple_select");
          onDrawModeChangeRef.current?.("simple_select");
          onPolygonChangeRef.current(null);
        },
        flyToLocation: (center, bbox) => {
          const map = mapRef.current;
          if (!map) return;
          const is3d = latestLayersRef.current.layerVisibility.is3dEarth;
          if (bbox) {
            map.fitBounds(bbox, {
              padding: 80,
              pitch: is3d ? 38 : 0,
              bearing: is3d ? -12 : 0,
              maxZoom: 15,
              duration: 1200,
            });
          } else {
            map.flyTo({
              center,
              zoom: 13.5,
              pitch: is3d ? 38 : 0,
              bearing: is3d ? -12 : 0,
              duration: 1200,
            });
          }
        },
      }),
      []
    );

    useEffect(() => {
      if (!accessToken || !containerRef.current) {
        return;
      }

      mapboxgl.accessToken = accessToken;

      const map = new mapboxgl.Map({
        container: containerRef.current,
        style: MAPBOX_STYLE_URL,
        center: SALINAS_VALLEY_CENTER,
        zoom: INITIAL_MAP_ZOOM,
        pitch: latestLayersRef.current.layerVisibility.is3dEarth ? 38 : 0,
        bearing: latestLayersRef.current.layerVisibility.is3dEarth ? -12 : 0,
        projection: latestLayersRef.current.layerVisibility.is3dEarth
          ? "globe"
          : "mercator",
        attributionControl: false,
        antialias: true,
      });

      const navControl = new mapboxgl.NavigationControl({
        visualizePitch: true,
        showCompass: true,
      });
      map.addControl(navControl, "bottom-right");

      const scaleControl = new mapboxgl.ScaleControl({
        maxWidth: 120,
        unit: "metric",
      });
      map.addControl(scaleControl, "bottom-right");

      const draw = new MapboxDraw({
        displayControlsDefault: false,
        defaultMode: "simple_select",
        styles: DRAW_STYLES,
      });
      map.addControl(draw, "top-right");

      mapRef.current = map;
      drawRef.current = draw;

      const syncActivePolygon = (createdId?: string) => {
        const collection = draw.getAll();
        if (createdId && collection.features.length > 1) {
          for (const feature of collection.features) {
            if (feature.id && feature.id !== createdId) {
              draw.delete(String(feature.id));
            }
          }
        }

        const updated = draw.getAll();
        const firstPolygon = updated.features.find(
          (f): f is PolygonFeature => f.geometry.type === "Polygon"
        );
        onPolygonChangeRef.current(firstPolygon ?? null);
      };

      const handleCreate = (e: { features: GeoJSON.Feature[] }) => {
        const createdId = e.features[0]?.id ? String(e.features[0].id) : undefined;
        syncActivePolygon(createdId);
        onDrawModeChangeRef.current?.("simple_select");
      };

      const handleUpdate = () => {
        syncActivePolygon();
      };

      const handleDelete = () => {
        onPolygonChangeRef.current(null);
      };

      const handleModeChange = (e: { mode: string }) => {
        if (
          e.mode === "draw_polygon" ||
          e.mode === "simple_select" ||
          e.mode === "direct_select"
        ) {
          onDrawModeChangeRef.current?.(e.mode);
        }
      };

      const handleLoad = () => {
        mapLoadedRef.current = true;
        const {
          layerVisibility: vis,
          ndviSource: ndvi,
          tramlinesGeoJson: tram,
        } = latestLayersRef.current;

        enableSatelliteFallback(map, vis.satellite);
        fallbackEnabledRef.current = true;
        syncEarth3dMode(map, vis.is3dEarth);
        syncSatelliteVisibility(map, vis.satellite);
        syncNdviLayer(map, ndvi, vis.ndvi, vis.ndviOpacity);
        syncTramlinesLayer(map, tram, vis.tramlines);
      };

      const handleError = (e: {
        sourceId?: string;
        error?: { message?: string; status?: number };
      }) => {
        const status = e.error?.status;
        const message = e.error?.message ?? "";
        const sourceId = e.sourceId ?? "";
        const isTileRateLimit =
          status === 429 ||
          message.includes("429") ||
          sourceId.includes("satellite") ||
          sourceId.includes("dem");

        if (isTileRateLimit) {
          return;
        }

        if (message) {
          setMapError(message);
        }
      };

      map.on("load", handleLoad);
      map.on("error", handleError);
      map.on("draw.create", handleCreate);
      map.on("draw.update", handleUpdate);
      map.on("draw.delete", handleDelete);
      map.on("draw.modechange", handleModeChange);

      return () => {
        mapLoadedRef.current = false;
        map.off("load", handleLoad);
        map.off("error", handleError);
        map.off("draw.create", handleCreate);
        map.off("draw.update", handleUpdate);
        map.off("draw.delete", handleDelete);
        map.off("draw.modechange", handleModeChange);
        map.remove();
        mapRef.current = null;
        drawRef.current = null;
      };
    }, [accessToken]);

    useEffect(() => {
      const map = mapRef.current;
      if (!map || !mapLoadedRef.current) return;

      const reapplyCustomLayers = () => {
        const {
          layerVisibility: vis,
          ndviSource: ndvi,
          tramlinesGeoJson: tram,
        } = latestLayersRef.current;

        if (vis.satellite) {
          enableSatelliteFallback(map, true);
          fallbackEnabledRef.current = true;
        }
        syncEarth3dMode(map, vis.is3dEarth);
        syncSatelliteVisibility(map, vis.satellite);
        syncNdviLayer(map, ndvi, vis.ndvi, vis.ndviOpacity);
        syncTramlinesLayer(map, tram, vis.tramlines);
      };

      if (prevSatelliteRef.current !== layerVisibility.satellite) {
        prevSatelliteRef.current = layerVisibility.satellite;
        const draw = drawRef.current;
        const savedFeatures = draw ? draw.getAll() : null;

        map.once("style.load", () => {
          reapplyCustomLayers();
          if (
            draw &&
            savedFeatures &&
            savedFeatures.features.length > 0 &&
            draw.getAll().features.length === 0
          ) {
            draw.set(savedFeatures);
          }
        });

        map.setStyle(
          layerVisibility.satellite
            ? MAPBOX_STYLE_URL
            : MAPBOX_STREETS_STYLE_URL
        );
        return;
      }

      if (prev3dRef.current !== layerVisibility.is3dEarth) {
        prev3dRef.current = layerVisibility.is3dEarth;
        syncEarth3dMode(map, layerVisibility.is3dEarth);
        map.easeTo({
          pitch: layerVisibility.is3dEarth ? 38 : 0,
          bearing: layerVisibility.is3dEarth ? -12 : 0,
          duration: 600,
        });
      }

      syncSatelliteVisibility(map, layerVisibility.satellite);
      syncNdviLayer(
        map,
        ndviSource,
        layerVisibility.ndvi,
        layerVisibility.ndviOpacity
      );
      syncTramlinesLayer(map, tramlinesGeoJson, layerVisibility.tramlines);
    }, [layerVisibility, ndviSource, tramlinesGeoJson]);

    if (!accessToken) {
      return (
        <div className="relative flex h-full w-full items-center justify-center bg-[#0b0f0d] px-6 text-zinc-200">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_center,rgba(16,185,129,0.08)_0%,transparent_65%)]"
          />
          <div className="relative z-10 max-w-md rounded-2xl border border-white/10 bg-zinc-900/80 p-6 shadow-2xl backdrop-blur-xl">
            <div className="mb-3 flex items-center gap-2.5 text-emerald-400">
              <KeyRound className="h-5 w-5" />
              <h2 className="text-sm font-semibold tracking-wide uppercase">
                Mapbox Token Required
              </h2>
            </div>
            <p className="text-sm leading-relaxed text-zinc-300">
              Add your public Mapbox GL access token to{" "}
              <code className="rounded bg-white/10 px-1.5 py-0.5 font-mono text-xs text-emerald-300">
                .env.local
              </code>{" "}
              to load satellite imagery for Salinas Valley, California.
            </p>
            <pre className="mt-4 overflow-x-auto rounded-lg border border-white/10 bg-black/50 p-3 font-mono text-xs text-zinc-300">
              NEXT_PUBLIC_MAPBOX_ACCESS_TOKEN=pk.your_token_here
            </pre>
          </div>
        </div>
      );
    }

    return (
      <div className="relative h-full w-full bg-[#0b0f0d]">
        <div ref={containerRef} className="h-full w-full" />
        {mapError && (
          <div className="pointer-events-auto absolute top-4 left-1/2 z-30 flex -translate-x-1/2 items-center gap-2 rounded-xl border border-amber-500/30 bg-zinc-950/90 px-4 py-2 text-xs text-amber-200 shadow-lg backdrop-blur-md">
            <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" />
            <span>Map notice: {mapError}</span>
          </div>
        )}
      </div>
    );
  }
);
