"""Interactive analysis of Moscow leisure facilities."""

from __future__ import annotations

from pathlib import Path

import folium
import geopandas as gpd
import networkx as nx
import pandas as pd
import plotly.express as px
import requests
import streamlit as st
from streamlit_folium import st_folium

import shortest_path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"

LEISURE_TYPES = {
    "autodrome_close": "Закрытый автодром",
    "autodrome_open": "Открытый автодром",
    "pool_close": "Закрытый бассейн",
    "pool_open": "Открытый бассейн",
    "tennis": "Теннис",
    "train_gym": "Тренировочный зал",
    "sport_gym": "Спортивный зал",
    "aquapark": "Аквапарк",
}


@st.cache_data
def load_places() -> pd.DataFrame:
    """Load and normalise the prepared leisure-facility dataset."""
    places = pd.read_csv(DATA_DIR / "combined_rating_counts.csv")
    places = places.loc[:, ~places.columns.str.startswith("Unnamed")].copy()
    places["Type"] = places["Type"].map(LEISURE_TYPES).fillna(places["Type"])
    places["Rating"] = pd.to_numeric(places["Rating"], errors="coerce").replace(-1, pd.NA)
    places["NumReviews"] = pd.to_numeric(places["NumReviews"], errors="coerce").fillna(0)
    return places


@st.cache_data
def load_district_areas() -> pd.DataFrame:
    """Load Moscow administrative-area sizes."""
    areas = pd.read_csv(DATA_DIR / "moscow_areas.csv")
    areas = areas.loc[:, ~areas.columns.str.startswith("Unnamed")].copy()
    area_column = "Площадь км²1.07.2012"
    areas[area_column] = pd.to_numeric(
        areas[area_column].astype(str).str.replace(",", ".", regex=False),
        errors="coerce",
    )
    return areas


@st.cache_data
def load_boundaries() -> gpd.GeoDataFrame:
    """Load Moscow administrative boundaries."""
    return gpd.read_file(DATA_DIR / "ao.geojson")


def district_density(places: pd.DataFrame, areas: pd.DataFrame) -> pd.DataFrame:
    """Calculate the number of facilities per square kilometre by district."""
    counts = places.groupby("AdmArea", as_index=False).size().rename(
        columns={"AdmArea": "Округ", "size": "Количество объектов"}
    )
    counts["Округ"] = counts["Округ"].str.replace(
        " административный округ", "", regex=False
    )
    result = counts.merge(areas[["Округ", "Площадь км²1.07.2012"]], on="Округ", how="left")
    result["Объектов на км²"] = (
        result["Количество объектов"] / result["Площадь км²1.07.2012"]
    )
    return result.sort_values("Объектов на км²", ascending=False)


def boundaries_map(boundaries: gpd.GeoDataFrame) -> folium.Map:
    """Create a map of Moscow administrative districts."""
    area_map = folium.Map(location=[55.751999, 37.617734], zoom_start=9)
    folium.GeoJson(
        boundaries,
        name="Округа Москвы",
        tooltip=folium.GeoJsonTooltip(fields=["NAME"], aliases=["Округ"]),
        style_function=lambda _: {
            "fillColor": "#60a5fa",
            "color": "#1d4ed8",
            "weight": 1,
            "fillOpacity": 0.25,
        },
    ).add_to(area_map)
    return area_map


def places_map(places: pd.DataFrame, limit: int) -> folium.Map:
    """Create a map for a sample of leisure facilities."""
    sample = places.dropna(subset=["Latitude", "Longitude"]).head(limit)
    result = folium.Map(location=[55.751244, 37.618423], zoom_start=10)
    for row in sample.itertuples():
        folium.CircleMarker(
            location=[float(row.Latitude), float(row.Longitude)],
            radius=4,
            tooltip=row.Name,
            popup=f"<b>{row.Name}</b><br>{row.Address}<br>{row.Type}",
            color="#2563eb",
            fill=True,
            fill_opacity=0.75,
        ).add_to(result)
    return result


