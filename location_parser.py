"""Parsing and formatting of pallet location input.

Primary format is ``AABBB``: a 2-digit aisle followed by a 3-digit bay, both
zero padded.  ``07002`` is Aisle 7, Bay 2 and ``92006`` is Aisle 92, Bay 6.

The older ``aisle,bay`` format (``7,2``, ``3,EC2``, ``FW,4``) keeps working so
endcaps and wall locations, which have no numeric bay, can still be entered.
"""

import re
from typing import Dict, Iterable, List, Optional, Tuple

Location = Tuple[str, str]

CODE_LENGTH = 5
AISLE_DIGITS = 2
BAY_DIGITS = 3
CODE_EXAMPLE = "07002"
CODE_HINT = (
    "Use 5 digits: 2-digit aisle + 3-digit bay, like "
    f"{CODE_EXAMPLE} for Aisle 7, Bay 2."
)

_WALL_AISLES = {"FW", "BW"}
_SEPARATORS = re.compile(r"[\s;]+")


class LocationFormatError(ValueError):
    """Raised when a token cannot be read as a location."""


def parse_location_code(code: str) -> Location:
    """Turn an ``AABBB`` code into an ``(aisle, bay)`` pair of strings."""
    code = code.strip()
    if not code.isascii() or not code.isdigit():
        raise LocationFormatError(f"'{code}' is not a location code. {CODE_HINT}")
    if len(code) != CODE_LENGTH:
        count = len(code)
        raise LocationFormatError(
            f"'{code}' has {count} digit{'s' if count != 1 else ''}. {CODE_HINT}"
        )

    aisle = int(code[:AISLE_DIGITS])
    bay = int(code[AISLE_DIGITS:])
    if aisle == 0:
        raise LocationFormatError(
            f"'{code}' starts with aisle 00. Aisles start at 01. {CODE_HINT}"
        )
    if bay == 0:
        raise LocationFormatError(
            f"'{code}' ends with bay 000. Bays start at 001. {CODE_HINT}"
        )
    return str(aisle), str(bay)


def format_location_code(aisle: str, bay: str) -> Optional[str]:
    """Return the ``AABBB`` code for a location, or None if it has no code.

    Endcaps and wall locations have no numeric aisle/bay pair, so they return
    None and are shown in the long form only.
    """
    aisle, bay = str(aisle), str(bay)
    if not (aisle.isdigit() and bay.isdigit()):
        return None
    aisle_number, bay_number = int(aisle), int(bay)
    if not (0 < aisle_number < 10 ** AISLE_DIGITS and 0 < bay_number < 10 ** BAY_DIGITS):
        return None
    return f"{aisle_number:0{AISLE_DIGITS}d}{bay_number:0{BAY_DIGITS}d}"


def describe_location(aisle: str, bay: str) -> str:
    return f"Aisle {aisle}, Bay {bay}"


def _normalise_number(value: str) -> str:
    return str(int(value)) if value.isascii() and value.isdigit() else value


def _parse_aisle_bay_pair(aisle: str, bay: str) -> Location:
    aisle = aisle.upper() if aisle.upper() in _WALL_AISLES else _normalise_number(aisle)
    return aisle, _normalise_number(bay.upper())


def parse_location_token(token: str) -> List[Location]:
    """Read one whitespace-free token.

    Returns a list because ``07002,92006`` is accepted as two codes.
    """
    parts = [part.strip() for part in token.strip().strip(",").split(",")]
    parts = [part for part in parts if part]
    if not parts:
        raise LocationFormatError(f"Couldn't read '{token}'. {CODE_HINT}")

    if len(parts) == 1:
        return [parse_location_code(parts[0])]

    if all(part.isdigit() and len(part) == CODE_LENGTH for part in parts):
        return [parse_location_code(part) for part in parts]

    if len(parts) == 2:
        return [_parse_aisle_bay_pair(parts[0], parts[1])]

    raise LocationFormatError(
        f"Couldn't read '{token}'. {CODE_HINT} Endcaps use aisle,bay like 3,EC2."
    )


def _not_in_layout_message(location: Location) -> str:
    code = format_location_code(*location)
    label = describe_location(*location)
    if code:
        return f"{code} ({label}) is not in the warehouse layout."
    return f"{label} is not in the warehouse layout."


def parse_locations(raw_input: str, layout: Dict[Location, dict]) -> Tuple[List[Location], List[str]]:
    """Parse a pasted drop list into unique, known locations plus error messages."""
    tokens = [token for token in _SEPARATORS.split(raw_input.strip()) if token.strip(",")]
    if not tokens:
        return [], ["Enter at least one pallet location."]

    locations: List[Location] = []
    errors: List[str] = []

    for token in tokens:
        try:
            parsed = parse_location_token(token)
        except LocationFormatError as error:
            errors.append(str(error))
            continue

        for location in parsed:
            if location not in layout:
                errors.append(_not_in_layout_message(location))
            elif location not in locations:
                locations.append(location)

    if not locations and not errors:
        errors.append("Enter at least one valid pallet location.")

    return locations, _unique(errors)


def parse_single_location(raw_input: str, layout: Dict[Location, dict]) -> Tuple[Optional[Location], Optional[str]]:
    """Parse a field that holds exactly one location (for example, where you are)."""
    tokens = [token for token in _SEPARATORS.split(raw_input.strip()) if token.strip(",")]
    if not tokens:
        return None, f"Enter where you are. {CODE_HINT}"
    if len(tokens) > 1:
        return None, f"Enter one location for where you are. {CODE_HINT}"

    try:
        parsed = parse_location_token(tokens[0])
    except LocationFormatError as error:
        return None, str(error)

    if len(parsed) != 1:
        return None, f"Enter one location for where you are. {CODE_HINT}"
    if parsed[0] not in layout:
        return None, _not_in_layout_message(parsed[0])
    return parsed[0], None


def _unique(items: Iterable[str]) -> List[str]:
    seen = set()
    result = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result
