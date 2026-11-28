-- Agrobit Spatial Database Schema (PostgreSQL + PostGIS on Supabase)
-- Project: agrobit (ap-south-1)

-- 1. Enable PostGIS Extension
CREATE EXTENSION IF NOT EXISTS postgis;

-- 2. Farms Table
CREATE TABLE IF NOT EXISTS public.farms (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    owner_name TEXT NOT NULL,
    location_region TEXT DEFAULT 'Bhopal Area, Madhya Pradesh',
    created_at TIMESTAMPTZ DEFAULT now()
);

-- 3. Parcels / Fields Table (Spatial Polygon in EPSG:4326)
CREATE TABLE IF NOT EXISTS public.parcels (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    farm_id UUID NOT NULL REFERENCES public.farms(id) ON DELETE CASCADE,
    field_code TEXT NOT NULL UNIQUE,
    crop_type TEXT NOT NULL,
    planting_date DATE,
    sub_region TEXT,
    soil_type TEXT,
    irrigation_type TEXT,
    boundary GEOMETRY(Polygon, 4326) NOT NULL,
    area_hectares NUMERIC(8, 2),
    created_at TIMESTAMPTZ DEFAULT now()
);

-- Ensure new parcel metadata columns exist if upgrading an older schema
ALTER TABLE public.parcels ADD COLUMN IF NOT EXISTS sub_region TEXT;
ALTER TABLE public.parcels ADD COLUMN IF NOT EXISTS soil_type TEXT;
ALTER TABLE public.parcels ADD COLUMN IF NOT EXISTS irrigation_type TEXT;

CREATE INDEX IF NOT EXISTS idx_parcels_farm_id ON public.parcels (farm_id);
CREATE INDEX IF NOT EXISTS idx_parcels_boundary ON public.parcels USING GIST (boundary);

-- 4. Historical Satellite Scans Table (Time-Series)
CREATE TABLE IF NOT EXISTS public.satellite_scans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    parcel_id UUID NOT NULL REFERENCES public.parcels(id) ON DELETE CASCADE,
    satellite_name TEXT DEFAULT 'SENTINEL-2C',
    sensing_date DATE NOT NULL,
    cloud_cover_pct NUMERIC(5, 2) DEFAULT 0.0,
    mean_ndvi NUMERIC(4, 3) NOT NULL,
    mean_ndwi NUMERIC(4, 3) NOT NULL,
    stress_zone_pct NUMERIC(5, 2) NOT NULL,
    source TEXT DEFAULT 'STAC_LIVE',
    heatmap_raster_url TEXT,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_scans_parcel_date ON public.satellite_scans (parcel_id, sensing_date DESC);

