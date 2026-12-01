import json
import re

import pytest

from app import GEOMETRY, WAREHOUSE_LAYOUT, app
from reach_trucks import DEMO_REACH_TRUCKS, nearest_reach_truck, rank_reach_trucks


@pytest.fixture
def client():
    return app.test_client()


def test_demo_data_is_two_available_reaches_in_aisles_60_and_19():
    assert sorted(t["aisle"] for t in DEMO_REACH_TRUCKS) == ["19", "60"]
    assert all(t["status"] == "available" for t in DEMO_REACH_TRUCKS)
    assert all((t["aisle"], t["bay"]) in WAREHOUSE_LAYOUT for t in DEMO_REACH_TRUCKS)


@pytest.mark.parametrize("location, aisle", [
    (("7", "2"), "19"),
    (("50", "4"), "60"),
    (("19", "2"), "19"),
    (("61", "9"), "60"),
])
def test_nearest_reach(location, aisle):
    nearest = nearest_reach_truck(rank_reach_trucks(location, GEOMETRY))
    assert nearest["aisle"] == aisle


def test_in_use_reach_is_skipped():
    trucks = [dict(t) for t in DEMO_REACH_TRUCKS]
    for truck in trucks:
        if truck["aisle"] == "19":
            truck["status"] = "in_use"
    nearest = nearest_reach_truck(rank_reach_trucks(("7", "2"), GEOMETRY, trucks))
    assert nearest["aisle"] == "60"


def test_no_location_means_no_nearest():
    ranked = rank_reach_trucks(None, GEOMETRY)
    assert len(ranked) == 2 and nearest_reach_truck(ranked) is None


def test_start_screen_shows_both_reaches(client):
    html = client.get("/").get_data(as_text=True)
    assert "Aisle 60" in html and "Aisle 19" in html
    assert html.count('class="ov-reach') == 2


def test_locate_shows_nearest_and_you_on_map(client):
    html = client.post("/", data={"action": "locate", "current_location": "07002"}).get_data(as_text=True)
    assert "Reach 2 is closest: Aisle 19" in html
    assert 'class="ov-you"' in html and 'class="ov-reach nearest"' in html


def test_locate_error_is_friendly(client):
    html = client.post("/", data={"action": "locate", "current_location": "7002"}).get_data(as_text=True)
    assert "has 4 digits" in html


def test_optimize_with_codes(client):
    response = client.post("/", data={"pallet_list": "01005 02007 3,EC2", "action": "optimize"})
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Route steps" in html and "01005" in html and "Nearest reach" in html
    scene = json.loads(re.search(r'id="scene-data">(.*?)</script>', html, re.S).group(1))
    assert len(scene["stops"]) == 3 and len(scene["reaches"]) == 2
    assert sum(1 for box in scene["boxes"] if box[4]) == 3


def test_optimize_bad_input_returns_to_form(client):
    html = client.post("/", data={"pallet_list": "92006", "action": "optimize"}).get_data(as_text=True)
    assert "92006 (Aisle 92, Bay 6) is not in the warehouse layout." in html
