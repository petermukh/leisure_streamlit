"""Tests for local data loading and analytical calculations."""

from leisure_streamlit import district_density, load_district_areas, load_places


def test_prepared_dataset_shape() -> None:
    places = load_places()

    assert len(places) == 4_675
    assert places["Type"].nunique() == 8
    assert places["AdmArea"].nunique() == 12


def test_density_matches_all_districts() -> None:
    density = district_density(load_places(), load_district_areas())

    assert len(density) == 12
    assert density["Объектов на км²"].notna().all()
    assert (density["Объектов на км²"] > 0).all()
