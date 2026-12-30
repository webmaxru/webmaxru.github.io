#!/usr/bin/env python3
"""Universal session converter: JSON <-> CSV / GeoJSON / iCal. Stdlib only.

Canonical record: id, title, event, city, country, lat, lon, date, url, type
Input may be: data/sessions.json ({"sessions":[...]} or a bare list),
a Sessionize-style JSON export (flexible field names are mapped), or CSV
with any of those headers. Output format is chosen by --to or file suffix.

Examples:
  python3 tools/sessionize-export.py data/sessions.json --to csv  -o sessions.csv
  python3 tools/sessionize-export.py data/sessions.json --to geojson -o sessions.geojson
  python3 tools/sessionize-export.py data/sessions.json --to ical -o sessions.ics
  python3 tools/sessionize-export.py sessions.csv --to json -o data/sessions.json
  python3 tools/sessionize-export.py sessionize-export.json --to json -o data/sessions.json
"""
import argparse, csv, io, json, sys
from datetime import datetime, timezone
from pathlib import Path

FIELDS = ["id", "title", "event", "city", "country", "lat", "lon", "date", "url", "type"]
ALIASES = {  # Sessionize / spreadsheet variants -> canonical
    "sessiontitle": "title", "name": "title", "session": "title",
    "eventname": "event", "conference": "event", "venue": "event",
    "location": "city", "town": "city", "latitude": "lat", "longitude": "lon",
    "lng": "lon", "startdate": "date", "starts_at": "date", "startsAt": "date",
    "sessionurl": "url", "link": "url", "format": "type", "sessiontype": "type",
}

def norm(rec, i):
    out = {f: "" for f in FIELDS}
    for k, v in rec.items():
        key = ALIASES.get(k, ALIASES.get(str(k).lower().replace(" ", ""), k))
        if key in out and v is not None:
            out[key] = v
    out["id"] = str(out["id"] or f"session-{i + 1}")
    out["date"] = str(out["date"])[:10]
    for f in ("lat", "lon"):
        try: out[f] = float(out[f]) if out[f] != "" else None
        except (TypeError, ValueError): out[f] = None
    out["type"] = str(out["type"] or "talk").lower()
    return out

def read(path):
    text = Path(path).read_text(encoding="utf-8-sig")
    if Path(path).suffix.lower() == ".csv":
        return [norm(r, i) for i, r in enumerate(csv.DictReader(io.StringIO(text)))]
    data = json.loads(text)
    rows = data["sessions"] if isinstance(data, dict) else data
    return [norm(r, i) for i, r in enumerate(rows)]

def to_json(rows):
    return json.dumps({"sessions": rows}, indent=2, ensure_ascii=False) + "\n"

def to_csv(rows):
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=FIELDS)
    w.writeheader(); w.writerows(rows); return buf.getvalue()

def to_geojson(rows):
    feats = [{"type": "Feature",
              "geometry": ({"type": "Point", "coordinates": [r["lon"], r["lat"]]}
                           if r["lat"] is not None and r["lon"] is not None else None),
              "properties": {k: r[k] for k in FIELDS if k not in ("lat", "lon")}}
             for r in rows]
    return json.dumps({"type": "FeatureCollection", "features": feats},
                      indent=2, ensure_ascii=False) + "\n"

def ical_escape(s):
    return str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

def to_ical(rows):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//salnikov.no//sessions//EN"]
    for r in rows:
        lines += ["BEGIN:VEVENT", f"UID:{r['id']}@salnikov.no", f"DTSTAMP:{stamp}"]
        if r["date"]:
            lines.append(f"DTSTART;VALUE=DATE:{r['date'].replace('-', '')}")
        lines += [f"SUMMARY:{ical_escape(r['title'])}",
                  f"LOCATION:{ical_escape(', '.join(x for x in [r['event'], r['city'], r['country']] if x))}"]
        if r["url"]: lines.append(f"URL:{r['url']}")
        if r["lat"] is not None and r["lon"] is not None:
            lines.append(f"GEO:{r['lat']};{r['lon']}")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"

WRITERS = {"json": to_json, "csv": to_csv, "geojson": to_geojson, "ical": to_ical, "ics": to_ical}

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input"); ap.add_argument("--to", choices=sorted(WRITERS))
    ap.add_argument("-o", "--output", help="default: stdout")
    a = ap.parse_args()
    fmt = a.to or (Path(a.output).suffix.lstrip(".").lower() if a.output else "json")
    if fmt not in WRITERS: sys.exit(f"unknown format: {fmt}")
    out = WRITERS[fmt](read(a.input))
    if a.output: Path(a.output).write_text(out, encoding="utf-8", newline="")
    else: sys.stdout.write(out)

if __name__ == "__main__":
    main()
