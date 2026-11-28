import os
import numpy as np
import geopandas as gpd
from sqlalchemy import create_engine, text
from sklearn.cluster import DBSCAN
from dotenv import load_dotenv

load_dotenv()
DB_USER = os.getenv("POSTGRES_USER")
DB_PASS = os.getenv("POSTGRES_PASSWORD")
DB_NAME = os.getenv("POSTGRES_DB")
DB_PORT = os.getenv("POSTGRES_PORT", "5432")

engine = create_engine(
    f"postgresql+psycopg2://{DB_USER}:{DB_PASS}@localhost:{DB_PORT}/{DB_NAME}"
)

EPS_METERS = 1000.0
MIN_SAMPLES = 8


def run_clustering():
    print("1. Loading EPSG:32631 healthcare points from PostGIS...")
    gdf = gpd.read_postgis(
        "SELECT id, osm_id, name, facility_type, geom FROM algiers_healthcare_32631",
        engine,
        geom_col="geom",
    )
    print(f"   Loaded {len(gdf)} facilities in CRS: {gdf.crs}")

    print(f"2. Running DBSCAN (eps={EPS_METERS}m, min_samples={MIN_SAMPLES})...")
    coords = np.column_stack([gdf.geometry.x.to_numpy(), gdf.geometry.y.to_numpy()])
    model = DBSCAN(eps=EPS_METERS, min_samples=MIN_SAMPLES)
    gdf["cluster_id"] = model.fit_predict(coords)

    n_clusters = len(set(gdf["cluster_id"])) - (1 if -1 in gdf["cluster_id"].values else 0)
    n_noise = int((gdf["cluster_id"] == -1).sum())
    print(f"   Clusters found: {n_clusters} | Isolated/noise facilities (-1): {n_noise}")

    print("\n3. Cluster size breakdown (top 10 by size):")
    summary = (
        gdf.groupby("cluster_id")
        .agg(
            facilities=("id", "count"),
            top_type=("facility_type", lambda s: s.mode().iloc[0] if len(s) > 0 else "unknown"),
        )
        .sort_values("facilities", ascending=False)
    )
    print(summary.head(10).to_string())

    print("\n4. Saving clustered table back to PostGIS ('algiers_healthcare_clusters')...")
    gdf.to_postgis(
        "algiers_healthcare_clusters",
        engine,
        if_exists="replace",
        index=False,
    )
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_algiers_hc_clusters_geom "
                "ON algiers_healthcare_clusters USING GIST (geom);"
            )
        )

    os.makedirs("outputs", exist_ok=True)
    csv_path = os.path.join("outputs", "algiers_healthcare_clusters.csv")
    gdf.drop(columns=["geom"]).to_csv(csv_path, index=False)
    print(f"   Saved CSV summary to {csv_path}")


if __name__ == "__main__":
    run_clustering()