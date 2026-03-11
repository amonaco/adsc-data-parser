#!/usr/bin/env python3
"""Parse ADS-C/ADS-B decoded text and load into SQLite or PostgresSQL.

ADS-C (Automatic Dependent Surveillance  Contract) and ADS-B (Broadcast)
are avionics protocols that allow an aircraft to transmit its position,
flight intent, and other status information via satellite or ground
networks.  The data can be decoded into a human-readable text form which
is the input for this script.

Usage:
    python3 parse.py <input.txt|input.txt.gz> <output.db> [--index]

    output may be a path to a SQLite file or a PostgreSQL connection
    string beginning with `postgres://`.

The script creates a small database with the following tables:

  * messages: one row per ADS-C message header
  * tags: every FANS tag found (07, 13, etc.) stored with raw JSON
  * basic_reports: extracted fields from Tag 07 (latitude, longitude,
    altitude, timestamp, position accuracy, etc.)
  * predicted_route: waypoints pulled from Tag 13 (next fix and
    next+1 fix)

The parser makes a best-effort attempt to understand the simple
indent-based structure in the decoded file.  Numeric conversions are
not enforced; all values are stored as text except the channel frequency
(which becomes an integer) and the most important coordinates.
"""

import argparse
import gzip
import logging
import os
import sqlite3
import re
import json
import sys
from urllib.parse import urlparse

# psycopg2 is only needed if the user requests PostgreSQL output
try:
    import psycopg2
except ImportError:
    psycopg2 = None


def _try_float(val):
    """Convert string to float, return None on failure."""
    if val is None:
        return None
    try:
        return float(val)
    except Exception:
        return None