def render_overview(places: pd.DataFrame, areas: pd.DataFrame) -> None:
    """Render headline metrics and exploratory charts."""
    rated = places.dropna(subset=["Rating"])
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Объектов", f"{len(places):,}".replace(",", " "))
    col2.metric("Категорий", places["Type"].nunique())
    col3.metric("Округов", places["AdmArea"].nunique())
    col4.metric("Средний рейтинг", f"{rated['Rating'].mean():.2f}")

    type_counts = places["Type"].value_counts().rename_axis("Тип").reset_index(name="Количество")
    type_chart = px.bar(
        type_counts,
        x="Количество",
        y="Тип",
        orientation="h",
        title="Количество объектов по категориям",
    )
    type_chart.update_layout(yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(type_chart, width="stretch")

    col1, col2 = st.columns(2)
    with col1:
        rating_chart = px.box(
            rated,
            x="Type",
            y="Rating",
            labels={"Type": "Тип", "Rating": "Рейтинг"},
            title="Распределение рейтингов",
        )
        st.plotly_chart(rating_chart, width="stretch")
    with col2:
        reviews_chart = px.scatter(
            rated,
            x="Rating",
            y="NumReviews",
            color="Type",
            hover_data=["Name", "Address"],
            labels={"Rating": "Рейтинг", "NumReviews": "Количество отзывов", "Type": "Тип"},
            title="Рейтинг и количество отзывов",
        )
        st.plotly_chart(reviews_chart, width="stretch")

    density = district_density(places, areas)
    density_chart = px.bar(
        density,
        x="Объектов на км²",
        y="Округ",
        orientation="h",
        hover_data=["Количество объектов", "Площадь км²1.07.2012"],
        title="Плотность объектов досуга по округам",
    )
    density_chart.update_layout(yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(density_chart, width="stretch")
    st.caption(
        "Плотность рассчитана как число объектов в датасете, делённое на площадь округа. "
        "Показатель отражает покрытие исходных данных и не является оценкой качества инфраструктуры."
    )


def render_maps(places: pd.DataFrame) -> None:
    """Render district boundaries and leisure facilities."""
    st.subheader("Административные округа")
    st_folium(boundaries_map(load_boundaries()), width="stretch", height=520)

    st.subheader("Объекты досуга")
    limit = st.slider("Количество объектов на карте", 50, min(1000, len(places)), 250, step=50)
    st_folium(places_map(places, limit), width="stretch", height=600)


def render_route_search(places: pd.DataFrame) -> None:
    """Render address search, nearest places and walking route."""
    st.write(
        "Введите московский адрес и выберите категорию. Приложение найдёт три ближайших "
        "объекта по прямой и при необходимости построит пеший маршрут."
    )
    category = st.selectbox("Категория", sorted(places["Type"].dropna().unique()))
    col1, col2 = st.columns([3, 1])
    street = col1.text_input("Улица", placeholder="Малая Молчановка")
    house_number = col2.text_input("Дом", placeholder="4")

    if st.button("Найти ближайшие", type="primary"):
        candidates = places.loc[
            places["Type"].eq(category), ["Name", "Address", "Latitude", "Longitude"]
        ].dropna()
        try:
            start = shortest_path.get_long_lat_by_text(street, house_number)
            nearest = shortest_path.get_nearest(start, candidates.itertuples(index=False, name=None))
        except shortest_path.GeocodingError as exc:
            st.error(str(exc))
        else:
            st.session_state["route_start"] = start
            st.session_state["nearest_places"] = nearest

    nearest = st.session_state.get("nearest_places", [])
    if not nearest:
        st.info("Результаты появятся здесь после поиска.")
        return

    labels = {
        f"{name} — {address} ({distance:.2f} км)": (lat, lon)
        for name, address, lat, lon, distance in nearest
    }
    selected = st.selectbox("Ближайшие места", labels)

    if st.button("Построить пеший маршрут"):
        with st.spinner("Загружаем пешеходный граф OpenStreetMap…"):
            try:
                route_map = shortest_path.plot_path(
                    st.session_state["route_start"], labels[selected]
                )
            except (ValueError, nx.NetworkXException, requests.RequestException) as exc:
                st.error(f"Не удалось построить маршрут: {exc}")
            else:
                st_folium(route_map, width="stretch", height=600)


def main() -> None:
    """Configure and render the application."""
    st.set_page_config(page_title="Досуг в Москве", page_icon="🗺️", layout="wide")
    st.title("Досуг в Москве")
    st.write(
        "Учебный проект по анализу открытых данных: 4 675 объектов, интерактивная "
        "геоаналитика и поиск ближайших мест отдыха."
    )

    places = load_places()
    areas = load_district_areas()
    overview_tab, map_tab, route_tab, data_tab = st.tabs(
        ["Обзор", "Карта", "Поиск и маршрут", "Данные"]
    )
    with overview_tab:
        render_overview(places, areas)
    with map_tab:
        render_maps(places)
    with route_tab:
        render_route_search(places)
    with data_tab:
        st.dataframe(places, width="stretch", hide_index=True)
        st.download_button(
            "Скачать подготовленный датасет",
            places.to_csv(index=False).encode("utf-8-sig"),
            file_name="moscow_leisure_places.csv",
            mime="text/csv",
        )
        st.caption("Источники и ограничения данных описаны в README проекта.")


if __name__ == "__main__":
    main()
