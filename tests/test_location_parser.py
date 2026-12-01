import pytest

from location_parser import (
    LocationFormatError,
    format_location_code,
    parse_location_code,
    parse_locations,
    parse_single_location,
)

LAYOUT = {
    ("7", "2"): {}, ("1", "5"): {}, ("2", "7"): {}, ("44", "12"): {},
    ("3", "EC2"): {}, ("FW", "4"): {}, ("12", "8"): {},
}


@pytest.mark.parametrize("code, expected", [
    ("07002", ("7", "2")),
    ("92006", ("92", "6")),
    ("44012", ("44", "12")),
    ("01005", ("1", "5")),
    (" 07002 ", ("7", "2")),
])
def test_parse_code(code, expected):
    assert parse_location_code(code) == expected


@pytest.mark.parametrize("code", ["7002", "070020", "", "0700a", "07-02", "00002", "07000", "٠٧٠٠٢"])
def test_parse_code_rejects(code):
    with pytest.raises(LocationFormatError):
        parse_location_code(code)


def test_wrong_length_message_is_friendly():
    with pytest.raises(LocationFormatError) as error:
        parse_location_code("7002")
    message = str(error.value)
    assert "4 digits" in message and "07002" in message


@pytest.mark.parametrize("location, code", [
    (("7", "2"), "07002"),
    (("92", "6"), "92006"),
    (("3", "EC2"), None),
    (("FW", "4"), None),
])
def test_format_code(location, code):
    assert format_location_code(*location) == code


def test_round_trip():
    for code in ("07002", "92006", "63024"):
        assert format_location_code(*parse_location_code(code)) == code


def test_parse_list_of_codes():
    locations, errors = parse_locations("07002 01005\n44012", LAYOUT)
    assert errors == []
    assert locations == [("7", "2"), ("1", "5"), ("44", "12")]


def test_comma_separated_codes():
    locations, errors = parse_locations("07002,01005, 44012", LAYOUT)
    assert errors == []
    assert locations == [("7", "2"), ("1", "5"), ("44", "12")]


def test_older_aisle_bay_format_still_works():
    locations, errors = parse_locations("12,8 3,ec2 fw,4 07,002", LAYOUT)
    assert errors == []
    assert locations == [("12", "8"), ("3", "EC2"), ("FW", "4"), ("7", "2")]


def test_mixed_formats_and_duplicates():
    locations, errors = parse_locations("07002 7,2 3,EC2", LAYOUT)
    assert errors == []
    assert locations == [("7", "2"), ("3", "EC2")]


def test_unknown_location_names_code_and_aisle():
    locations, errors = parse_locations("92006", LAYOUT)
    assert locations == []
    assert errors == ["92006 (Aisle 92, Bay 6) is not in the warehouse layout."]


def test_errors_reported_per_token():
    locations, errors = parse_locations("07002 7002 abc", LAYOUT)
    assert locations == [("7", "2")]
    assert len(errors) == 2


def test_empty_input():
    assert parse_locations("   ", LAYOUT) == ([], ["Enter at least one pallet location."])


def test_single_location():
    assert parse_single_location("07002", LAYOUT) == (("7", "2"), None)
    assert parse_single_location("07002 01005", LAYOUT)[0] is None
    assert parse_single_location("", LAYOUT)[0] is None
    assert "not in the warehouse layout" in parse_single_location("92006", LAYOUT)[1]
