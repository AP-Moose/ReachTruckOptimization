"""Map rendering: the flat grid map, the start-screen overview and 3D scene data."""

from html import escape
from typing import Dict, List, Optional, Tuple

from layout_geometry import (
    AISLE_PITCH,
    FRONT_WALL_Z,
    WALL_AISLES,
    StoreGeometry,
)
from location_parser import describe_location, format_location_code

Location = Tuple[str, str]

# -- flat grid map (result view) ---------------------------------------------

GRID_AISLE_WIDTH = 50
GRID_BAY_HEIGHT = 30


def _grid_cell(geometry: StoreGeometry, location: Location) -> Tuple[float, float]:
    """Top-left corner of a location's cell on the flat grid map."""
    aisle, bay = location
    column = geometry.aisles.index(aisle) if aisle in geometry.aisles else -1
    row = geometry.bays.index(bay) if bay in geometry.bays else -1
    return (column + 1) * GRID_AISLE_WIDTH, (row + 1) * GRID_BAY_HEIGHT


def grid_center(geometry: StoreGeometry, location: Location) -> Tuple[float, float]:
    x, y = _grid_cell(geometry, location)
    return x + (GRID_AISLE_WIDTH - 5) / 2, y + (GRID_BAY_HEIGHT - 5) / 2


def generate_warehouse_svg(geometry: StoreGeometry) -> str:
    svg = []
    cell_w, cell_h = GRID_AISLE_WIDTH - 5, GRID_BAY_HEIGHT - 5
    svg_width = (len(geometry.aisles) + 1) * GRID_AISLE_WIDTH
    svg_height = (len(geometry.bays) + 1) * GRID_BAY_HEIGHT + 100

    for aisle, bay in geometry.layout:
        x, y = _grid_cell(geometry, (aisle, bay))
        if aisle in WALL_AISLES:
            fill_color = "#FFB3BA" if aisle == "FW" else "#BAFFC9"
        else:
            fill_color = "#ffffff"
        svg.append(f'<rect x="{x}" y="{y}" width="{cell_w}" height="{cell_h}" class="bay" fill="{fill_color}" stroke="#000" />')
        svg.append(f'<text x="{x + cell_w / 2}" y="{y + cell_h / 2}" text-anchor="middle" dominant-baseline="middle" font-size="10">{aisle},{bay}</text>')

    for aisle in geometry.aisles:
        x, _ = _grid_cell(geometry, (aisle, geometry.bays[0]))
        svg.append(f'<text x="{x + cell_w / 2}" y="15" text-anchor="middle" font-size="12" font-weight="bold">{aisle}</text>')

    for bay in geometry.bays:
        _, y = _grid_cell(geometry, (geometry.aisles[0], bay))
        svg.append(f'<text x="5" y="{y + cell_h / 2}" text-anchor="start" dominant-baseline="middle" font-size="12" font-weight="bold">{bay}</text>')

    return f'<svg width="{svg_width}" height="{svg_height}" viewBox="0 0 {svg_width} {svg_height}">' + ''.join(svg) + '</svg>'


def generate_path_svg(path: List[Dict], geometry: StoreGeometry) -> str:
    svg = []
    centers = [grid_center(geometry, step['Move to']) for step in path]

    for (prev_x, prev_y), (x, y) in zip(centers, centers[1:]):
        svg.append(f'<line x1="{prev_x}" y1="{prev_y}" x2="{x}" y2="{y}" class="path" stroke="#0000ff" stroke-width="2" />')

    last = len(centers) - 1
    for i, (x, y) in enumerate(centers):
        if i == 0:
            svg.append(f'<circle cx="{x}" cy="{y}" r="5" class="start" fill="#00ff00" />')
        elif i == last:
            svg.append(f'<circle cx="{x}" cy="{y}" r="5" class="end" fill="#ff0000" />')
        else:
            svg.append(f'<circle cx="{x}" cy="{y}" r="3" class="path_point" fill="#0000ff" />')

    return ''.join(svg)


