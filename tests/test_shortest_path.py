"""Tests for deterministic geospatial helpers."""

from shortest_path import distance_km, get_nearest


def test_distance_is_zero_for_same_point() -> None:
    assert distance_km((55.75, 37.62), (55.75, 37.62)) == 0


def test_get_nearest_orders_places_by_distance() -> None:
    origin = (55.75, 37.62)
    places = [
        ("Far", "Address 2", 55.90, 37.80),
        ("Near", "Address 1", 55.751, 37.621),
        ("Middle", "Address 3", 55.80, 37.70),
    ]

    result = get_nearest(origin, places, limit=2)

    assert [place[0] for place in result] == ["Near", "Middle"]
    assert all(place[-1] >= 0 for place in result)
