"""Floor geometry derived from the warehouse layout.

The layout file only lists aisle/bay names, so positions here are a schematic:

* numbered aisles run left to right in aisle-number order,
* inside an aisle, odd bays sit on one side and even bays on the other, with
  bays 1/2 nearest the front, 3/4 behind them, and so on,
* ``EC1`` is the front endcap, ``EC2``/``EC3`` sit past the last bay,
* ``FW`` (front wall) and ``BW`` (back wall) run along the front and back.

Units: 1.0 is one bay position along an aisle.
"""

import math
from typing import Dict, List, Tuple

Location = Tuple[str, str]
Point = Tuple[float, float]

AISLE_PITCH = 2.4      # distance between neighbouring aisle centres
RACK_OFFSET = 0.75     # rack centre, left/right of the aisle centre
FRONT_LANE_Z = -2.2    # cross lane in front of the aisles
FRONT_WALL_Z = -5.0
WALL_AISLES = ("FW", "BW")


def aisle_sort_key(aisle: str) -> float:
    if aisle == "FW":
        return 0
    if aisle == "BW":
        return 9999
    return float(aisle)


def bay_sort_key(bay: str):
    """Endcaps first (by name), then numeric bays in order. Deterministic."""
    return (int(bay), "") if bay.isdigit() else (0, bay)


class StoreGeometry:
    def __init__(self, layout: Dict[Location, dict]):
        self.layout = layout
        bays_by_aisle: Dict[str, List[str]] = {}
        for aisle, bay in layout:
            bays_by_aisle.setdefault(aisle, [])
            if bay not in bays_by_aisle[aisle]:
                bays_by_aisle[aisle].append(bay)

        self.bays_by_aisle = bays_by_aisle
        self.aisles = sorted(bays_by_aisle, key=aisle_sort_key)
        self.numbered_aisles = [a for a in self.aisles if a not in WALL_AISLES]
        self.bays = sorted({bay for _, bay in layout}, key=bay_sort_key)

        self.aisle_length: Dict[str, int] = {}
        for aisle in self.numbered_aisles:
            numeric = [int(b) for b in bays_by_aisle[aisle] if b.isdigit()]
            self.aisle_length[aisle] = max((math.ceil(n / 2) for n in numeric), default=1)

        numbers = [float(a) for a in self.numbered_aisles] or [1.0]
        self.min_x = min(numbers) * AISLE_PITCH
        self.max_x = max(numbers) * AISLE_PITCH
        self.max_length = max(self.aisle_length.values(), default=1)
        self.back_lane_z = self.max_length + 3.6
        self.back_wall_z = self.back_lane_z + 1.6

    # -- positions ---------------------------------------------------------

    def aisle_x(self, aisle: str) -> float:
        return float(aisle) * AISLE_PITCH

    def bay_depth(self, aisle: str, bay: str) -> float:
        """Distance of a bay from the front of its (numbered) aisle."""
        if bay.isdigit():
            return float(math.ceil(int(bay) / 2))
        if bay.upper() == "EC1":
            return 0.0
        length = self.aisle_length.get(aisle, 1)
        digits = "".join(ch for ch in bay if ch.isdigit())
        extra = max(int(digits) - 1, 1) if digits else 1
        return float(length + extra)

    def bay_side(self, bay: str) -> int:
        """-1 for the odd side, +1 for the even side, 0 for endcaps."""
        if not bay.isdigit():
            return 0
        return 1 if int(bay) % 2 == 0 else -1

    def _wall_x(self, aisle: str, bay: str) -> float:
        numeric = [int(b) for b in self.bays_by_aisle.get(aisle, []) if b.isdigit()]
        count = max(numeric, default=1)
        index = int(bay) if bay.isdigit() else 1
        if count <= 1:
            return (self.min_x + self.max_x) / 2
        fraction = (min(max(index, 1), count) - 1) / (count - 1)
        return self.min_x + fraction * (self.max_x - self.min_x)

    def walk_point(self, location: Location) -> Point:
        """Where a truck stands to work a location (aisle centre line)."""
        aisle, bay = location
        if aisle == "FW":
            return self._wall_x(aisle, bay), FRONT_LANE_Z
        if aisle == "BW":
            return self._wall_x(aisle, bay), self.back_lane_z
        return self.aisle_x(aisle), self.bay_depth(aisle, bay)

    def rack_point(self, location: Location) -> Point:
        """Centre of the rack position itself."""
        aisle, bay = location
        if aisle == "FW":
            return self._wall_x(aisle, bay), FRONT_WALL_Z
        if aisle == "BW":
            return self._wall_x(aisle, bay), self.back_wall_z
        x, z = self.walk_point(location)
        return x + self.bay_side(bay) * RACK_OFFSET, z

    # -- travel ------------------------------------------------------------

    def walk_route(self, start: Location, end: Location) -> List[Point]:
        """Floor polyline from one location to another, using the cross lanes."""
        (x1, z1), (x2, z2) = self.walk_point(start), self.walk_point(end)
        same_aisle = start[0] == end[0] and start[0] not in WALL_AISLES
        if same_aisle or x1 == x2:
            return [(x1, z1), (x2, z2)]

        front = abs(z1 - FRONT_LANE_Z) + abs(z2 - FRONT_LANE_Z)
        back = abs(z1 - self.back_lane_z) + abs(z2 - self.back_lane_z)
        lane = FRONT_LANE_Z if front <= back else self.back_lane_z
        points = [(x1, z1), (x1, lane), (x2, lane), (x2, z2)]
        return [p for i, p in enumerate(points) if i == 0 or p != points[i - 1]]

    def walk_distance(self, start: Location, end: Location) -> float:
        points = self.walk_route(start, end)
        return sum(
            abs(bx - ax) + abs(bz - az)
            for (ax, az), (bx, bz) in zip(points, points[1:])
        )

    def aisles_apart(self, start: Location, end: Location) -> int:
        (x1, _), (x2, _) = self.walk_point(start), self.walk_point(end)
        return int(round(abs(x1 - x2) / AISLE_PITCH))