def create_schema(conn):
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY,
        registration TEXT,
        icao_id TEXT,
        atsu_address TEXT,
        channel_freq INTEGER,
        raw TEXT,
        crc TEXT
    )""")
    cur.execute("""
    CREATE TABLE IF NOT EXISTS tags (
        id INTEGER PRIMARY KEY,
        message_id INTEGER,
        tag_number INTEGER,
        tag_name TEXT,
        raw_value TEXT,
        details_json TEXT,
        FOREIGN KEY(message_id) REFERENCES messages(id)
    )""")
    # table for broken-out fields from tag 07 Basic report
    cur.execute("""
    CREATE TABLE IF NOT EXISTS basic_reports (
        id INTEGER PRIMARY KEY,
        message_id INTEGER REFERENCES messages(id),
        latitude REAL,
        longitude REAL,
        altitude REAL,
        timestamp TEXT,
        position_accuracy TEXT,
        nav_redundancy TEXT,
        tcas TEXT,
        raw_details TEXT
    )""")
    # table for tag 13 predicted route
    cur.execute("""
    CREATE TABLE IF NOT EXISTS predicted_route (
        id INTEGER PRIMARY KEY,
        message_id INTEGER REFERENCES messages(id),
        next_lat REAL,
        next_lon REAL,
        next_alt REAL,
        next_eta TEXT,
        nextp1_lat REAL,
        nextp1_lon REAL,
        nextp1_alt REAL,
        raw_details TEXT
    )""")
    # table for tag 16 meteorological data
    cur.execute("""
    CREATE TABLE IF NOT EXISTS meteorological (
        id INTEGER PRIMARY KEY,
        message_id INTEGER REFERENCES messages(id),
        wind_speed REAL,
        true_wind_direction REAL,
        temperature REAL,
        raw_details TEXT
    )""")
    conn.commit()


def _maybe_open(path):
    """Return a file-like object, handling gzipped input transparently."""
    if path.endswith('.gz'):
        return gzip.open(path, 'rt', encoding='utf-8', errors='ignore')
    return open(path, 'r', encoding='utf-8', errors='ignore')


def create_indexes(conn):
    cur = conn.cursor()
    cur.execute("CREATE INDEX IF NOT EXISTS idx_messages_registration ON messages(registration);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_basic_ts ON basic_reports(timestamp);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_pred_eta ON predicted_route(next_eta);")
    conn.commit()


def parse_file(path, conn):
    # read all lines and split into message blocks separated by blank lines
    with _maybe_open(path) as f:
        lines = [line.rstrip("\n") for line in f]

    messages = []
    current = []
    for line in lines:
        if line.strip() == "" and current:
            messages.append(current)
            current = []
        else:
            current.append(line)
    if current:
        messages.append(current)

    cur = conn.cursor()
    tag_re = re.compile(r"Tag\s+(\d+)\s+([^:]+):\s*(.*)")

    msg_count = 0
    tag_count = 0

    for msg in messages:
        msg_count += 1
        header = {}
        tags = []
        raw_lines = []
        i = 0
        while i < len(msg):
            line = msg[i]
            raw_lines.append(line)
            if line.startswith("Registration:"):
                m = re.match(r"Registration:\s*(\S+)\s+ICAO ID:\s*(\S+)\s+ATSU Adress:\s*(.+)", line)
                if m:
                    header["registration"] = m.group(1)
                    header["icao_id"] = m.group(2)
                    header["atsu_address"] = m.group(3)
            elif line.startswith("Channel Frequency:"):
                try:
                    header["channel_freq"] = int(line.split(":", 1)[1].strip())
                except ValueError:
                    header["channel_freq"] = None
            elif tag_re.match(line):
                tag_count += 1
                m = tag_re.match(line)
                tagnum = int(m.group(1))
                tagname = m.group(2).strip()
                rawval = m.group(3).strip()
                # gather indented detail lines (any leading spaces)
                details = {}
                j = i + 1
                current_section = None
                while j < len(msg) and msg[j].startswith(' '):
                    line2 = msg[j]
                    stripped = line2.strip()
                    indent = len(line2) - len(line2.lstrip(' '))
                    if stripped.endswith(":"):
                        current_section = stripped[:-1]
                        details[current_section] = {}
                    else:
                        parts = stripped.split(":", 1)
                        if len(parts) == 2:
                            key = parts[0].strip()
                            val = parts[1].strip()
                            if current_section and indent > 2:
                                details[current_section][key] = val
                            else:
                                details[key] = val
                    j += 1
                tags.append((tagnum, tagname, rawval, details))
            elif line.startswith("CRC:"):
                header["crc"] = line.split(":", 1)[1].strip()
            i += 1
        # insert msg
        cur.execute(
            "INSERT INTO messages (registration,icao_id,atsu_address,channel_freq,raw,crc) VALUES (?,?,?,?,?,?)",
            (
                header.get("registration"),
                header.get("icao_id"),
                header.get("atsu_address"),
                header.get("channel_freq"),
                "\n".join(raw_lines),
                header.get("crc"),
            ),
        )
        msg_id = cur.lastrowid
        for tagnum, tagname, rawval, details in tags:
            cur.execute(
                "INSERT INTO tags (message_id, tag_number, tag_name, raw_value, details_json) VALUES (?,?,?,?,?)",
                (msg_id, tagnum, tagname, rawval, json.dumps(details) if details else None),
            )
            # if this is a tag 07 Basic report, insert broken-out fields
            if tagnum == 7:
                lat = _try_float(details.get('Latitude')) if details else None
                lon = _try_float(details.get('Longitude')) if details else None
                alt = None
                ts = None
                pa = None
                nav = None
                tcas = None
                if details:
                    alt = _try_float(details.get('Altitude').split()[0]) if details.get('Altitude') else None
                    ts = details.get('Timestamp')
                    pa = details.get('Position accuracy')
                    nav = details.get('NAV redundancy')
                    tcas = details.get('TCAS')
                cur.execute(
                    "INSERT INTO basic_reports (message_id, latitude, longitude, altitude, timestamp, position_accuracy, nav_redundancy, tcas, raw_details) VALUES (?,?,?,?,?,?,?,?,?)",
                    (msg_id, lat, lon, alt, ts, pa, nav, tcas, json.dumps(details) if details else None),
                )
            # if this is a tag 13 Predicted Route, store next waypoints
            if tagnum == 13 and details:
                nxt_lat = nxt_lon = nxt_alt = nxt_eta = None
                nxtp1_lat = nxtp1_lon = nxtp1_alt = None
                if 'Next waypoint' in details and isinstance(details['Next waypoint'], dict):
                    wp = details['Next waypoint']
                    nxt_lat = _try_float(wp.get('Lat'))
                    nxt_lon = _try_float(wp.get('Lon'))
                    nxt_alt = _try_float(wp.get('Alt').split()[0]) if wp.get('Alt') else None
                    nxt_eta = wp.get('ETA')
                if 'Next+1 waypoint' in details and isinstance(details['Next+1 waypoint'], dict):
                    wp2 = details['Next+1 waypoint']
                    nxtp1_lat = _try_float(wp2.get('Lat'))
                    nxtp1_lon = _try_float(wp2.get('Lon'))
                    nxtp1_alt = _try_float(wp2.get('Alt').split()[0]) if wp2.get('Alt') else None
                cur.execute(
                    "INSERT INTO predicted_route (message_id, next_lat, next_lon, next_alt, next_eta, nextp1_lat, nextp1_lon, nextp1_alt, raw_details) VALUES (?,?,?,?,?,?,?,?,?)",
                    (msg_id, nxt_lat, nxt_lon, nxt_alt, nxt_eta, nxtp1_lat, nxtp1_lon, nxtp1_alt, json.dumps(details)),
                )
            # meteorological data (tag 16) lives independent of tag13
            if tagnum == 16 and details:
                ws = _try_float(details.get('Wind speed').split()[0]) if details.get('Wind speed') else None
                wd = _try_float(details.get('True wind direction').split()[0]) if details.get('True wind direction') else None
                temp = _try_float(details.get('Temperature').split()[0]) if details.get('Temperature') else None
                cur.execute(
                    "INSERT INTO meteorological (message_id, wind_speed, true_wind_direction, temperature, raw_details) VALUES (?,?,?,?,?)",
                    (msg_id, ws, wd, temp, json.dumps(details)),
                )
    conn.commit()
    logging.info("parsed %d messages and %d tags", msg_count, tag_count)
    return msg_count, tag_count


def main():
    parser = argparse.ArgumentParser(description="Load ADS-C decoded text into SQLite")
    parser.add_argument("input", help="decoded ADS-C text file (plain or .gz)")
    parser.add_argument("output", help="output SQLite database file")
    parser.add_argument("--index", action="store_true", help="create simple indexes after import")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    logging.info("starting parse")

    # decide on backend by inspecting output string
    out = args.output
    if out.startswith("postgres://") or out.startswith("postgresql://"):
        if psycopg2 is None:
            logging.error("psycopg2 not installed; cannot use PostgreSQL output")
            sys.exit(1)
        conn = psycopg2.connect(out)
    else:
        conn = sqlite3.connect(out)
    create_schema(conn)
    msgs, tags = parse_file(args.input, conn)
    if args.index:
        create_indexes(conn)
        logging.info("indexes created")
    conn.commit()
    conn.close()
    logging.info("finished, %d messages imported", msgs)


if __name__ == "__main__":
    main()
