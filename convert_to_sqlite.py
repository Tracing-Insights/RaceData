#!/usr/bin/env python3
import argparse
import csv
import json
import sqlite3
import sys
from pathlib import Path
from typing import Dict, List, Any

CHUNK_SIZE = 10000


def parse_null(value: str) -> Any:
    """Convert CSV null representation (\\N) to Python None."""
    return None if value == "\\N" or value == "" else value


def read_csv_chunked(filepath: Path, chunk_size: int = CHUNK_SIZE):
    """Read CSV file in chunks for memory efficiency."""
    with open(filepath, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        chunk = []
        for row in reader:
            chunk.append(row)
            if len(chunk) >= chunk_size:
                yield chunk
                chunk = []
        if chunk:
            yield chunk


def load_table(
    conn: sqlite3.Connection, table_name: str, csv_path: Path, columns: List[str]
) -> int:
    """Load CSV data into a SQLite table with chunked processing."""
    cursor = conn.cursor()
    total_rows = 0

    placeholders = ",".join(["?"] * len(columns))
    quoted_columns = ",".join([f'"{col}"' for col in columns])
    insert_sql = f"INSERT INTO {table_name} ({quoted_columns}) VALUES ({placeholders})"

    print(f"Loading {table_name}...", end=" ", flush=True)

    for chunk in read_csv_chunked(csv_path):
        rows = []
        for row in chunk:
            values = [parse_null(row.get(col, "")) for col in columns]
            rows.append(values)

        cursor.executemany(insert_sql, rows)
        total_rows += len(rows)

    conn.commit()
    print(f"✓ {total_rows:,} rows")
    return total_rows


def create_schema(conn: sqlite3.Connection, schema_path: Path) -> None:
    """Execute the schema DDL to create all tables and indexes."""
    print("Creating schema...", end=" ", flush=True)
    with open(schema_path, "r") as f:
        schema_sql = f.read()
    conn.executescript(schema_sql)
    conn.commit()
    print("✓")


def drop_tables(conn: sqlite3.Connection) -> None:
    """Drop all existing tables."""
    print("Dropping existing tables...", end=" ", flush=True)
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT name FROM sqlite_master 
        WHERE type='table' AND name NOT LIKE 'sqlite_%'
    """
    )
    tables = [row[0] for row in cursor.fetchall()]

    for table in tables:
        cursor.execute(f"DROP TABLE IF EXISTS {table}")

    conn.commit()
    print(f"✓ ({len(tables)} tables)")


def verify_row_counts(conn: sqlite3.Connection) -> Dict[str, int]:
    """Verify and return row counts for all tables."""
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT name FROM sqlite_master 
        WHERE type='table' AND name NOT LIKE 'sqlite_%'
        ORDER BY name
    """
    )
    tables = [row[0] for row in cursor.fetchall()]

    print("\n=== Row Counts ===")
    counts = {}
    for table in tables:
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        count = cursor.fetchone()[0]
        counts[table] = count
        print(f"  {table:30s} {count:>10,}")

    return counts


def check_orphans(conn: sqlite3.Connection) -> bool:
    """Check for orphaned foreign key relationships."""
    cursor = conn.cursor()

    print("\n=== Orphan Checks ===")
    has_orphans = False

    checks = [
        ("results", "raceId", "races", "raceId"),
        ("results", "driverId", "drivers", "driverId"),
        ("results", "constructorId", "constructors", "constructorId"),
        ("results", "statusId", "status", "statusId"),
        ("races", "circuitId", "circuits", "circuitId"),
        ("lap_times", "raceId", "races", "raceId"),
        ("lap_times", "driverId", "drivers", "driverId"),
        ("pit_stops", "raceId", "races", "raceId"),
        ("pit_stops", "driverId", "drivers", "driverId"),
        ("qualifying", "raceId", "races", "raceId"),
        ("qualifying", "driverId", "drivers", "driverId"),
        ("qualifying", "constructorId", "constructors", "constructorId"),
        ("driver_standings", "raceId", "races", "raceId"),
        ("driver_standings", "driverId", "drivers", "driverId"),
        ("constructor_standings", "raceId", "races", "raceId"),
        ("constructor_standings", "constructorId", "constructors", "constructorId"),
        ("constructor_results", "raceId", "races", "raceId"),
        ("constructor_results", "constructorId", "constructors", "constructorId"),
        ("sprint_results", "raceId", "races", "raceId"),
        ("sprint_results", "driverId", "drivers", "driverId"),
        ("sprint_results", "constructorId", "constructors", "constructorId"),
        ("sprint_results", "statusId", "status", "statusId"),
    ]

    for child_table, child_col, parent_table, parent_col in checks:
        cursor.execute(
            f"""
            SELECT COUNT(DISTINCT c.{child_col})
            FROM {child_table} c
            LEFT JOIN {parent_table} p ON c.{child_col} = p.{parent_col}
            WHERE p.{parent_col} IS NULL
        """
        )
        orphan_count = cursor.fetchone()[0]

        status = "✓" if orphan_count == 0 else "✗"
        print(
            f"  {status} {child_table}.{child_col} -> {parent_table}.{parent_col}: {orphan_count} orphans"
        )

        if orphan_count > 0:
            has_orphans = True

    return has_orphans


