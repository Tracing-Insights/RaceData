#!/usr/bin/env python3
"""
Smoke test for the SQLite converter.
This script verifies the converter can create a valid database with proper relationships.
"""
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path


def run_converter_test():
    """Test the converter by creating a database and verifying its structure."""
    print("=" * 60)
    print("SQLite Converter Smoke Test")
    print("=" * 60)

    with tempfile.TemporaryDirectory() as tmpdir:
        output_db = Path(tmpdir) / "test.sqlite"

        print("\n1. Running converter...")
        result = subprocess.run(
            [
                sys.executable,
                "convert_to_sqlite.py",
                "--output",
                str(output_db),
                "--no-verify",
            ],
            capture_output=True,
            text=True,
        )

        if result.returncode != 0:
            print(f"✗ Converter failed with exit code {result.returncode}")
            print("STDOUT:", result.stdout)
            print("STDERR:", result.stderr)
            return False

        print("✓ Converter completed successfully")

        print("\n2. Verifying database...")
        conn = sqlite3.connect(output_db)
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """
        )
        tables = [row[0] for row in cursor.fetchall()]

        expected_tables = [
            "circuits",
            "constructor_results",
            "constructor_standings",
            "constructors",
            "driver_standings",
            "drivers",
            "fatal_accidents_drivers",
            "fatal_accidents_marshalls",
            "lap_times",
            "pit_stops",
            "qualifying",
            "races",
            "red_flags",
            "results",
            "safety_cars",
            "seasons",
            "sprint_results",
            "status",
        ]

        missing_tables = set(expected_tables) - set(tables)
        if missing_tables:
            print(f"✗ Missing tables: {missing_tables}")
            return False

        print(f"✓ All {len(tables)} expected tables exist")

        print("\n3. Checking foreign key integrity...")
        cursor.execute("PRAGMA foreign_key_check")
        violations = cursor.fetchall()
        if violations:
            print(f"✗ Foreign key violations found: {violations}")
            return False

        print("✓ No foreign key violations")

        print("\n4. Checking indexes...")
        cursor.execute(
            """
            SELECT COUNT(*) FROM sqlite_master 
            WHERE type='index' AND name NOT LIKE 'sqlite_%'
        """
        )
        index_count = cursor.fetchone()[0]

        if index_count < 15:
            print(f"✗ Expected at least 15 indexes, found {index_count}")
            return False

        print(f"✓ {index_count} indexes created")

        print("\n5. Testing queries...")
        cursor.execute("SELECT COUNT(*) FROM results")
        results_count = cursor.fetchone()[0]
        if results_count == 0:
            print("✗ Results table is empty")
            return False

        print(f"✓ Results table has {results_count:,} rows")

        cursor.execute(
            """
            SELECT COUNT(*) 
            FROM results r 
            JOIN drivers d ON r.driverId = d.driverId
            JOIN races ra ON r.raceId = ra.raceId
            WHERE r.position = 1
        """
        )
        wins_count = cursor.fetchone()[0]
        if wins_count == 0:
            print("✗ No race wins found")
            return False

        print(f"✓ Found {wins_count:,} race wins with proper joins")

        print("\n6. Testing analytical query...")
        cursor.execute(
            """
            SELECT 
                d.surname,
                COUNT(*) as wins
            FROM results r
            JOIN drivers d ON r.driverId = d.driverId
            WHERE r.position = 1
            GROUP BY d.driverId
            ORDER BY wins DESC
            LIMIT 5
        """
        )
        top_winners = cursor.fetchall()
        if not top_winners:
            print("✗ Analytical query returned no results")
            return False

        print("✓ Top 5 winners:")
        for surname, wins in top_winners:
            print(f"  - {surname}: {wins} wins")

        conn.close()

        print("\n" + "=" * 60)
        print("✓ All tests passed!")
        print("=" * 60)
        return True


if __name__ == "__main__":
    try:
        success = run_converter_test()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n✗ Test failed with exception: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
