-- Agrobit Illustrative Madhya Pradesh (Bhopal, Kothri Kalan & 10km VIT Bhopal Radius) Demo Seed Data
-- Note: Illustrative synthetic demo only (not a real farm or real satellite observation).

-- Make seed script safe to re-run by clearing previous synthetic demo farms (cascades to parcels, scans, pins)
DELETE FROM public.farms
WHERE name IN (
    'Agrobit Illustrative MP Farm',
    'Kothri Kalan Precision Ag Cluster',
    'VIT Bhopal 10km Agri-Corridor Belt'
);

-- ============================================================================
-- 1. Original Bhopal Area Demo Farm (1 Parcel, 4 Scans, 2 Pins — ~61 km from VIT Bhopal)
-- ============================================================================
WITH inserted_farm AS (
    INSERT INTO public.farms (name, owner_name, location_region)
    VALUES ('Agrobit Illustrative MP Farm', 'Kartik (Demo)', 'Bhopal Area, Madhya Pradesh')
    RETURNING id
),
inserted_parcel AS (
    INSERT INTO public.parcels (
        farm_id, field_code, crop_type, planting_date,
        sub_region, soil_type, irrigation_type, boundary, area_hectares
    )
    SELECT
        id,
        'MP_DEMO_PARCEL',
        'Soybean',
        '2026-07-15'::date,
        'Bhopal Central Demo Block',
        'Vertisol (Black Cotton Soil)',
        'Sub-Surface Drip',
        ST_GeomFromText('POLYGON((77.4080 23.2640, 77.4170 23.2640, 77.4170 23.2560, 77.4080 23.2560, 77.4080 23.2640))', 4326),
        ROUND((ST_Area(ST_GeomFromText('POLYGON((77.4080 23.2640, 77.4170 23.2640, 77.4170 23.2560, 77.4080 23.2560, 77.4080 23.2640))', 4326)::geography) / 10000.0)::numeric, 2)
    FROM inserted_farm
    RETURNING id
),
inserted_scans AS (
    INSERT INTO public.satellite_scans (parcel_id, satellite_name, sensing_date, cloud_cover_pct, mean_ndvi, mean_ndwi, stress_zone_pct, source)
    SELECT id, 'SENTINEL-2B', '2026-10-18'::date, 2.1, 0.795, 0.382, 3.2, 'SYNTHETIC_DEMO' FROM inserted_parcel
    UNION ALL
    SELECT id, 'SENTINEL-2A', '2026-10-28'::date, 1.8, 0.778, 0.354, 5.6, 'SYNTHETIC_DEMO' FROM inserted_parcel
    UNION ALL
    SELECT id, 'SENTINEL-2B', '2026-11-07'::date, 0.9, 0.755, 0.330, 8.1, 'SYNTHETIC_DEMO' FROM inserted_parcel
    UNION ALL
    SELECT id, 'SENTINEL-2C', '2026-11-12'::date, 0.0, 0.742, 0.318, 10.2, 'SYNTHETIC_DEMO' FROM inserted_parcel
)
INSERT INTO public.scouting_pins (parcel_id, pin_number, pin_type, severity, coordinates, title, notes, estimated_loss_usd)
SELECT
    id, 1, 'DRIP_CHOKE', 'HIGH',
    ST_SetSRID(ST_MakePoint(77.4148, 23.2590), 4326),
    'Illustrative Sub-Surface Drip Line Deficit',
    'Simulated demo anomaly along eastern lateral line (not a real farm observation).',
    -9450.00
FROM inserted_parcel
UNION ALL
SELECT
    id, 2, 'NUTRIENT_LAG', 'MEDIUM',
    ST_SetSRID(ST_MakePoint(77.4105, 23.2615), 4326),
    'Illustrative Nitrogen Depletion Zone',
    'Simulated moderate NDVI thinning for demo display.',
    -2300.00
FROM inserted_parcel;

