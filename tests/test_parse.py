import os
import sqlite3
import tempfile

import pytest

from parse import create_schema, parse_file

SAMPLE = """Registration: A1    ICAO ID: 000000    ATSU Adress: TEST
Channel Frequency: 123
/XYZ
Tag 07 Basic report: ...
    Latitude: 10.0
    Longitude: 20.0
    Altitude: 30000.0 ft
    Timestamp: 2023-01-01 00:00:00.000
    Position accuracy: <0.05 nm
    NAV redundancy: OK
    TCAS: OK
Tag 13 Predicted Route: ...
  Next waypoint:
    Lat: 11.0
    Lon: 21.0
    Alt: 30000.0 ft
    ETA: 2023-01-01 01:00:00.000
  Next+1 waypoint:
    Lat: 12.0
    Lon: 22.0
    Alt: 30000.0 ft
    ETA: 2023-01-01 02:00:00.000
Tag 16 Meteorological data: 553D3E28
    Wind speed: 85.0 kt
    True wind direction: 343.828125 deg
    Temperature: -59.0 C
CRC: ABCD

"""


def make_db_and_parse(sample_text):
    # helper to create a temporary sqlite db and parse
    txt = tempfile.NamedTemporaryFile(mode="w+", delete=False)
    txt.write(sample_text)
    txt.flush()
    txt.close()
    db = tempfile.NamedTemporaryFile(suffix=".db")
    conn = sqlite3.connect(db.name)
    create_schema(conn)
    parse_file(txt.name, conn)
    return conn, txt.name


def test_basic_report_and_route():
    conn, fname = make_db_and_parse(SAMPLE)
    cur = conn.cursor()
    cur.execute("SELECT latitude,longitude,altitude,timestamp FROM basic_reports")
    row = cur.fetchone()
    assert row == (10.0, 20.0, 30000.0, "2023-01-01 00:00:00.000")
    cur.execute(
        "SELECT next_lat,next_lon,next_alt,next_eta FROM predicted_route"
    )
    row = cur.fetchone()
    assert row == (11.0, 21.0, 30000.0, "2023-01-01 01:00:00.000")
    conn.close()
    os.unlink(fname)


def test_meteorological_fields():
    conn, fname = make_db_and_parse(SAMPLE)
    cur = conn.cursor()
    cur.execute("SELECT wind_speed,true_wind_direction,temperature FROM meteorological")
    row = cur.fetchone()
    assert row == (85.0, 343.828125, -59.0)
    conn.close()
    os.unlink(fname)


def test_gzip_input(tmp_path):
    # compress sample and ensure parser accepts gzip
    gzpath = tmp_path / "sample.txt.gz"
    import gzip

    with gzip.open(str(gzpath), "wt", encoding="utf-8") as f:
        f.write(SAMPLE)
    db = tmp_path / "out.db"
    conn = sqlite3.connect(str(db))
    create_schema(conn)
    parse_file(str(gzpath), conn)
    cur = conn.cursor()
    cur.execute("SELECT count(*) FROM messages")
    assert cur.fetchone()[0] == 1
    conn.close()
