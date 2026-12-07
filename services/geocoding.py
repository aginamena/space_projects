import json
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def resolve_location_bbox(location, timeout=10):
    """Resolve a place name or address to a STAC-order bounding box."""
    location = location.strip()
    if not location:
        raise ValueError("Enter a city, province, country, or address.")

    query = urlencode({"q": location, "format": "jsonv2", "limit": 1})
    request = Request(
        f"https://nominatim.openstreetmap.org/search?{query}",
        headers={"User-Agent": "space-projects-eodms/1.0"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            results = json.load(response)
    except (URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Could not resolve location: {exc}") from exc

    if not results:
        raise ValueError(f"No matching place or address found for '{location}'.")

    result = results[0]
    try:
        south, north, west, east = (float(value) for value in result["boundingbox"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("The location service returned an invalid boundary.") from exc
    if not (-90 <= south <= north <= 90 and -180 <= west <= east <= 180):
        raise ValueError("The location service returned an invalid boundary.")

    return {
        "display_name": result.get("display_name", location),
        "bbox": [west, south, east, north],
    }
