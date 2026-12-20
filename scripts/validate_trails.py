"""Validate the data and relative file paths shipped to GitHub Pages."""

import argparse
import csv
import json
import math
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from build_trails import DIST, ROOT, ROUTE_ID, trail_link_key


class SiteLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = []

    def handle_starttag(self, tag, attrs):
        for key, url in attrs:
            if key not in {"href", "src"} or not url or url.startswith("#"):
                continue
            parts = urlsplit(url)
            if not parts.scheme and not parts.netloc:
                self.paths.append(parts.path)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_geometry(feature):
    route_id = feature["id"]
    geometry = feature["geometry"]
    require(feature["type"] == "Feature" and feature["properties"]["route_id"] == route_id,
            f"Inconsistent feature ID for {route_id}")
    require(geometry["type"] == "MultiLineString" and geometry["coordinates"],
            f"Invalid geometry for {route_id}")
    for line in geometry["coordinates"]:
        require(len(line) >= 2 and any(p != line[0] for p in line[1:]),
                f"Zero-length or empty line for {route_id}")
        for point in line:
            require(len(point) == 2 and all(type(n) in (float, int) and math.isfinite(n) for n in point),
                    f"Invalid coordinate in {route_id}")
            lon, lat = point
            require(113.80 <= lon <= 114.49 and 22.12 <= lat <= 22.57,
                    f"Coordinate outside the Hong Kong bounding box in {route_id}: {point}")


def verify(expected_count):
    catalogue = json.loads((DIST / "data" / "catalogue.json").read_text(encoding="utf-8"))
    geojson = json.loads((DIST / "trails.geojson").read_text(encoding="utf-8"))
    date.fromisoformat(catalogue["snapshot_date"])
    datetime.fromisoformat(catalogue["source"]["retrieved_at"])
    require(catalogue["source"] == geojson["source"] and "CSDI" in geojson["source"]["attribution"],
            "Published data files must include the same CSDI attribution and retrieval date")
    routes = catalogue["routes"]
    route_ids = {item["route_id"] for item in routes}
    require(len(route_ids) == len(routes) == catalogue["route_count"] == expected_count,
            f"Expected {expected_count} distinct catalogue routes")
    for route in routes:
        require(ROUTE_ID.fullmatch(route["route_id"]) and route["name"] and trail_link_key(route["official_url"]),
                f"Missing route name, stable ID or AFCD link: {route['route_id']}")
        distance = route["distance_km"]
        require(distance is None or (type(distance) in (float, int) and math.isfinite(distance) and distance > 0),
                f"Invalid reference distance: {route['route_id']}")

    features = {feature["id"]: feature for feature in geojson["features"]}
    mapped_ids = {item["route_id"] for item in routes if item["has_geometry"] is True}
    require(geojson["type"] == "FeatureCollection" and bool(mapped_ids), "No published route geometries")
    require(len(mapped_ids) == catalogue["mapped_count"] == len(geojson["features"]) and features.keys() == mapped_ids,
            "GeoJSON IDs and catalogue map coverage disagree")
    for feature in features.values():
        validate_geometry(feature)

    with (ROOT / "data" / "route_matches.csv").open(newline="", encoding="utf-8") as file:
        matches = list(csv.DictReader(file))
    require(len(matches) == len(route_ids) and {m["route_id"] for m in matches} == route_ids,
            "The match table must contain one row for every route")
    csdi_ids = [m["csdi_id"] for m in matches if m["csdi_id"]]
    require(len(csdi_ids) == len(set(csdi_ids)), "CSDI identifiers must be unique")
    for match in matches:
        route_id = match["route_id"]
        require(match["has_geometry"] == str(route_id in mapped_ids).lower(), f"Wrong map status for {route_id}")
        if route_id in mapped_ids:
            require(match["csdi_id"] and match["csdi_id"] == features[route_id]["properties"]["csdi_id"],
                    f"Missing CSDI reference for {route_id}")
        require(match["review_note"] and match["status"] in {"matched_by_url", "reviewed", "ambiguous", "missing"},
                f"Missing match notes for {route_id}")

    parser = SiteLinks()
    parser.feed((DIST / "index.html").read_text(encoding="utf-8"))
    for path in parser.paths:
        require(not path.startswith("/") and ".." not in Path(path).parts, f"Invalid site-relative path {path}")
        target = DIST / path
        require(target.is_file() and target.stat().st_size > 0, f"Missing website file: {path}")
    print(f"Validated {len(routes)} route IDs, {len(features)} geometries and {len(parser.paths)} site links.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--expected-count", type=int, default=150)
    verify(cli.parse_args().expected_count)
