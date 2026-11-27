import numpy as np

from app.services.gis_service import classify_ndvi_array

# Sample NDVI values
ndvi = np.array([
    [0.85, 0.80, 0.70],
    [0.65, 0.55, 0.50],
    [0.40, 0.30, 0.20]
])

# All pixels are valid for this test
valid_mask = np.ones(ndvi.shape, dtype=bool)

# Classify NDVI values
zone_array = classify_ndvi_array(ndvi, valid_mask)

print("NDVI values:")
print(ndvi)

print("\nClassified zone IDs:")
print(zone_array)