-- 5. Field Scouting Pins (Spatial Points in EPSG:4326)
CREATE TABLE IF NOT EXISTS public.scouting_pins (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    parcel_id UUID NOT NULL REFERENCES public.parcels(id) ON DELETE CASCADE,
    pin_number INT NOT NULL,
    pin_type TEXT NOT NULL,
    severity TEXT DEFAULT 'HIGH',
    coordinates GEOMETRY(Point, 4326) NOT NULL,
    title TEXT,
    notes TEXT,
    estimated_loss_usd NUMERIC(10, 2),
    is_resolved BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_pins_parcel_id ON public.scouting_pins (parcel_id);
CREATE INDEX IF NOT EXISTS idx_pins_coordinates ON public.scouting_pins USING GIST (coordinates);

-- 6. Enable Row Level Security (RLS) on all public tables
ALTER TABLE public.farms ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.parcels ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.satellite_scans ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.scouting_pins ENABLE ROW LEVEL SECURITY;

-- Public read policies for Agrobit demo & dashboard queries (idempotent)
DROP POLICY IF EXISTS "Public read farms" ON public.farms;
CREATE POLICY "Public read farms" ON public.farms FOR SELECT TO anon, authenticated USING (true);

DROP POLICY IF EXISTS "Public read parcels" ON public.parcels;
CREATE POLICY "Public read parcels" ON public.parcels FOR SELECT TO anon, authenticated USING (true);

DROP POLICY IF EXISTS "Public read satellite_scans" ON public.satellite_scans;
CREATE POLICY "Public read satellite_scans" ON public.satellite_scans FOR SELECT TO anon, authenticated USING (true);

DROP POLICY IF EXISTS "Public read scouting_pins" ON public.scouting_pins;
CREATE POLICY "Public read scouting_pins" ON public.scouting_pins FOR SELECT TO anon, authenticated USING (true);

-- 7. PostgREST Views for Backend / Frontend API Access
DROP VIEW IF EXISTS public.vit_bhopal_10km_pins_view;
DROP VIEW IF EXISTS public.vit_bhopal_10km_view;
DROP VIEW IF EXISTS public.kothri_kalan_detail_view;
DROP VIEW IF EXISTS public.parcel_detail_view;
DROP VIEW IF EXISTS public.satellite_scans_view;
DROP VIEW IF EXISTS public.scouting_pins_view;

CREATE OR REPLACE VIEW public.satellite_scans_view
WITH (security_invoker = true) AS
SELECT
    s.id,
    f.name AS farm_name,
    f.location_region,
    p.sub_region,
    p.field_code,
    p.crop_type,
    p.area_hectares,
    s.satellite_name,
    s.sensing_date,
    s.cloud_cover_pct,
    s.mean_ndvi,
    s.mean_ndwi,
    s.stress_zone_pct,
    s.source,
    s.heatmap_raster_url,
    s.created_at
FROM public.satellite_scans s
JOIN public.parcels p ON p.id = s.parcel_id
JOIN public.farms f ON f.id = p.farm_id;

CREATE OR REPLACE VIEW public.scouting_pins_view
WITH (security_invoker = true) AS
SELECT
    sp.id,
    f.name AS farm_name,
    f.location_region,
    p.sub_region,
    p.field_code,
    sp.pin_number,
    sp.pin_type,
    sp.severity,
    ST_X(sp.coordinates)::float AS lng,
    ST_Y(sp.coordinates)::float AS lat,
    sp.title,
    sp.notes,
    sp.estimated_loss_usd,
    sp.is_resolved,
    sp.created_at
FROM public.scouting_pins sp
JOIN public.parcels p ON p.id = sp.parcel_id
JOIN public.farms f ON f.id = p.farm_id;

-- Detailed Parcel Overview View (combines farm info, spatial metrics, latest scan, and pin totals)
CREATE OR REPLACE VIEW public.parcel_detail_view
WITH (security_invoker = true) AS
SELECT
    p.id AS parcel_id,
    p.field_code,
    f.name AS farm_name,
    f.owner_name,
    f.location_region,
    p.sub_region,
    p.crop_type,
    p.planting_date,
    p.soil_type,
    p.irrigation_type,
    p.area_hectares,
    ROUND(ST_Perimeter(p.boundary::geography)::numeric, 2) AS perimeter_meters,
    ST_X(ST_Centroid(p.boundary))::float AS centroid_lng,
    ST_Y(ST_Centroid(p.boundary))::float AS centroid_lat,
    ST_AsGeoJSON(p.boundary)::jsonb AS boundary_geojson,
    ls.sensing_date AS latest_sensing_date,
    ls.satellite_name AS latest_satellite_name,
    ls.mean_ndvi AS latest_mean_ndvi,
    ls.mean_ndwi AS latest_mean_ndwi,
    ls.stress_zone_pct AS latest_stress_zone_pct,
    ls.cloud_cover_pct AS latest_cloud_cover_pct,
    ls.source AS latest_source,
    CASE
        WHEN ls.mean_ndvi IS NULL THEN 'No Scan Data'
        WHEN ls.mean_ndvi > 0.75 THEN 'Zone 1: Optimal'
        WHEN ls.mean_ndvi >= 0.60 THEN 'Zone 2: Moderate'
        WHEN ls.mean_ndvi >= 0.45 THEN 'Zone 3: Caution'
        ELSE 'Zone 4: Severe Stress'
    END AS ndvi_health_zone,
    COALESCE(sc.total_scans, 0) AS total_scans,
    COALESCE(ps.total_pins, 0) AS total_pins,
    COALESCE(ps.unresolved_pins, 0) AS unresolved_pins,
    COALESCE(ps.high_severity_pins, 0) AS high_severity_pins,
    COALESCE(ps.total_estimated_loss_usd, 0.00) AS total_estimated_loss_usd,
    p.created_at
FROM public.parcels p
JOIN public.farms f ON f.id = p.farm_id
LEFT JOIN LATERAL (
    SELECT
        s.sensing_date,
        s.satellite_name,
        s.mean_ndvi,
        s.mean_ndwi,
        s.stress_zone_pct,
        s.cloud_cover_pct,
        s.source
    FROM public.satellite_scans s
    WHERE s.parcel_id = p.id
    ORDER BY s.sensing_date DESC
    LIMIT 1
) ls ON true
LEFT JOIN (
    SELECT
        parcel_id,
        COUNT(*)::int AS total_scans
    FROM public.satellite_scans
    GROUP BY parcel_id
) sc ON sc.parcel_id = p.id
LEFT JOIN (
    SELECT
        parcel_id,
        COUNT(*)::int AS total_pins,
        COUNT(*) FILTER (WHERE NOT is_resolved)::int AS unresolved_pins,
        COUNT(*) FILTER (WHERE severity = 'HIGH' AND NOT is_resolved)::int AS high_severity_pins,
        COALESCE(SUM(estimated_loss_usd), 0.00)::numeric(10, 2) AS total_estimated_loss_usd
    FROM public.scouting_pins
    GROUP BY parcel_id
) ps ON ps.parcel_id = p.id;

-- Focused Detailed View for Kothri Kalan, Bhopal-Indore Corridor
CREATE OR REPLACE VIEW public.kothri_kalan_detail_view
WITH (security_invoker = true) AS
SELECT *
FROM public.parcel_detail_view
WHERE location_region ILIKE '%Kothri Kalan%'
   OR sub_region ILIKE '%Kothri Kalan%'
   OR field_code LIKE 'KTH_%';

-- 10 km Radius Spatial View centered on VIT Bhopal University (23.077537 N, 76.849083 E)
CREATE OR REPLACE VIEW public.vit_bhopal_10km_view
WITH (security_invoker = true) AS
SELECT
    pd.*,
    ROUND((
        ST_Distance(
            ST_Centroid(p.boundary)::geography,
            ST_SetSRID(ST_MakePoint(76.849083, 23.077537), 4326)::geography
        ) / 1000.0
    )::numeric, 2) AS distance_from_vit_bhopal_km,
    TRUE AS within_10km_vit_bhopal
FROM public.parcel_detail_view pd
JOIN public.parcels p ON p.id = pd.parcel_id
WHERE ST_DWithin(
    p.boundary::geography,
    ST_SetSRID(ST_MakePoint(76.849083, 23.077537), 4326)::geography,
    10000
)
ORDER BY distance_from_vit_bhopal_km ASC;

-- Scouting Pins within 10 km Radius of VIT Bhopal University (23.077537 N, 76.849083 E)
CREATE OR REPLACE VIEW public.vit_bhopal_10km_pins_view
WITH (security_invoker = true) AS
SELECT
    sp.id,
    f.name AS farm_name,
    p.field_code,
    p.sub_region,
    p.crop_type,
    sp.pin_number,
    sp.pin_type,
    sp.severity,
    ST_X(sp.coordinates)::float AS lng,
    ST_Y(sp.coordinates)::float AS lat,
    ROUND((
        ST_Distance(
            sp.coordinates::geography,
            ST_SetSRID(ST_MakePoint(76.849083, 23.077537), 4326)::geography
        ) / 1000.0
    )::numeric, 2) AS distance_from_vit_bhopal_km,
    sp.title,
    sp.notes,
    sp.estimated_loss_usd,
    sp.is_resolved,
    sp.created_at
FROM public.scouting_pins sp
JOIN public.parcels p ON p.id = sp.parcel_id
JOIN public.farms f ON f.id = p.farm_id
WHERE ST_DWithin(
    sp.coordinates::geography,
    ST_SetSRID(ST_MakePoint(76.849083, 23.077537), 4326)::geography,
    10000
)
ORDER BY distance_from_vit_bhopal_km ASC, sp.pin_number ASC;

GRANT SELECT ON public.satellite_scans_view TO anon, authenticated;
GRANT SELECT ON public.scouting_pins_view TO anon, authenticated;
GRANT SELECT ON public.parcel_detail_view TO anon, authenticated;
GRANT SELECT ON public.kothri_kalan_detail_view TO anon, authenticated;
GRANT SELECT ON public.vit_bhopal_10km_view TO anon, authenticated;
GRANT SELECT ON public.vit_bhopal_10km_pins_view TO anon, authenticated;
