-- 1. Build clean metric-projected healthcare table clipped to Algiers boundary
DROP TABLE IF EXISTS algiers_healthcare_32631;

CREATE TABLE algiers_healthcare_32631 AS
SELECT
    h.osm_id,
    h.element_type,
    h.name,
    h.facility_type,
    ST_Transform(h.geometry, 32631)::geometry(Point, 32631) AS geom
FROM raw_healthcare h
JOIN raw_boundary b
    ON ST_Intersects(
        ST_Transform(h.geometry, 32631),
        ST_Transform(b.geometry, 32631)
    )
WHERE h.geometry IS NOT NULL;

-- 2. Add primary key and GIST spatial index for fast metric spatial queries
ALTER TABLE algiers_healthcare_32631
    ADD COLUMN id SERIAL PRIMARY KEY;

CREATE INDEX idx_algiers_healthcare_32631_geom
    ON algiers_healthcare_32631
    USING GIST (geom);

-- 3. Summary A: Facility counts by type inside Algiers
SELECT
    facility_type,
    COUNT(*) AS facility_count
FROM algiers_healthcare_32631
GROUP BY facility_type
ORDER BY facility_count DESC;

-- 4. Summary B: Average & max distance (meters) from non-hospital facilities to nearest hospital
WITH hospitals AS (
    SELECT id, name, geom
    FROM algiers_healthcare_32631
    WHERE facility_type = 'hospital'
),
nearest_hospitals AS (
    SELECT
        f.id,
        f.name,
        f.facility_type,
        h.name AS nearest_hospital,
        ROUND(ST_Distance(f.geom, h.geom)::numeric, 1) AS dist_meters
    FROM algiers_healthcare_32631 f
    CROSS JOIN LATERAL (
        SELECT name, geom
        FROM hospitals
        ORDER BY f.geom <-> hospitals.geom
        LIMIT 1
    ) h
    WHERE f.facility_type <> 'hospital'
)
SELECT
    facility_type,
    COUNT(*) AS facilities_evaluated,
    ROUND(AVG(dist_meters)::numeric, 1) AS avg_dist_to_hospital_m,
    ROUND(MAX(dist_meters)::numeric, 1) AS max_dist_to_hospital_m
FROM nearest_hospitals
GROUP BY facility_type
ORDER BY avg_dist_to_hospital_m DESC;
-- 5. Summary C: Top 5 most densely surrounded facilities within a 1 km radius
SELECT
    a.name,
    a.facility_type,
    COUNT(b.id) - 1 AS neighbors_within_1km
FROM algiers_healthcare_32631 a
JOIN algiers_healthcare_32631 b
    ON ST_DWithin(a.geom, b.geom, 1000)
GROUP BY a.id, a.name, a.facility_type
ORDER BY neighbors_within_1km DESC, a.name ASC
LIMIT 5;