def run_verification_query(conn: sqlite3.Connection) -> None:
    """Run a complex analytical query to verify schema correctness."""
    print("\n=== Verification Query ===")
    print("Max Verstappen wins from grid position P3:\n")

    cursor = conn.cursor()

    query = """
        SELECT 
            r.year,
            r.name as race_name,
            res.grid as starting_position,
            res.position as finish_position,
            c.name as team
        FROM results res
        JOIN races r ON res.raceId = r.raceId
        JOIN drivers d ON res.driverId = d.driverId
        JOIN constructors c ON res.constructorId = c.constructorId
        WHERE d.surname = 'Verstappen'
          AND d.forename = 'Max'
          AND res.grid = 3
          AND res.position = 1
        ORDER BY r.year, r.round
    """

    cursor.execute(query)
    results = cursor.fetchall()

    if results:
        print(f"  Year  | Race                          | Grid | Finish | Team")
        print(f"  {'-'*6}|{'-'*31}|{'-'*6}|{'-'*8}|{'-'*20}")
        for year, race, grid, finish, team in results:
            print(f"  {year:<6}| {race:<30}| P{grid:<4}| P{finish:<6}| {team}")
        print(f"\n  Total: {len(results)} win(s) from grid P3")
    else:
        print("  No wins from grid position P3 found.")


def main():
    parser = argparse.ArgumentParser(
        description="Convert Formula 1 CSV data to normalized SQLite database"
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data"),
        help="Input directory containing CSV files (default: data/)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/f1.sqlite"),
        help="Output SQLite database path (default: data/f1.sqlite)",
    )
    parser.add_argument(
        "--schema",
        type=Path,
        default=Path("sql/schema.sql"),
        help="Schema DDL file path (default: sql/schema.sql)",
    )
    parser.add_argument(
        "--no-verify",
        action="store_true",
        help="Skip verification checks",
    )

    args = parser.parse_args()

    if not args.input.is_dir():
        print(f"Error: Input directory does not exist: {args.input}", file=sys.stderr)
        sys.exit(1)

    if not args.schema.is_file():
        print(f"Error: Schema file does not exist: {args.schema}", file=sys.stderr)
        sys.exit(1)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        print(f"Removing existing database: {args.output}")
        args.output.unlink()

    print(f"\n{'='*60}")
    print(f"Formula 1 SQLite Converter")
    print(f"{'='*60}")
    print(f"Input:  {args.input}")
    print(f"Output: {args.output}")
    print(f"Schema: {args.schema}")
    print(f"{'='*60}\n")

    conn = sqlite3.connect(args.output)

    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")

        create_schema(conn, args.schema)

        table_definitions = [
            ("seasons", ["year", "url"]),
            ("circuits", ["circuitId", "circuitRef", "name", "location", "country", "lat", "lng", "alt", "url"]),
            ("constructors", ["constructorId", "constructorRef", "name", "nationality", "url"]),
            ("drivers", ["driverId", "driverRef", "number", "code", "forename", "surname", "dob", "nationality", "url"]),
            ("status", ["statusId", "status"]),
            (
                "races",
                [
                    "raceId", "year", "round", "circuitId", "name", "date", "time", "url",
                    "fp1_date", "fp1_time", "fp2_date", "fp2_time",
                    "fp3_date", "fp3_time", "quali_date", "quali_time",
                    "sprint_date", "sprint_time",
                ],
            ),
            (
                "results",
                [
                    "resultId", "raceId", "driverId", "constructorId", "number",
                    "grid", "position", "positionText", "positionOrder",
                    "points", "laps", "time", "milliseconds", "fastestLap",
                    "rank", "fastestLapTime", "fastestLapSpeed", "statusId",
                ],
            ),
            (
                "sprint_results",
                [
                    "resultId", "raceId", "driverId", "constructorId", "number",
                    "grid", "position", "positionText", "positionOrder",
                    "points", "laps", "time", "milliseconds", "fastestLap",
                    "fastestLapTime", "statusId", "rank",
                ],
            ),
            (
                "qualifying",
                ["qualifyId", "raceId", "driverId", "constructorId", "number", "position", "q1", "q2", "q3"],
            ),
            ("lap_times", ["raceId", "driverId", "lap", "position", "time", "milliseconds"]),
            ("pit_stops", ["raceId", "driverId", "stop", "lap", "time", "duration", "milliseconds"]),
            ("driver_standings", ["driverStandingsId", "raceId", "driverId", "points", "position", "positionText", "wins"]),
            ("constructor_standings", ["constructorStandingsId", "raceId", "constructorId", "points", "position", "positionText", "wins"]),
            ("constructor_results", ["constructorResultsId", "raceId", "constructorId", "points", "status"]),
            ("red_flags", ["Race", "Lap", "Resumed", "Incident", "Excluded"]),
            ("safety_cars", ["Race", "Cause", "Deployed", "Retreated", "FullLaps"]),
            ("fatal_accidents_drivers", ["Driver", "Age", "Date Of Accident", "Event", "Car", "Session"]),
            ("fatal_accidents_marshalls", ["Name", "Age", "Date Of Accident", "Event"]),
        ]

        print("=== Loading Data ===")
        for table_name, columns in table_definitions:
            csv_path = args.input / f"{table_name}.csv"
            if csv_path.exists():
                load_table(conn, table_name, csv_path, columns)
            else:
                print(f"Warning: {csv_path} not found, skipping...")

        if not args.no_verify:
            verify_row_counts(conn)

            has_orphans = check_orphans(conn)
            if has_orphans:
                print("\n⚠ WARNING: Orphaned records detected!")
                print(
                    "This may indicate data quality issues or missing reference records."
                )

            run_verification_query(conn)

        print(f"\n{'='*60}")
        print(f"✓ Database created successfully: {args.output}")
        print(f"{'='*60}\n")

    except Exception as e:
        print(f"\n✗ Error: {e}", file=sys.stderr)
        import traceback

        traceback.print_exc()
        sys.exit(1)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