def generate_marker_svg(geometry: StoreGeometry, reach_trucks: List[Dict], you: Optional[Location]) -> str:
    """Reach truck and "you" markers for the flat grid map."""
    svg = []
    for truck in reach_trucks:
        x, y = grid_center(geometry, truck["location"])
        css = "reach-marker nearest" if truck["nearest"] else "reach-marker"
        name = escape(truck["name"])
        svg.append(
            f'<g class="{css}"><title>{name}, {escape(truck["label"])}</title>'
            f'<rect x="{x - 11}" y="{y - 11}" width="22" height="22" rx="5" />'
            f'<text x="{x}" y="{y + 1}" text-anchor="middle" dominant-baseline="middle">R</text>'
            f'<text class="marker-label" x="{x}" y="{y - 17}" text-anchor="middle">{name}</text></g>'
        )
    if you is not None:
        x, y = grid_center(geometry, you)
        svg.append(
            f'<g class="you-marker"><title>You</title><circle cx="{x}" cy="{y}" r="8" />'
            f'<text class="marker-label" x="{x}" y="{y + 24}" text-anchor="middle">You</text></g>'
        )
    return ''.join(svg)


# -- start-screen overview ----------------------------------------------------

OVERVIEW_X = 6.0     # px per aisle number
OVERVIEW_Z = 7.0     # px per bay position
OVERVIEW_PAD_X = 14
OVERVIEW_PAD_TOP = 26
OVERVIEW_PAD_BOTTOM = 30


def generate_overview_svg(geometry: StoreGeometry, reach_trucks: List[Dict], you: Optional[Location]) -> str:
    """Whole-store schematic that fits a phone width, with reach trucks and you."""

    def px(point):
        x, z = point
        return (
            OVERVIEW_PAD_X + (x - geometry.min_x) / AISLE_PITCH * OVERVIEW_X + OVERVIEW_X,
            OVERVIEW_PAD_TOP + (z - FRONT_WALL_Z) * OVERVIEW_Z,
        )

    width = OVERVIEW_PAD_X * 2 + (geometry.max_x - geometry.min_x) / AISLE_PITCH * OVERVIEW_X + OVERVIEW_X * 2
    floor_bottom = px((geometry.min_x, geometry.back_wall_z))[1] + OVERVIEW_Z
    height = floor_bottom + OVERVIEW_PAD_BOTTOM
    left, right = px((geometry.min_x, 0))[0] - 4, px((geometry.max_x, 0))[0] + 4
    front_y, back_y = px((0, FRONT_WALL_Z))[1], px((0, geometry.back_wall_z))[1]

    svg = [
        f'<svg class="overview-map" viewBox="0 0 {width:.0f} {height:.0f}" role="img" '
        f'aria-label="Store map showing reach truck positions">',
        f'<rect class="ov-floor" x="{left - 4:.1f}" y="{front_y - 5:.1f}" width="{right - left + 8:.1f}" height="{back_y - front_y + 10:.1f}" rx="4" />',
        f'<rect class="ov-wall" x="{left:.1f}" y="{front_y - 2:.1f}" width="{right - left:.1f}" height="4" />',
        f'<rect class="ov-wall" x="{left:.1f}" y="{back_y - 2:.1f}" width="{right - left:.1f}" height="4" />',
    ]

    marked_aisles = {t["aisle"] for t in reach_trucks}
    if you is not None and you[0] not in WALL_AISLES:
        marked_aisles.add(you[0])

    for aisle in geometry.numbered_aisles:
        x, top = px((geometry.aisle_x(aisle), 0))
        bottom = px((0, geometry.aisle_length[aisle] + 1))[1]
        css = "ov-aisle marked" if aisle in marked_aisles else "ov-aisle"
        svg.append(f'<rect class="{css}" x="{x - 1.9:.1f}" y="{top:.1f}" width="3.8" height="{bottom - top:.1f}" rx="1" />')

    label_y = floor_bottom + 16
    for aisle in geometry.numbered_aisles:
        if aisle in marked_aisles:
            x, _ = px((geometry.aisle_x(aisle), 0))
            svg.append(f'<text class="ov-tick" x="{x:.1f}" y="{label_y:.1f}" text-anchor="middle">A{escape(aisle)}</text>')

    nearest = next((t for t in reach_trucks if t["nearest"]), None)
    if you is not None and nearest is not None:
        points = geometry.walk_route(you, nearest["location"])
        coords = " ".join(f"{px(p)[0]:.1f},{px(p)[1]:.1f}" for p in points)
        svg.append(f'<polyline class="ov-link" points="{coords}" />')

    for truck in reach_trucks:
        x, y = px(geometry.walk_point(truck["location"]))
        css = "ov-reach nearest" if truck["nearest"] else "ov-reach"
        name = escape(truck["name"])
        svg.append(
            f'<g class="{css}"><title>{name}, {escape(truck["label"])}</title>'
            f'<rect x="{x - 7:.1f}" y="{y - 7:.1f}" width="14" height="14" rx="3.5" />'
            f'<text class="ov-glyph" x="{x:.1f}" y="{y + 0.5:.1f}" text-anchor="middle" dominant-baseline="middle">R</text>'
            f'<text class="ov-label" x="{x:.1f}" y="{front_y - 12:.1f}" text-anchor="middle">{name}</text></g>'
        )

    if you is not None:
        x, y = px(geometry.walk_point(you))
        anchor = "end" if x > width - 40 else "start" if x < 40 else "middle"
        svg.append(
            f'<g class="ov-you"><title>You</title><circle class="ov-you-ring" cx="{x:.1f}" cy="{y:.1f}" r="9" />'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" />'
            f'<text class="ov-label" x="{x:.1f}" y="{y + 20:.1f}" text-anchor="{anchor}">You</text></g>'
        )

    svg.append('</svg>')
    return ''.join(svg)


