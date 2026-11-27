"use client";

import { Activity, Globe, Layers, Route, Satellite } from "lucide-react";
import type { LayerVisibility } from "@/types/field";

interface LayerDockProps {
  visibility: LayerVisibility;
  hasNdviData: boolean;
  hasTramlinesData: boolean;
  onChange: (next: LayerVisibility) => void;
}

export function LayerDock({
  visibility,
  hasNdviData,
  hasTramlinesData,
  onChange,
}: LayerDockProps) {
  const toggle = (key: "satellite" | "ndvi" | "tramlines") => {
    onChange({
      ...visibility,
      [key]: !visibility[key],
    });
  };

  return (
    <nav
      aria-label="Map layer controls"
      className="pointer-events-auto flex flex-wrap items-center justify-center gap-1.5 rounded-2xl border border-white/10 bg-[#111614]/85 p-1.5 text-xs text-zinc-200 shadow-2xl backdrop-blur-xl"
    >
      <div className="hidden items-center gap-1.5 px-2.5 text-[11px] font-medium text-zinc-400 sm:flex">
        <Layers className="h-3.5 w-3.5 text-emerald-400" />
        <span>Layers</span>
      </div>

      <DockButton
        active={visibility.satellite}
        onClick={() => toggle("satellite")}
        icon={<Satellite className="h-3.5 w-3.5" />}
        label="Satellite"
      />

      <DockButton
        active={visibility.ndvi}
        available={hasNdviData}
        onClick={() => toggle("ndvi")}
        icon={<Activity className="h-3.5 w-3.5" />}
        label="NDVI"
      />

      {visibility.ndvi && hasNdviData && (
        <div className="flex items-center gap-2 rounded-xl border border-white/8 bg-black/30 px-2.5 py-1.5">
          <span className="text-[10px] text-zinc-400">Opacity</span>
          <input
            type="range"
            min={0.15}
            max={1}
            step={0.05}
            value={visibility.ndviOpacity}
            onChange={(e) =>
              onChange({
                ...visibility,
                ndviOpacity: Number(e.target.value),
              })
            }
            aria-label="NDVI overlay opacity"
            className="h-1 w-16 cursor-pointer accent-emerald-400"
          />
        </div>
      )}

      <DockButton
        active={visibility.tramlines}
        available={hasTramlinesData}
        onClick={() => toggle("tramlines")}
        icon={<Route className="h-3.5 w-3.5" />}
        label="Tramlines"
      />

      <DockButton
        active={visibility.is3dEarth}
        onClick={() =>
          onChange({
            ...visibility,
            is3dEarth: !visibility.is3dEarth,
          })
        }
        icon={<Globe className="h-3.5 w-3.5" />}
        label="3D Earth"
      />
    </nav>
  );
}

interface DockButtonProps {
  active: boolean;
  available?: boolean;
  onClick: () => void;
  icon: React.ReactNode;
  label: string;
}

function DockButton({
  active,
  available = true,
  onClick,
  icon,
  label,
}: DockButtonProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      title={
        available
          ? `Toggle ${label} layer`
          : `${label} layer (awaiting analysis data)`
      }
      className={`flex cursor-pointer items-center gap-1.5 rounded-xl px-3 py-1.5 font-medium transition-all ${
        active
          ? "border border-emerald-400/35 bg-emerald-500/20 text-emerald-200 shadow-sm"
          : "border border-transparent bg-white/5 text-zinc-400 hover:bg-white/10 hover:text-zinc-200"
      }`}
    >
      {icon}
      <span>{label}</span>
      {!available && (
        <span
          aria-hidden="true"
          className="h-1.5 w-1.5 rounded-full bg-zinc-500"
        />
      )}
    </button>
  );
}
