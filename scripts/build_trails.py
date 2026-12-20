"""Build public catalogue and route lines from the local workbook and CSDI data."""

import argparse
import csv
import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DIST = ROOT / "dist"
ROUTE_ID = re.compile(r"[A-Z]+-\d+")
XML = {
    "s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
PROVIDER = {
    "name": "郊野公園的遠足徑",
    "attribution": "香港特別行政區政府 · 漁農自然護理署 · 空間數據共享平台（CSDI）",
    "url": "https://portal.csdi.gov.hk/csdi-webpage/dataset/afcd_rcd_1665568199103_4360",
    "terms": "https://portal.csdi.gov.hk/csdi-webpage/doc/TNC",
}
# CSDI does not supply a WEBSITE for oth_53. The AFCD detail page and CSDI
# agree on the name, area, route category, 7.1 km reference and endpoints.
MANUAL_MATCHES = {"AF-699": ("oth_53", "荃錦至石龍拱")}


def trail_link_key(url):
    parts = urlsplit(url or "")
    if parts.scheme != "https" or parts.netloc not in {"hiking.gov.hk", "www.hiking.gov.hk"}:
        return None
    match = re.fullmatch(r"/trail/info/id/([\w+=/.-]+?)(?:/map_type/\d+)?/?", unquote(parts.path))
    return match[1] if match else None


def workbook_routes(path):
    with ZipFile(path) as archive:
        sheet = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
        relations = ET.fromstring(archive.read("xl/worksheets/_rels/sheet1.xml.rels"))
        strings = []
        if "xl/sharedStrings.xml" in archive.namelist():
            shared_strings = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            strings = [xml_text(item) for item in shared_strings]

    targets = {item.attrib["Id"]: item.attrib["Target"] for item in relations}
    links = {
        item.attrib["ref"]: targets[item.attrib[f"{{{XML['r']}}}id"]]
        for item in sheet.findall("s:hyperlinks/s:hyperlink", XML)
    }
    routes = []
    for row in sheet.findall("s:sheetData/s:row", XML):
        number = row.attrib["r"]
        cell = row.find(f"s:c[@r='B{number}']", XML)
        if cell is None:
            continue
        value = cell.findtext("s:v", "", XML)
        if cell.get("t") == "s":
            value = strings[int(value)]
        elif cell.get("t") == "inlineStr":
            value = xml_text(cell)
        if not ROUTE_ID.fullmatch(value):
            continue
        official_url = links.get(f"N{number}")
        if not trail_link_key(official_url):
            raise ValueError(f"Missing or unexpected AFCD detail link for {value}")
        routes.append((value, official_url))
    if not routes or len(dict(routes)) != len(routes):
        raise ValueError("The workbook must contain distinct route identifiers")
    return routes


def xml_text(element):
    return "".join(node.text or "" for node in element.findall(".//s:t", XML))


def feature_index(features):
    by_link = defaultdict(list)
    by_id = {}
    for feature in features:
        props = feature["properties"]
        csdi_id = props["TRAIL_ID"]
        if not csdi_id or csdi_id in by_id:
            raise ValueError(f"Repeated or missing CSDI identifier: {csdi_id}")
        by_id[csdi_id] = feature
        if key := trail_link_key(props.get("WEBSITE")):
            by_link[key].append(feature)
    return by_link, by_id


def match_route(route_id, official_url, by_link, by_id):
    candidates = by_link[trail_link_key(official_url)]
    if len(candidates) == 1:
        return candidates[0], "matched_by_url", "官方詳情連結唯一匹配"
    if not candidates and route_id in MANUAL_MATCHES:
        csdi_id, expected_name = MANUAL_MATCHES[route_id]
        candidate = by_id.get(csdi_id)
        if candidate and candidate["properties"]["TRAIL_NAME_TC"] == expected_name:
            return candidate, "reviewed", "比對名稱、新界西區、特色路線、7.1 公里及起終點"
    if candidates:
        ids = ", ".join(item["properties"]["TRAIL_ID"] for item in candidates)
        return None, "ambiguous", f"相同官方連結對應多筆 CSDI 要素（{ids}）"
    return None, "missing", "暫未找到可匹配的 CSDI 線形"


def line_geometry(geometry):
    if geometry["type"] == "LineString":
        lines = [geometry["coordinates"]]
    elif geometry["type"] == "MultiLineString":
        lines = geometry["coordinates"]
    else:
        raise ValueError(f"Unexpected geometry type: {geometry['type']}")
    rounded_lines = []
    for line in lines:
        rounded = []
        for lon, lat, *_ in line:
            point = [round(lon, 6), round(lat, 6)]
            if not rounded or point != rounded[-1]:
                rounded.append(point)
        if len(rounded) < 2:
            raise ValueError("A CSDI line component has fewer than two distinct points")
        rounded_lines.append(rounded)
    return {"type": "MultiLineString", "coordinates": rounded_lines}


def route_record(route_id, official_url, feature):
    props = feature["properties"] if feature else {}
    series = props.get("TRAIL_NAME_TC")
    section = int(props.get("SECTION_NO") or 0) or None
    name = f"{series} 第{section}段" if section else series
    metres = props.get("MEASURE_LEN")
    return {
        "route_id": route_id,
        "name": name or route_id,
        "name_en": props.get("TRAIL_NAME_EN"),
        "section": section,
        "series": series if section else None,
        "region": props.get("REGION_TC"),
        "category": props.get("TYPE_TC"),
        "difficulty": props.get("DIFFICULTY_TC"),
        "distance_km": float(metres) / 1000 if metres else None,
        "start": props.get("STARTpt_TC"),
        "end": props.get("FINISHpt_TC"),
        "official_url": official_url,
        "has_geometry": bool(feature and feature.get("geometry")),
    }


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n",
                    encoding="utf-8")


