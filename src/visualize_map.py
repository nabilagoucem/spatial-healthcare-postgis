import os
import folium
import geopandas as gpd
from sqlalchemy import create_engine
from dotenv import load_dotenv

load_dotenv()
DB_USER = os.getenv("POSTGRES_USER")
DB_PASS = os.getenv("POSTGRES_PASSWORD")
DB_NAME = os.getenv("POSTGRES_DB")
DB_PORT = os.getenv("POSTGRES_PORT", "5432")

engine = create_engine(
    f"postgresql+psycopg2://{DB_USER}:{DB_PASS}@localhost:{DB_PORT}/{DB_NAME}"
)


def build_map():
    print("1. Loading clustered healthcare facilities and boundary...")
    gdf = gpd.read_postgis(
        "SELECT name, facility_type, cluster_id, geom FROM algiers_healthcare_clusters",
        engine,
        geom_col="geom",
    )
    boundary = gpd.read_postgis(
        "SELECT name, geometry FROM raw_boundary",
        engine,
        geom_col="geometry",
    )

    # Reproject to WGS84 (EPSG:4326) strictly for Folium/Leaflet web mapping
    gdf_4326 = gdf.to_crs("EPSG:4326")
    boundary_4326 = boundary.to_crs("EPSG:4326")

    center_lat = float(gdf_4326.geometry.y.mean())
    center_lon = float(gdf_4326.geometry.x.mean())
    fmap = folium.Map(location=[center_lat, center_lon], zoom_start=11, tiles="OpenStreetMap")

    folium.GeoJson(
        boundary_4326.__geo_interface__,
        name="Algiers Boundary",
        style_function=lambda _: {
            "color": "#2b5c8f",
            "weight": 2,
            "fillOpacity": 0.04,
        },
    ).add_to(fmap)

    palette = [
        "#e63946", "#2a9d8f", "#e9c46a", "#457b9d", "#8338ec",
        "#fb5607", "#3a86ff", "#06d6a0", "#ff006e", "#118ab2",
    ]

    points = zip(
        gdf_4326.geometry.y,
        gdf_4326.geometry.x,
        gdf_4326["name"],
        gdf_4326["facility_type"],
        gdf_4326["cluster_id"],
    )

    for lat, lon, name, ftype, cid in points:
        cid_int = int(cid)
        is_noise = cid_int == -1
        color = "#555555" if is_noise else palette[cid_int % len(palette)]
        radius = 5.5 if is_noise else 4.0
        fill_opacity = 0.9 if is_noise else 0.72

        popup_html = (
            f"<b>{name}</b><br>"
            f"Type: {ftype}<br>"
            f"DBSCAN Cluster: {'Isolated (-1)' if is_noise else cid_int}"
        )
        folium.CircleMarker(
            location=[float(lat), float(lon)],
            radius=radius,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=fill_opacity,
            weight=1,
            popup=folium.Popup(popup_html, max_width=250),
        ).add_to(fmap)

    folium.LayerControl().add_to(fmap)
    os.makedirs("outputs", exist_ok=True)
    out_file = os.path.join("outputs", "algiers_healthcare_map.html")
    fmap.save(out_file)
    print(f"2. Saved interactive map to {out_file}")


if __name__ == "__main__":
    build_map()