"""Geocoding and walking-route helpers for the Streamlit application."""

from __future__ import annotations

from heapq import nsmallest
from math import asin, cos, radians, sin, sqrt
from typing import Iterable, Sequence

import folium
import networkx as nx
import osmnx as ox
import requests

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "moscow-leisure-analysis/1.0"


class GeocodingError(RuntimeError):
    """Raised when an address cannot be resolved to coordinates."""


def get_long_lat_by_text(street: str, number: str) -> tuple[float, float]:
    """Resolve a Moscow address with OpenStreetMap's Nominatim service."""
    query = ", ".join(part for part in ("Москва", street.strip(), number.strip()) if part)
    if not street.strip():
        raise GeocodingError("Введите название улицы.")

    try:
        response = requests.get(
            NOMINATIM_URL,
            params={"q": query, "format": "jsonv2", "limit": 1},
            headers={"User-Agent": USER_AGENT},
            timeout=15,
        )
        response.raise_for_status()
        result = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise GeocodingError("Сервис геокодирования временно недоступен.") from exc

    if not result:
        raise GeocodingError("Адрес не найден. Проверьте улицу и номер дома.")

    return float(result[0]["lat"]), float(result[0]["lon"])


def distance_km(point_a: Sequence[float], point_b: Sequence[float]) -> float:
    """Return the great-circle distance between two latitude/longitude pairs."""
    lat1, lon1 = map(radians, point_a)
    lat2, lon2 = map(radians, point_b)
    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1
    haversine = (
        sin(delta_lat / 2) ** 2
        + cos(lat1) * cos(lat2) * sin(delta_lon / 2) ** 2
    )
    return 2 * 6371.0088 * asin(sqrt(haversine))


def get_nearest(
    location: Sequence[float],
    data: Iterable[tuple[str, str, float, float]],
    limit: int = 3,
) -> list[tuple[str, str, float, float, float]]:
    """Return the nearest leisure places, including distance in kilometres."""
    ranked = [
        (name, address, float(lat), float(lon), distance_km(location, (lat, lon)))
        for name, address, lat, lon in data
    ]
    return nsmallest(limit, ranked, key=lambda place: place[-1])


def plot_path(start: Sequence[float], end: Sequence[float]) -> folium.Map:
    """Build a walking-route map between two coordinates."""
    graph = ox.graph_from_point(tuple(start), dist=5_000, network_type="walk")
    start_node = ox.distance.nearest_nodes(graph, start[1], start[0])
    end_node = ox.distance.nearest_nodes(graph, end[1], end[0])
    route = nx.shortest_path(graph, start_node, end_node, weight="length")

    route_map = folium.Map(location=start, zoom_start=13)
    folium.Marker(start, tooltip="Начальная точка", icon=folium.Icon(color="green")).add_to(
        route_map
    )
    folium.Marker(end, tooltip="Место досуга", icon=folium.Icon(color="red")).add_to(
        route_map
    )
    coordinates = [(graph.nodes[node]["y"], graph.nodes[node]["x"]) for node in route]
    folium.PolyLine(coordinates, color="#2563eb", weight=5).add_to(route_map)
    route_map.fit_bounds(coordinates)
    return route_map