-- ============================================================================
-- 2. Kothri Kalan Core Cluster (within ~1.4 - 2.4 km of VIT Bhopal: 23.077537 N, 76.849083 E)
--    3 Parcels, 10 Satellite Scans, 5 Scouting Pins
-- ============================================================================
WITH kothri_farm AS (
    INSERT INTO public.farms (name, owner_name, location_region)
    VALUES ('Kothri Kalan Precision Ag Cluster', 'Raghavendra Patel (Demo)', 'Kothri Kalan, Bhopal–Indore Corridor, MP')
    RETURNING id
),
kothri_parcels AS (
    INSERT INTO public.parcels (
        farm_id, field_code, crop_type, planting_date,
        sub_region, soil_type, irrigation_type, boundary, area_hectares
    )
    SELECT
        kf.id,
        v.field_code,
        v.crop_type,
        v.planting_date,
        v.sub_region,
        v.soil_type,
        v.irrigation_type,
        ST_GeomFromText(v.wkt, 4326),
        ROUND((ST_Area(ST_GeomFromText(v.wkt, 4326)::geography) / 10000.0)::numeric, 2)
    FROM kothri_farm kf
    CROSS JOIN (
        VALUES
            (
                'KTH_NORTH_SOY',
                'Soybean (JS-9560)',
                '2026-07-10'::date,
                'Kothri Kalan North Ridge (Ashta Tehsil)',
                'Vertisol (Deep Black Cotton Soil)',
                'Sub-Surface Drip',
                'POLYGON((76.8260 23.0740, 76.8330 23.0740, 76.8330 23.0785, 76.8260 23.0785, 76.8260 23.0740))'
            ),
            (
                'KTH_EAST_WHEAT',
                'Wheat (Lokwan)',
                '2026-11-05'::date,
                'Kothri Kalan East Canal Belt',
                'Alluvial Clay Loam',
                'Sprinkler',
                'POLYGON((76.8340 23.0700, 76.8400 23.0700, 76.8400 23.0745, 76.8340 23.0745, 76.8340 23.0700))'
            ),
            (
                'KTH_SOUTH_GRAM',
                'Chickpea (JG-11)',
                '2026-10-25'::date,
                'Kothri Kalan South Highway Plot',
                'Medium Black Soil',
                'Rainfed / Supplemental Drip',
                'POLYGON((76.8250 23.0665, 76.8315 23.0665, 76.8315 23.0710, 76.8250 23.0710, 76.8250 23.0665))'
            )
    ) AS v(field_code, crop_type, planting_date, sub_region, soil_type, irrigation_type, wkt)
    RETURNING id, field_code
),
kothri_scans AS (
    INSERT INTO public.satellite_scans (parcel_id, satellite_name, sensing_date, cloud_cover_pct, mean_ndvi, mean_ndwi, stress_zone_pct, source)
    SELECT
        kp.id, s.satellite_name, s.sensing_date, s.cloud_cover_pct, s.mean_ndvi, s.mean_ndwi, s.stress_zone_pct, 'SYNTHETIC_DEMO'
    FROM kothri_parcels kp
    JOIN (
        VALUES
            ('KTH_NORTH_SOY', 'SENTINEL-2B', '2026-10-18'::date, 1.5, 0.812, 0.395, 2.4),
            ('KTH_NORTH_SOY', 'SENTINEL-2A', '2026-10-28'::date, 2.0, 0.786, 0.360, 5.1),
            ('KTH_NORTH_SOY', 'SENTINEL-2B', '2026-11-07'::date, 0.8, 0.748, 0.322, 9.4),
            ('KTH_NORTH_SOY', 'SENTINEL-2C', '2026-11-17'::date, 0.0, 0.715, 0.289, 13.8),
            ('KTH_EAST_WHEAT', 'SENTINEL-2B', '2026-11-07'::date, 1.2, 0.310, 0.145, 4.0),
            ('KTH_EAST_WHEAT', 'SENTINEL-2C', '2026-11-17'::date, 0.4, 0.465, 0.230, 3.1),
            ('KTH_EAST_WHEAT', 'SENTINEL-2A', '2026-11-25'::date, 0.0, 0.625, 0.312, 2.2),
            ('KTH_SOUTH_GRAM', 'SENTINEL-2A', '2026-10-28'::date, 1.9, 0.510, 0.240, 6.5),
            ('KTH_SOUTH_GRAM', 'SENTINEL-2B', '2026-11-07'::date, 0.5, 0.575, 0.215, 11.2),
            ('KTH_SOUTH_GRAM', 'SENTINEL-2C', '2026-11-25'::date, 0.2, 0.548, 0.188, 15.6)
    ) AS s(field_code, satellite_name, sensing_date, cloud_cover_pct, mean_ndvi, mean_ndwi, stress_zone_pct)
      ON s.field_code = kp.field_code
)
INSERT INTO public.scouting_pins (parcel_id, pin_number, pin_type, severity, coordinates, title, notes, estimated_loss_usd, is_resolved)
SELECT
    kp.id, p.pin_number, p.pin_type, p.severity,
    ST_SetSRID(ST_MakePoint(p.lng, p.lat), 4326),
    p.title, p.notes, p.estimated_loss_usd, p.is_resolved