# -- 3D scene data ------------------------------------------------------------


def _round(value: float) -> float:
    return round(value, 2)


def build_scene(
    geometry: StoreGeometry,
    path: List[Dict],
    reach_trucks: List[Dict],
    you: Optional[Location],
) -> Dict:
    """Plain data for the 3D result view; drawing happens in the browser."""
    stop_number = {step['Move to']: index for index, step in enumerate(path, start=1)}

    wall_width = {}
    for wall in WALL_AISLES:
        numeric = [int(b) for b in geometry.bays_by_aisle.get(wall, []) if b.isdigit()]
        count = max(numeric, default=1)
        spacing = (geometry.max_x - geometry.min_x) / (count - 1) if count > 1 else 4.0
        wall_width[wall] = spacing * 0.86

    boxes = []
    for location in geometry.layout:
        aisle, bay = location
        x, z = geometry.rack_point(location)
        if aisle in WALL_AISLES:
            w, d = wall_width[aisle], 0.9
        elif geometry.bay_side(bay) == 0:
            w, d = 1.9, 0.7
        else:
            w, d = 0.7, 0.9
        boxes.append([_round(x), _round(z), _round(w), d, stop_number.get(location, 0)])

    route: List[List[float]] = []
    for previous, current in zip(path, path[1:]):
        for x, z in geometry.walk_route(previous['Move to'], current['Move to']):
            point = [_round(x), _round(z)]
            if not route or route[-1] != point:
                route.append(point)

    stops = []
    for index, step in enumerate(path, start=1):
        location = step['Move to']
        x, z = geometry.rack_point(location)
        stops.append({
            "n": index,
            "x": _round(x),
            "z": _round(z),
            "label": format_location_code(*location) or describe_location(*location),
        })

    aisles = [
        [aisle, _round(geometry.aisle_x(aisle)), geometry.aisle_length[aisle]]
        for aisle in geometry.numbered_aisles
    ]

    trucks = []
    for truck in reach_trucks:
        x, z = geometry.walk_point(truck["location"])
        trucks.append({"name": truck["name"], "x": _round(x), "z": _round(z), "nearest": truck["nearest"]})

    you_point = None
    if you is not None:
        x, z = geometry.walk_point(you)
        you_point = {"x": _round(x), "z": _round(z)}

    return {
        "bounds": {
            "minX": _round(geometry.min_x), "maxX": _round(geometry.max_x),
            "minZ": _round(FRONT_WALL_Z), "maxZ": _round(geometry.back_wall_z),
        },
        "boxes": boxes,
        "aisles": aisles,
        "route": route,
        "stops": stops,
        "reaches": trucks,
        "you": you_point,
    }
