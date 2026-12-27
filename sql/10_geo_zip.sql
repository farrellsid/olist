-- D2 (reference/contract.md). geo_zip: one centroid per zip prefix, median lat/lng over
-- raw_geolocation points that fall inside Brazil's bounding box (bad geocodes exist outside it).
CREATE OR REPLACE VIEW geo_zip AS
SELECT
    geolocation_zip_code_prefix AS zip_prefix,
    median(geolocation_lat) AS lat,
    median(geolocation_lng) AS lng
FROM raw_geolocation
WHERE geolocation_lat BETWEEN -34 AND 6
  AND geolocation_lng BETWEEN -74 AND -34
GROUP BY 1;
