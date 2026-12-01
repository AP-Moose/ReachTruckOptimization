from flask import Flask, render_template, request

from layout_geometry import StoreGeometry
from location_parser import (
    describe_location,
    format_location_code,
    parse_locations,
    parse_single_location,
)
from reach_trucks import nearest_reach_truck, rank_reach_trucks
from store_views import (
    build_scene,
    generate_marker_svg,
    generate_overview_svg,
    generate_path_svg,
    generate_warehouse_svg,
    grid_center,
)
from warehouse_optimizer import load_warehouse_layout, a_star_search

app = Flask(__name__)
WAREHOUSE_LAYOUT = load_warehouse_layout('warehouse_layout.csv')
GEOMETRY = StoreGeometry(WAREHOUSE_LAYOUT)

EXAMPLE_INPUT = "01005 02007 44012 45013 3,EC2"
EXAMPLE_CURRENT_LOCATION = "07002"


def parse_pallet_list(raw_input):
    return parse_locations(raw_input, WAREHOUSE_LAYOUT)


def location_view(location):
    """Display fields for one location."""
    aisle, bay = location
    return {
        'aisle': aisle,
        'bay': bay,
        'code': format_location_code(aisle, bay),
        'label': describe_location(aisle, bay),
    }


def render_start(pallet_list_raw='', current_raw='', current_location=None,
                 error_messages=None, locate_error=None):
    reach_trucks = rank_reach_trucks(current_location, GEOMETRY)
    return render_template(
        'index.html',
        example_input=EXAMPLE_INPUT,
        example_current=EXAMPLE_CURRENT_LOCATION,
        pallet_list=pallet_list_raw,
        current_location_raw=current_raw,
        current=location_view(current_location) if current_location else None,
        error_messages=error_messages,
        locate_error=locate_error,
        reach_trucks=reach_trucks,
        nearest_reach=nearest_reach_truck(reach_trucks),
        overview_svg=generate_overview_svg(GEOMETRY, reach_trucks, current_location),
    )


@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method != 'POST':
        return render_start()

    pallet_list_raw = request.form.get('pallet_list', '').strip()
    current_raw = request.form.get('current_location', '').strip()
    action = request.form.get('action', 'optimize')

    current_location, locate_error = (None, None)
    if current_raw or action == 'locate':
        current_location, locate_error = parse_single_location(current_raw, WAREHOUSE_LAYOUT)

    if action == 'locate' or locate_error:
        return render_start(pallet_list_raw, current_raw, current_location,
                            locate_error=locate_error)

    pallet_list, errors = parse_pallet_list(pallet_list_raw)
    if errors:
        return render_start(pallet_list_raw, current_raw, current_location,
                            error_messages=errors)

    start_location, path, total_cost = a_star_search(pallet_list, WAREHOUSE_LAYOUT)
    if path is None:
        return render_start(pallet_list_raw, current_raw, current_location,
                            error_messages=["No valid route was found for those pallet locations."])

    # Nearest reach is measured from where you are if given, else from the first stop.
    reach_origin = current_location or start_location
    reach_trucks = rank_reach_trucks(reach_origin, GEOMETRY)

    combined_svg = generate_warehouse_svg(GEOMETRY).replace(
        '</svg>',
        generate_path_svg(path, GEOMETRY)
        + generate_marker_svg(GEOMETRY, reach_trucks, current_location)
        + '</svg>',
    )
    focus_x, focus_y = grid_center(GEOMETRY, start_location)

    return render_template(
        'visualization.html',
        start_location=describe_location(*start_location),
        start=location_view(start_location),
        steps=[dict(step, **location_view(step['Move to'])) for step in path],
        path=path,
        total_cost=total_cost,
        pallet_count=len(path),
        combined_svg=combined_svg,
        map_focus={'x': focus_x, 'y': focus_y},
        scene=build_scene(GEOMETRY, path, reach_trucks, current_location),
        reach_trucks=reach_trucks,
        nearest_reach=nearest_reach_truck(reach_trucks),
        reach_from_you=current_location is not None,
    )


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
