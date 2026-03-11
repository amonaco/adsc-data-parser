# ADS-C/ADS-B Parser Repository

This repository houses a small parser for ADS-C/ADS-B decoded text files
and support infrastructure for database migrations and testing.

ADS-C (Contract) and ADS-B (Broadcast) are satellite-based surveillance
systems that improve upon traditional radar.  ADS-B continuously broadcasts
an aircraft's position to any listener (air traffic control, other
aircraft) and is used in high-traffic domestic airspace.  ADS-C operates
via a contractual agreement with a specific ATC facility, primarily over
low-traffic, remote or oceanic regions using satellite communications.

The parser operates on a human-readable decoded dump of ADS-C messages.
Each message includes FANS tags (07 basic report, 13 predicted route,
etc.), and the script extracts key fields into a relational database.  

The data directory contains a sample dataset collected by the OpenSky
Network (July 2023 onwards) with ADS-C messages; see the dataset
references below for details.

## Layout

(Use the sample data under `data/adsc`; the README there has been
consolidated into this file.)

```
parse.py           # main script
models.py               # SQLAlchemy models for schema
requirements.txt        # Python dependencies
migrations/             # Alembic migration environment
    alembic.ini
    env.py
    versions/
        0001_initial.py
data/                   # sample/real data files
    adsc/               # ADS-C dataset
        adsc_decoded.txt
        adsc.sqlite      # example generated database
        README.md        # data-specific documentation
        LICENSE
tests/                  # unit tests (pytest)
    test_parse.py
```

## Getting started

1. Create a virtual environment and install dependencies:

    ```bash
    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
    ```

2. Run the parser on the provided sample or your own file:

    ```bash
    python3 parse.py data/adsc/adsc_decoded.txt data/adsc/adsc.sqlite
    ```

3. (Optional) use PostgreSQL as the target by passing a connection URL
   instead of a file path. See `data/adsc/README.md` for examples.

4. To initialise a fresh database via migrations:

    ```bash
    # if using PostgreSQL on localhost with user postgres and password foo
    export ALEMBIC_URL="postgresql://postgres:foo@localhost/users"
    alembic -c migrations/alembic.ini upgrade head
    ```

   (you can also edit the `sqlalchemy.url` line in `migrations/alembic.ini`
   directly instead of exporting the environment variable.)

5. Run the unit tests:

    ```bash
    pytest
    ```

## Migrations

SQLAlchemy models are defined in `models.py`.  Alembic is configured to
use `Base.metadata` so you can autogenerate additional migrations if the
schema evolves:

```bash
alembic -c migrations/alembic.ini revision --autogenerate -m "add new field"
``` 

The initial migration (`0001_initial.py`) creates the five tables used
by the parser.

## Testing

Simple pytest tests exercise `parse_file()` on a synthetic message
containing tags 07, 13 and 16 and verify that the resulting SQLite
rows carry the expected values.  The gzip-handling path is also
covered.

## License

This project is released under the MIT License.  See `LICENSE` for the
full text.