FROM kothri_parcels kp
JOIN (
    VALUES
        ('KTH_NORTH_SOY', 1, 'DRIP_CHOKE', 'HIGH', 76.8315, 23.0762,
         'Eastern Drip Lateral Blockage',
         'NDWI dropped below 0.29 along the eastern ridge; inspect sub-main valve #3.',
         -4200.00, false),
        ('KTH_NORTH_SOY', 2, 'NUTRIENT_LAG', 'MEDIUM', 76.8280, 23.0755,
         'Mid-Plot Nitrogen Thinning',
         'Moderate NDVI dip (~0.66 local cluster); schedule foliar urea top-dress.',
         -1150.00, false),
        ('KTH_EAST_WHEAT', 1, 'GERMINATION_GAP', 'LOW', 76.8370, 23.0722,
         'Minor Surface Crusting Patch',
         'Slightly delayed wheat emergence near sprinkler overlap; light irrigation resolved.',
         -320.00, true),
        ('KTH_SOUTH_GRAM', 1, 'WATER_STRESS', 'HIGH', 76.8295, 23.0685,
         'Severe Moisture Deficit Pocket',
         'Low NDWI (0.188) on southern slope; prioritize supplemental irrigation.',
         -3100.00, false),
        ('KTH_SOUTH_GRAM', 2, 'WILT_WATCH', 'MEDIUM', 76.8270, 23.0695,
         'Early Wilt / Root Rot Watch',
         'Localized canopy thinning observed in Nov 25 pass; field scouting recommended.',
         -980.00, false)
) AS p(field_code, pin_number, pin_type, severity, lng, lat, title, notes, estimated_loss_usd, is_resolved)
  ON p.field_code = kp.field_code;

