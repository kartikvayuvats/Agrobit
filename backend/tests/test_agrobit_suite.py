import csv
import io
import json
import math
import unittest
import zipfile

import numpy as np
import shapefile
from fastapi.testclient import TestClient
from pyproj import Transformer
from rasterio.transform import from_origin
from shapely.geometry import shape
from shapely.ops import transform

from app.config import settings
from app.services.export_service import (
    export_management_zones_geojson_bytes,
    export_prescription_csv_bytes,
    export_shapefile_zip_bytes,
)
from app.services.gis_service import (
    classify_ndvi_array,
    generate_ab_tramlines,
    generate_zone_geojson,
)
from app.services.spectral_math import (
    calculate_ndvi,
    calculate_ndwi,
    compute_management_zones,
    compute_spectral_stats,
)
from main import app


class AgrobitBackendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.bhopal_polygon = {
            "type": "Polygon",
            "coordinates": [settings.MP_DEMO_BHOPAL_COORDINATES],
        }
        cls.l_shaped_polygon = {
            "type": "Polygon",
            "coordinates": [[
                [77.4080, 23.2600],
                [77.4120, 23.2600],
                [77.4120, 23.2580],
                [77.4100, 23.2580],
                [77.4100, 23.2560],
                [77.4080, 23.2560],
                [77.4080, 23.2600],
            ]],
        }

    def test_health_endpoint(self):
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "online")

    def test_ndvi_and_ndwi_math_and_empty_mask(self):
        nir = np.array([[0.50, 0.40], [0.00, 0.30]], dtype=np.float32)
        red = np.array([[0.10, 0.10], [0.00, 0.10]], dtype=np.float32)
        swir = np.array([[0.20, 0.20], [0.00, 0.30]], dtype=np.float32)

        ndvi = calculate_ndvi(nir, red)
        ndwi = calculate_ndwi(nir, swir)

        self.assertAlmostEqual(float(ndvi[0, 0]), (0.50 - 0.10) / (0.50 + 0.10), places=5)
        self.assertTrue(np.isnan(ndvi[1, 0]))
        self.assertAlmostEqual(float(ndwi[1, 1]), 0.0, places=5)

        empty_mask = np.zeros(ndvi.shape, dtype=bool)
        stats = compute_spectral_stats(ndvi, ndwi, 10.0, 400.0, valid_mask=empty_mask)
        self.assertEqual(stats["total_valid_pixels"], 0)
        self.assertEqual(stats["mean_ndvi"], 0.0)

        zones = compute_management_zones(ndvi, 10.0, valid_mask=empty_mask)
        self.assertEqual(len(zones), 4)
        self.assertTrue(all(z["hectares"] == 0.0 for z in zones))

    def test_management_zone_classification_thresholds(self):
        ndvi = np.array([
            [0.80, 0.75],
            [0.60, 0.59],
            [0.45, 0.44],
        ], dtype=np.float32)
        mask = np.ones(ndvi.shape, dtype=bool)
        classified = classify_ndvi_array(ndvi, mask)
        expected = np.array([
            [1, 2],
            [2, 3],
            [3, 4],
        ], dtype=np.uint8)
        np.testing.assert_array_equal(classified, expected)

    def test_invalid_polygons_rejected_with_400(self):
        # Unclosed ring
        unclosed = {
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[77.40, 23.26], [77.41, 23.26], [77.41, 23.25], [77.40, 23.25]]],
            }
        }
        res_unclosed = self.client.post("/api/tramlines", json=unclosed)
        self.assertEqual(res_unclosed.status_code, 400)

        # Self-intersecting bowtie polygon
        bowtie = {
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[77.40, 23.26], [77.41, 23.25], [77.41, 23.26], [77.40, 23.25], [77.40, 23.26]]],
            }
        }
        res_bowtie = self.client.post("/api/tramlines", json=bowtie)
        self.assertEqual(res_bowtie.status_code, 400)

    def test_ab_tramlines_12m_spacing_and_irregular_containment(self):
        res = self.client.post(
            "/api/tramlines",
            json={
                "geometry": self.l_shaped_polygon,
                "spacing_meters": 12.0,
                "heading_deg": 35.0,
            },
        )
        self.assertEqual(res.status_code, 200)
        fc = res.json()
        self.assertEqual(fc["type"], "FeatureCollection")
        self.assertEqual(fc["metadata"]["spacing_meters"], 12.0)
        self.assertEqual(fc["metadata"]["metric_crs"], "EPSG:32643")
        self.assertGreater(len(fc["features"]), 0)

        to_metric = Transformer.from_crs("EPSG:4326", fc["metadata"]["metric_crs"], always_xy=True)
        poly_m = transform(to_metric.transform, shape(self.l_shaped_polygon))
        theta = math.radians(fc["metadata"]["heading_deg"])
        perp_n = (math.cos(theta), -math.sin(theta))

        pass_offsets = {}
        for feat in fc["features"]:
            self.assertEqual(feat["geometry"]["type"], "LineString")
            self.assertIn("line_id", feat["properties"])
            self.assertEqual(feat["properties"]["spacing_meters"], 12.0)

            line_m = transform(to_metric.transform, shape(feat["geometry"]))
            self.assertTrue(poly_m.buffer(0.05).contains(line_m))
            x0, y0 = line_m.coords[0]
            pass_offsets[feat["properties"]["pass_number"]] = x0 * perp_n[0] + y0 * perp_n[1]

        ordered_passes = sorted(pass_offsets.keys())
        for i in range(len(ordered_passes) - 1):
            spacing = pass_offsets[ordered_passes[i + 1]] - pass_offsets[ordered_passes[i]]
            self.assertAlmostEqual(spacing, 12.0, delta=0.05)

    def test_prescription_exports_geojson_csv_shapefile(self):
        ndvi = np.array([
            [0.82, 0.70, 0.52, 0.30],
            [0.78, 0.65, 0.48, 0.25],
        ], dtype=np.float32)
        ndwi = np.array([
            [0.35, 0.20, 0.05, -0.10],
            [0.30, 0.18, 0.02, -0.12],
        ], dtype=np.float32)
        mask = np.ones(ndvi.shape, dtype=bool)
        zone_arr = classify_ndvi_array(ndvi, mask)
        affine = from_origin(735000.0, 2574000.0, 10.0, 10.0)
        zones_summary = compute_management_zones(ndvi, 4.0, mask)
        zones_meta = {z["zone_id"]: z for z in zones_summary}
        zones_gj = generate_zone_geojson(zone_arr, affine, "EPSG:32643", mask, zone_metadata=zones_meta)
        stats = compute_spectral_stats(ndvi, ndwi, 4.0, 800.0, mask)
        tramlines_gj = generate_ab_tramlines(self.bhopal_polygon, spacing_meters=12.0)

        gj_bytes = export_management_zones_geojson_bytes(
            "TEST_01", "Test Field", "Soybean", "2026-11-26", "Sentinel-2C", "STAC_LIVE",
            stats, zones_summary, zones_gj
        )
        parsed_gj = json.loads(gj_bytes.decode("utf-8"))
        self.assertEqual(parsed_gj["type"], "FeatureCollection")
        self.assertEqual(len(parsed_gj["features"]), 4)

        csv_bytes = export_prescription_csv_bytes(
            "TEST_01", "Test Field", "Soybean", "2026-11-26", "Sentinel-2C", "STAC_LIVE",
            stats, zones_summary
        )
        rows = list(csv.reader(io.StringIO(csv_bytes.decode("utf-8"))))
        self.assertEqual(len(rows), 5)

        zip_bytes = export_shapefile_zip_bytes(
            "TEST_01", "Test Field", "Soybean", "2026-11-26", "Sentinel-2C", "STAC_LIVE",
            stats, zones_summary, zones_gj, tramlines_gj
        )
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
            names = zf.namelist()
            for expected in [
                "management_zones.shp",
                "management_zones.shx",
                "management_zones.dbf",
                "management_zones.prj",
                "ab_tramlines.shp",
                "ab_tramlines.shx",
                "ab_tramlines.dbf",
                "ab_tramlines.prj",
                "prescription_summary.csv",
            ]:
                self.assertIn(expected, names)

            reader = shapefile.Reader(
                shp=io.BytesIO(zf.read("management_zones.shp")),
                shx=io.BytesIO(zf.read("management_zones.shx")),
                dbf=io.BytesIO(zf.read("management_zones.dbf")),
            )
            self.assertEqual(len(reader.records()), 4)


if __name__ == "__main__":
    unittest.main()