def build(workbook, csdi_path, metadata_path, catalogue_date):
    features = json.loads(csdi_path.read_text(encoding="utf-8"))["features"]
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if len(features) != metadata["count"]:
        raise ValueError("The CSDI download and its metadata disagree on the feature count")
    by_link, by_id = feature_index(features)
    source = {**PROVIDER, "retrieved_at": metadata["retrieved_at"]}
    routes, lines, matches = [], [], []
    used_ids = set()
    for route_id, official_url in workbook_routes(workbook):
        candidate, status, note = match_route(route_id, official_url, by_link, by_id)
        csdi_id = candidate["properties"]["TRAIL_ID"] if candidate else None
        if csdi_id in used_ids:
            raise ValueError(f"CSDI feature {csdi_id} matched multiple catalogue routes")
        record = route_record(route_id, official_url, candidate)
        routes.append(record)
        if csdi_id:
            used_ids.add(csdi_id)
        if record["has_geometry"]:
            lines.append({
                "type": "Feature", "id": route_id,
                "properties": {"route_id": route_id, "csdi_id": csdi_id, "name": record["name"]},
                "geometry": line_geometry(candidate["geometry"]),
            })
        elif candidate:
            note += "，CSDI 要素暫無線形"
        matches.append({"route_id": route_id, "csdi_id": csdi_id, "status": status,
                        "has_geometry": str(record["has_geometry"]).lower(), "review_note": note})

    write_json(DIST / "data" / "catalogue.json", {
        "snapshot_date": str(catalogue_date), "route_count": len(routes),
        "mapped_count": len(lines), "source": source, "routes": routes,
    })
    write_json(DIST / "trails.geojson", {"type": "FeatureCollection", "source": source, "features": lines})
    with (ROOT / "data" / "route_matches.csv").open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=list(matches[0]))
        writer.writeheader()
        writer.writerows(matches)
    print(f"Catalogue: {len(routes)} routes; mapped: {len(lines)}; manually matched: "
          f"{sum(match['status'] == 'reviewed' for match in matches)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workbook", type=Path, default=RAW / "HK_AFCD_Enjoy_Hiking_Routes_150.xlsx")
    parser.add_argument("--csdi", type=Path, default=RAW / "csdi_hiking_trails.geojson")
    parser.add_argument("--csdi-metadata", type=Path, default=RAW / "csdi_source.json")
    parser.add_argument("--catalogue-date", type=date.fromisoformat, default=date(2026, 12, 19))
    args = parser.parse_args()
    build(args.workbook, args.csdi, args.csdi_metadata, args.catalogue_date)
