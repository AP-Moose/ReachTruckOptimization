"""Reach truck positions and the nearest-reach lookup.

Demo data for this store: two reach trucks, one parked in Aisle 60 and one in
Aisle 19, neither in use.  Only the aisle is known, so each is placed at the
front of its aisle (bay 1) for map and distance purposes.
"""

from typing import Dict, List, Optional, Tuple

from layout_geometry import StoreGeometry

Location = Tuple[str, str]

AVAILABLE = "available"
IN_USE = "in_use"

DEMO_REACH_TRUCKS: List[Dict[str, str]] = [
    {"id": "reach-1", "name": "Reach 1", "aisle": "60", "bay": "1", "status": AVAILABLE},
    {"id": "reach-2", "name": "Reach 2", "aisle": "19", "bay": "1", "status": AVAILABLE},
]


def describe_gap(aisles_apart: int) -> str:
    if aisles_apart == 0:
        return "same aisle"
    return f"{aisles_apart} aisle{'s' if aisles_apart != 1 else ''} away"


def rank_reach_trucks(
    location: Optional[Location],
    geometry: StoreGeometry,
    reach_trucks: Optional[List[Dict[str, str]]] = None,
) -> List[Dict]:
    """Return reach trucks with distance info, nearest available one first.

    With no location, trucks come back in their listed order and none is
    flagged as nearest.
    """
    trucks = DEMO_REACH_TRUCKS if reach_trucks is None else reach_trucks
    ranked = []
    for order, truck in enumerate(trucks):
        parked = (truck["aisle"], truck["bay"])
        entry = dict(truck)
        entry.update(
            location=parked,
            label=f"Aisle {truck['aisle']}",
            available=truck["status"] == AVAILABLE,
            status_label="Available" if truck["status"] == AVAILABLE else "In use",
            order=order,
            nearest=False,
            distance=None,
            aisles_apart=None,
            gap_label=None,
        )
        if location is not None:
            entry["distance"] = geometry.walk_distance(location, parked)
            entry["aisles_apart"] = geometry.aisles_apart(location, parked)
            entry["gap_label"] = describe_gap(entry["aisles_apart"])
        ranked.append(entry)

    if location is None:
        return ranked

    ranked.sort(key=lambda t: (not t["available"], t["distance"], t["order"]))
    if ranked and ranked[0]["available"]:
        ranked[0]["nearest"] = True
    return ranked


def nearest_reach_truck(ranked: List[Dict]) -> Optional[Dict]:
    return next((truck for truck in ranked if truck["nearest"]), None)
