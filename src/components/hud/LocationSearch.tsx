"use client";

import { useEffect, useRef, useState } from "react";
import { Loader2, MapPin, Search, X } from "lucide-react";
import { searchPlaces, type GeocodedPlace } from "@/lib/geo/geocode";

interface LocationSearchProps {
  onSelectPlace: (place: GeocodedPlace) => void;
}

export function LocationSearch({ onSelectPlace }: LocationSearchProps) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<GeocodedPlace[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [isOpen, setIsOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const handleOutsideClick = (e: MouseEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(e.target as Node)
      ) {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, []);

  useEffect(() => {
    const trimmed = query.trim();
    if (trimmed.length < 2) {
      setResults([]);
      setError(null);
      setIsSearching(false);
      return;
    }

    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setIsSearching(true);
      setError(null);
      try {
        const places = await searchPlaces(trimmed, controller.signal);
        if (!controller.signal.aborted) {
          setResults(places);
          setIsOpen(true);
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(
            err instanceof Error ? err.message : "Unable to search locations."
          );
          setResults([]);
        }
      } finally {
        if (!controller.signal.aborted) {
          setIsSearching(false);
        }
      }
    }, 280);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query]);

  const handleChoose = (place: GeocodedPlace) => {
    setQuery(place.name);
    setIsOpen(false);
    onSelectPlace(place);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (results.length > 0) {
      handleChoose(results[0]);
    }
  };

  return (
    <div
      ref={containerRef}
      className="pointer-events-auto relative w-full max-w-[340px]"
    >
      <form
        onSubmit={handleSubmit}
        className="flex items-center gap-2 rounded-2xl border border-white/12 bg-[#111614]/85 px-3.5 py-2 text-zinc-100 shadow-2xl backdrop-blur-xl transition-colors focus-within:border-emerald-400/50"
      >
        {isSearching ? (
          <Loader2 className="h-4 w-4 shrink-0 animate-spin text-emerald-400" />
        ) : (
          <Search className="h-4 w-4 shrink-0 text-emerald-400" />
        )}
        <input
          type="text"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setIsOpen(true);
          }}
          onFocus={() => {
            if (results.length > 0) setIsOpen(true);
          }}
          placeholder="Search city, region, or farm..."
          aria-label="Search location"
          className="w-full bg-transparent text-xs text-zinc-100 placeholder:text-zinc-400 focus:outline-none"
        />
        {query && (
          <button
            type="button"
            onClick={() => {
              setQuery("");
              setResults([]);
              setIsOpen(false);
            }}
            aria-label="Clear search"
            className="cursor-pointer rounded-full p-0.5 text-zinc-400 transition-colors hover:bg-white/10 hover:text-white"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        )}
      </form>

      {isOpen && (results.length > 0 || error) && (
        <div className="absolute top-full right-0 left-0 z-30 mt-2 overflow-hidden rounded-2xl border border-white/12 bg-[#111614]/95 shadow-2xl backdrop-blur-xl">
          {error ? (
            <p className="px-3.5 py-2.5 text-xs text-red-300">{error}</p>
          ) : (
            <ul className="max-h-60 divide-y divide-white/8 overflow-y-auto">
              {results.map((place) => (
                <li key={place.id}>
                  <button
                    type="button"
                    onClick={() => handleChoose(place)}
                    className="flex w-full cursor-pointer items-start gap-2.5 px-3.5 py-2.5 text-left transition-colors hover:bg-emerald-500/15"
                  >
                    <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                    <div className="min-w-0">
                      <p className="truncate text-xs font-medium text-zinc-100">
                        {place.name}
                      </p>
                      <p className="truncate text-[11px] text-zinc-400">
                        {place.subtitle}
                      </p>
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
