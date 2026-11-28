# Algiers Healthcare Spatial Data & PostGIS Pipeline

An end-to-end spatial data engineering and clustering pipeline for healthcare facilities in **Algiers, Algeria**, built with **PostgreSQL/PostGIS**, **Docker**, **Python (`osmnx`, `geopandas`, `scikit-learn`, `folium`)**, and **SQL**.

## Architecture & Spatial Design

1. **Ingestion (`src/ingest_osm.py`)**
   - Fetches Algiers' administrative boundary and healthcare OSM features (`hospital`, `clinic`, `doctors`, `pharmacy`, `centre`) via `osmnx` in `EPSG:4326`.
   - Converts polygon/building footprints to guaranteed interior points with `.representative_point()` and loads `raw_boundary` and `raw_healthcare` into PostGIS.

2. **Metric Transformation & Spatial SQL (`sql/01_transform_and_analyze.sql`)**
   - Clips healthcare points to Algiers' administrative boundary and reprojects from `EPSG:4326` (degrees) to **UTM Zone 31N (`EPSG:32631`)** (meters) into `algiers_healthcare_32631`.
   - Builds a `GIST` spatial index on `geom`, computes nearest-hospital distances (`CROSS JOIN LATERAL` with `<->`), and measures 1 km local neighbor counts (`ST_DWithin`).

3. **DBSCAN Spatial Clustering (`src/analyze_clusters.py`)**
   - Runs `DBSCAN(eps=1000.0, min_samples=8)` on `EPSG:32631` coordinates (meters) across **1,741** facilities, identifying **17 clusters** and **157 isolated/noise points (`-1`)**.
   - Persists results to `algiers_healthcare_clusters` (with a `GIST` index) and exports `outputs/algiers_healthcare_clusters.csv`.

4. **Interactive Map Visualization (`src/visualize_map.py`)**
   - Reprojects clustered facilities and boundary from `EPSG:32631` back to `EPSG:4326` strictly for web mapping and generates `outputs/algiers_healthcare_map.html`.

## Setup & Usage

1. Configure database credentials in `.env` (see `.env.example`).
2. Start PostGIS:
   ```bash
   docker compose up -d