import os
import osmnx as ox
import geopandas as gpd
from sqlalchemy import create_engine
from dotenv import load_dotenv

# 1. Load database credentials from .env
load_dotenv()
DB_USER = os.getenv("POSTGRES_USER")
DB_PASS = os.getenv("POSTGRES_PASSWORD")
DB_NAME = os.getenv("POSTGRES_DB")
DB_PORT = os.getenv("POSTGRES_PORT", "5432")

engine = create_engine(
    f"postgresql+psycopg2://{DB_USER}:{DB_PASS}@localhost:{DB_PORT}/{DB_NAME}"
)

PLACE_NAME = "Algiers, Algeria"


def fetch_and_load():
    print(f"1. Fetching administrative boundary for {PLACE_NAME}...")
    boundary_gdf = ox.geocode_to_gdf(PLACE_NAME)
    boundary_gdf = boundary_gdf[["display_name", "geometry"]].rename(
        columns={"display_name": "name"}
    )
    print(f"   Boundary CRS: {boundary_gdf.crs} | Rows: {len(boundary_gdf)}")

    print(f"2. Fetching healthcare facilities in {PLACE_NAME} from OSM...")
    tags = {
        "amenity": ["hospital", "clinic", "doctors", "pharmacy"],
        "healthcare": ["hospital", "clinic", "centre", "doctor", "pharmacy"],
    }
    raw_gdf = ox.features_from_place(PLACE_NAME, tags=tags)

    # Reset MultiIndex (element, id) into normal columns
    raw_gdf = raw_gdf.reset_index()

    # Combine amenity and healthcare tags into one clean 'facility_type' column
    amenity_col = raw_gdf["amenity"] if "amenity" in raw_gdf.columns else None
    health_col = raw_gdf["healthcare"] if "healthcare" in raw_gdf.columns else None
    raw_gdf["facility_type"] = (
        amenity_col.combine_first(health_col) if amenity_col is not None else health_col
    )

    # Keep only clean columns and drop rows without geometry
    name_series = raw_gdf["name"] if "name" in raw_gdf.columns else "Unnamed"
    clean_gdf = gpd.GeoDataFrame(
        {
            "osm_id": raw_gdf["id"].astype(str),
            "element_type": raw_gdf["element"],
            "name": name_series.fillna("Unnamed"),
            "facility_type": raw_gdf["facility_type"].fillna("unknown"),
            # Convert polygons/buildings to a guaranteed interior point
            "geometry": raw_gdf.geometry.representative_point(),
        },
        crs="EPSG:4326",
    )

    # Remove duplicate OSM entries if any exist
    clean_gdf = clean_gdf.drop_duplicates(subset=["osm_id", "element_type"])
    print(f"   Cleaned healthcare facilities: {len(clean_gdf)}")
    print(clean_gdf["facility_type"].value_counts())

    print("3. Writing tables to PostGIS (EPSG:4326)...")
    boundary_gdf.to_postgis("raw_boundary", engine, if_exists="replace", index=False)
    clean_gdf.to_postgis("raw_healthcare", engine, if_exists="replace", index=False)
    print("Done! Tables 'raw_boundary' and 'raw_healthcare' created in PostGIS.")


if __name__ == "__main__":
    fetch_and_load()