-- ============================================================================
-- 3. VIT Bhopal 10 km Radius Surrounding Villages (4 - 8.2 km around 23.077537 N, 76.849083 E)
--    5 Parcels (Lasudiya Khas, Beda Khedi, Bamuliya Khichi, Jata Kheda, Nipaniya Kalan),
--    15 Satellite Scans, 9 Scouting Pins
-- ============================================================================
WITH vit_belt_farm AS (
    INSERT INTO public.farms (name, owner_name, location_region)
    VALUES ('VIT Bhopal 10km Agri-Corridor Belt', 'Sehore Kisan FPO (Demo)', 'Kothri Kalan – 10km VIT Bhopal Radius, MP')
    RETURNING id
),
vit_belt_parcels AS (
    INSERT INTO public.parcels (
        farm_id, field_code, crop_type, planting_date,
        sub_region, soil_type, irrigation_type, boundary, area_hectares
    )
    SELECT
        vf.id,
        v.field_code,
        v.crop_type,
        v.planting_date,
        v.sub_region,
        v.soil_type,
        v.irrigation_type,
        ST_GeomFromText(v.wkt, 4326),
        ROUND((ST_Area(ST_GeomFromText(v.wkt, 4326)::geography) / 10000.0)::numeric, 2)
    FROM vit_belt_farm vf
    CROSS JOIN (
        VALUES
            (
                'KTH_NE_LASUDIYA',
                'Wheat (HI-1544 Purna)',
                '2026-11-02'::date,
                'Lasudiya Khas (NE ~4.1 km from VIT Bhopal)',
                'Deep Black Cotton Soil (Vertisol)',
                'Canal + Drip Hybrid',
                'POLYGON((76.8790 23.0960, 76.8855 23.0960, 76.8855 23.1005, 76.8790 23.1005, 76.8790 23.0960))'
            ),
            (
                'KTH_SE_BEDAKHEDI',
                'Soybean + Maize Intercrop',
                '2026-07-12'::date,
                'Beda Khedi (SE ~5.3 km from VIT Bhopal)',
                'Medium Clay Loam',
                'Sprinkler',
                'POLYGON((76.8850 23.0440, 76.8915 23.0440, 76.8915 23.0485, 76.8850 23.0485, 76.8850 23.0440))'
            ),
            (
                'KTH_NW_BAMULIYA',
                'Garlic & Onion Horticulture',
                '2026-10-15'::date,
                'Bamuliya Khichi (NW ~6.1 km from VIT Bhopal)',
                'Well-Drained Loam',
                'Precision Micro-Drip',
                'POLYGON((76.8015 23.1115, 76.8085 23.1115, 76.8085 23.1165, 76.8015 23.1165, 76.8015 23.1115))'
            ),
            (
                'KTH_SW_JATAKHEDA',
                'Chickpea (RVG-202)',
                '2026-10-28'::date,
                'Jata Kheda (SW ~7.4 km from VIT Bhopal)',
                'Medium Black Vertisol',
                'Rainfed / Check-Basin',
                'POLYGON((76.7885 23.0335, 76.7955 23.0335, 76.7955 23.0385, 76.7885 23.0385, 76.7885 23.0335))'
            ),
            (
                'KTH_E_NIPANIYA',
                'Soybean (RVS-2001-4)',
                '2026-07-08'::date,
                'Nipaniya Kalan (E ~8.1 km from VIT Bhopal)',
                'Deep Clay Vertisol',
                'Sub-Surface Drip',
                'POLYGON((76.9250 23.0785, 76.9320 23.0785, 76.9320 23.0835, 76.9250 23.0835, 76.9250 23.0785))'
            )
    ) AS v(field_code, crop_type, planting_date, sub_region, soil_type, irrigation_type, wkt)
    RETURNING id, field_code
),
vit_belt_scans AS (
    INSERT INTO public.satellite_scans (parcel_id, satellite_name, sensing_date, cloud_cover_pct, mean_ndvi, mean_ndwi, stress_zone_pct, source)
    SELECT
        vp.id, s.satellite_name, s.sensing_date, s.cloud_cover_pct, s.mean_ndvi, s.mean_ndwi, s.stress_zone_pct, 'SYNTHETIC_DEMO'
    FROM vit_belt_parcels vp
    JOIN (
        VALUES
            -- Lasudiya Khas (NE) - healthy early wheat with slight eastern irrigation lag
            ('KTH_NE_LASUDIYA', 'SENTINEL-2B', '2026-11-07'::date, 1.0, 0.390, 0.210, 3.8),
            ('KTH_NE_LASUDIYA', 'SENTINEL-2C', '2026-11-17'::date, 0.3, 0.560, 0.268, 5.2),
            ('KTH_NE_LASUDIYA', 'SENTINEL-2A', '2026-11-26'::date, 0.0, 0.695, 0.295, 7.9),
            -- Beda Khedi (SE) - strong vigorous intercrop
            ('KTH_SE_BEDAKHEDI', 'SENTINEL-2A', '2026-10-28'::date, 1.4, 0.805, 0.390, 2.0),
            ('KTH_SE_BEDAKHEDI', 'SENTINEL-2B', '2026-11-07'::date, 0.6, 0.790, 0.368, 3.4),
            ('KTH_SE_BEDAKHEDI', 'SENTINEL-2C', '2026-11-25'::date, 0.2, 0.772, 0.345, 4.8),
            -- Bamuliya Khichi (NW) - high-value horticulture showing micro-drip pressure drop
            ('KTH_NW_BAMULIYA', 'SENTINEL-2A', '2026-10-28'::date, 2.3, 0.520, 0.275, 4.5),
            ('KTH_NW_BAMULIYA', 'SENTINEL-2B', '2026-11-07'::date, 0.9, 0.610, 0.245, 9.8),
            ('KTH_NW_BAMULIYA', 'SENTINEL-2C', '2026-11-26'::date, 0.0, 0.582, 0.195, 16.4),
            -- Jata Kheda (SW) - rainfed chickpea in moderate condition
            ('KTH_SW_JATAKHEDA', 'SENTINEL-2A', '2026-10-28'::date, 1.7, 0.440, 0.198, 7.2),
            ('KTH_SW_JATAKHEDA', 'SENTINEL-2B', '2026-11-07'::date, 0.4, 0.505, 0.220, 6.1),
            ('KTH_SW_JATAKHEDA', 'SENTINEL-2C', '2026-11-25'::date, 0.1, 0.562, 0.238, 5.5),
            -- Nipaniya Kalan (E) - severe late-season stress zone
            ('KTH_E_NIPANIYA', 'SENTINEL-2B', '2026-10-18'::date, 1.1, 0.720, 0.310, 8.9),
            ('KTH_E_NIPANIYA', 'SENTINEL-2B', '2026-11-07'::date, 0.5, 0.530, 0.212, 21.4),
            ('KTH_E_NIPANIYA', 'SENTINEL-2C', '2026-11-25'::date, 0.0, 0.418, 0.162, 31.5)
    ) AS s(field_code, satellite_name, sensing_date, cloud_cover_pct, mean_ndvi, mean_ndwi, stress_zone_pct)
      ON s.field_code = vp.field_code
)
INSERT INTO public.scouting_pins (parcel_id, pin_number, pin_type, severity, coordinates, title, notes, estimated_loss_usd, is_resolved)
SELECT
    vp.id, p.pin_number, p.pin_type, p.severity,
    ST_SetSRID(ST_MakePoint(p.lng, p.lat), 4326),
    p.title, p.notes, p.estimated_loss_usd, p.is_resolved
