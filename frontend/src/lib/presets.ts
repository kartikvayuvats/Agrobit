import { FieldPreset, RegionBookmark } from "@/types/agrobit";

// Exact Bhopal reference coordinates preserved from backend/app/config.py
export const FIELD_PRESETS: FieldPreset[] = [
  {
    id: "mp_demo_bhopal",
    field_code: "MP_DEMO_PARCEL",
    name: "Bhopal Reference Parcel",
    location: "Bhopal Area, Madhya Pradesh, India",
    crop_type: "Soybean",
    center: [77.4125, 23.26],
    zoom: 14.5,
    geometry: {
      type: "Polygon",
      coordinates: [
        [
          [77.408, 23.264],
          [77.417, 23.264],
          [77.417, 23.256],
          [77.408, 23.256],
          [77.408, 23.264],
        ],
      ],
    },
  },
];

// Agricultural region bookmarks for map navigation without inventing farm polygons
export const REGION_BOOKMARKS: RegionBookmark[] = [
  {
    id: "india_globe",
    label: "Global / India View",
    subtitle: "3D Earth Overview",
    center: [77.4, 22.8],
    zoom: 3.6,
  },
  {
    id: "kothri_kalan_mp",
    label: "Kothri Kalan, MP",
    subtitle: "Sehore Agricultural Belt (Draw or Paste Field)",
    center: [76.963, 23.068],
    zoom: 14.2,
  },
  {
    id: "bhopal_mp",
    label: "Bhopal Reference Area, MP",
    subtitle: "Configured Sentinel-2 Reference Site",
    center: [77.4125, 23.26],
    zoom: 14.5,
  },
  {
    id: "indore_malwa_mp",
    label: "Malwa Plateau, MP",
    subtitle: "Soybean & Wheat Cropping Region",
    center: [75.8577, 22.7196],
    zoom: 13.0,
  },
];

export const ZONE_COLORS: Record<number, { fill: string; stroke: string; badge: string }> = {
  1: { fill: "#16a34a", stroke: "#4ade80", badge: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40" },
  2: { fill: "#84cc16", stroke: "#bef264", badge: "bg-lime-500/20 text-lime-300 border-lime-500/40" },
  3: { fill: "#f59e0b", stroke: "#fcd34d", badge: "bg-amber-500/20 text-amber-300 border-amber-500/40" },
  4: { fill: "#ef4444", stroke: "#fca5a5", badge: "bg-red-500/20 text-red-300 border-red-500/40" },
};