FROM vit_belt_parcels vp
JOIN (
    VALUES
        ('KTH_NE_LASUDIYA', 1, 'CANAL_TAIL_END_LAG', 'HIGH', 76.8835, 23.0988,
         'Tail-End Canal Moisture Lag',
         'Eastern wheat strip receiving delayed canal turn; switch to drip backup.',
         -1850.00, false),
        ('KTH_NE_LASUDIYA', 2, 'NUTRIENT_LAG', 'MEDIUM', 76.8805, 23.0972,
         'Zinc & Urea Deficiency Pocket',
         'Spot chlorophyll dip detected in Nov 26 Sentinel-2A pass.',
         -640.00, false),
        ('KTH_SE_BEDAKHEDI', 1, 'WATERLOGGING_WATCH', 'HIGH', 76.8895, 23.0468,
         'Low-Lying Runoff Accumulation',
         'Minor ponding near southeastern bund; clear drainage outlet.',
         -920.00, false),
        ('KTH_SE_BEDAKHEDI', 2, 'SPRINKLER_NOZZLE_FIX', 'LOW', 76.8865, 23.0452,
         'Clogged Sprinkler Riser #4',
         'Nozzle flushed and pressure restored on Nov 18.',
         -180.00, true),
        ('KTH_NW_BAMULIYA', 1, 'DRIP_PRESSURE_DROP', 'HIGH', 76.8065, 23.1148,
         'Micro-Drip Header Pressure Drop',
         'NDWI fell to 0.195 across garlic beds; check sand filter backwash.',
         -5400.00, false),
        ('KTH_NW_BAMULIYA', 2, 'THRIPS_STRESS_WATCH', 'MEDIUM', 76.8035, 23.1130,
         'Canopy Leaf Curl Watch',
         'Early stress halo on western onion rows; scout for thrips.',
         -1450.00, false),
        ('KTH_SW_JATAKHEDA', 1, 'SOIL_MOISTURE_WATCH', 'MEDIUM', 76.7932, 23.0365,
         'Rainfed Ridge Dryness',
         'Upper slope retaining slightly less moisture than basin floor.',
         -780.00, false),
        ('KTH_E_NIPANIYA', 1, 'SEVERE_DRIP_FAILURE', 'HIGH', 76.9295, 23.0818,
         'Main Sub-Surface Line Rupture',
         'NDVI dropped to 0.418 with 31.5% stress area; urgent pump & valve check.',
         -6800.00, false),
        ('KTH_E_NIPANIYA', 2, 'NUTRIENT_LAG', 'MEDIUM', 76.9270, 23.0798,
         'Potash Depletion Zone',
         'Secondary canopy thinning along southern boundary.',
         -1600.00, false)
) AS p(field_code, pin_number, pin_type, severity, lng, lat, title, notes, estimated_loss_usd, is_resolved)
  ON p.field_code = vp.field_code;

-- ============================================================================
-- 4. Verification Queries
-- ============================================================================
SELECT
    p.field_code,
    p.sub_region,
    p.crop_type,
    p.area_hectares,
    (SELECT COUNT(*) FROM public.satellite_scans s WHERE s.parcel_id = p.id) AS scan_count,
    (SELECT COUNT(*) FROM public.scouting_pins sp WHERE sp.parcel_id = p.id AND ST_Contains(p.boundary, sp.coordinates)) AS contained_pins_count
FROM public.parcels p
ORDER BY p.field_code;

SELECT
    field_code,
    sub_region,
    crop_type,
    area_hectares,
    perimeter_meters,
    distance_from_vit_bhopal_km,
    latest_mean_ndvi,
    ndvi_health_zone,
    total_scans,
    unresolved_pins,
    total_estimated_loss_usd
FROM public.vit_bhopal_10km_view;

SELECT
    field_code,
    pin_number,
    pin_type,
    severity,
    distance_from_vit_bhopal_km,
    title,
    is_resolved
FROM public.vit_bhopal_10km_pins_view;
