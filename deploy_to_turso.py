#!/usr/bin/env python3
"""
Deploy Formula 1 SQLite database to Turso (libSQL).

This script:
1. Verifies Turso CLI is installed
2. Authenticates using TURSO_API_TOKEN
3. Creates the target database if it doesn't exist
4. Dumps and uploads the SQLite database to Turso
5. Validates the deployment with test queries

Required Environment Variables:
    TURSO_API_TOKEN: API token for Turso authentication
    TURSO_DB_NAME: Name of the target Turso database

Optional Environment Variables:
    TURSO_ORG: Turso organization name (if not using personal account)
"""

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def check_turso_cli() -> bool:
    """
    Check if Turso CLI is available.

    Returns:
        True if Turso CLI is installed, False otherwise
    """
    print(f"\n{'=' * 60}")
    print("Checking Turso CLI availability")
    print(f"{'=' * 60}")

    try:
        result = subprocess.run(
            ["turso", "--version"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            version = result.stdout.strip()
            print(f"✓ Turso CLI is installed: {version}")
            return True
        else:
            print("✗ Turso CLI command failed")
            return False
    except FileNotFoundError:
        print("✗ Turso CLI is not installed")
        print("\nPlease install Turso CLI:")
        print("  curl -sSfL https://get.tur.so/install.sh | bash")
        print("  Or visit: https://docs.turso.tech/cli/installation")
        return False
    except subprocess.TimeoutExpired:
        print("✗ Turso CLI check timed out")
        return False
    except Exception as e:
        print(f"✗ Error checking Turso CLI: {e}")
        return False


def authenticate_turso(api_token: str, dry_run: bool = False) -> bool:
    """
    Authenticate with Turso using API token.

    Args:
        api_token: Turso API token
        dry_run: If True, skip actual authentication

    Returns:
        True if authentication successful, False otherwise
    """
    print(f"\n{'=' * 60}")
    print("Authenticating with Turso")
    print(f"{'=' * 60}")

    if dry_run:
        print("  [DRY RUN] Skipping authentication")
        return True

    try:
        # Set the token in the environment for turso CLI
        env = os.environ.copy()
        env["TURSO_API_TOKEN"] = api_token

        # Verify authentication by listing databases
        result = subprocess.run(
            ["turso", "db", "list"],
            capture_output=True,
            text=True,
            env=env,
            timeout=30,
        )

        if result.returncode == 0:
            print("✓ Successfully authenticated with Turso")
            return True
        else:
            print(f"✗ Authentication failed: {result.stderr.strip()}")
            return False

    except subprocess.TimeoutExpired:
        print("✗ Authentication timed out")
        return False
    except Exception as e:
        print(f"✗ Error during authentication: {e}")
        return False


def database_exists(db_name: str, api_token: str, org: str | None = None) -> bool:
    """
    Check if database exists in Turso.

    Args:
        db_name: Name of the database
        api_token: Turso API token
        org: Organization name (optional)

    Returns:
        True if database exists, False otherwise
    """
    try:
        env = os.environ.copy()
        env["TURSO_API_TOKEN"] = api_token

        cmd = ["turso", "db", "show", db_name]
        if org:
            cmd.extend(["--org", org])

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            env=env,
            timeout=30,
        )

        return result.returncode == 0

    except Exception:
        return False


def create_database(db_name: str, api_token: str, org: str | None = None, dry_run: bool = False) -> bool:
    """
    Create a new Turso database.

    Args:
        db_name: Name of the database to create
        api_token: Turso API token
        org: Organization name (optional)
        dry_run: If True, skip actual creation

    Returns:
        True if creation successful, False otherwise
    """
    print(f"\n{'=' * 60}")
    print(f"Creating database: {db_name}")
    print(f"{'=' * 60}")

    if dry_run:
        print("  [DRY RUN] Would create database")
        return True

    try:
        env = os.environ.copy()
        env["TURSO_API_TOKEN"] = api_token

        cmd = ["turso", "db", "create", db_name]
        if org:
            cmd.extend(["--org", org])

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            env=env,
            timeout=60,
        )

        if result.returncode == 0:
            print(f"✓ Database '{db_name}' created successfully")
            return True
        else:
            error_msg = result.stderr.strip()
            # Check if database already exists
            if "already exists" in error_msg.lower():
                print(f"  Database '{db_name}' already exists")
                return True
            print(f"✗ Failed to create database: {error_msg}")
            return False

    except subprocess.TimeoutExpired:
        print("✗ Database creation timed out")
        return False
    except Exception as e:
        print(f"✗ Error creating database: {e}")
        return False


def dump_sqlite_database(db_path: Path) -> str | None:
    """
    Create a SQL dump of the SQLite database.

    Args:
        db_path: Path to the SQLite database file

    Returns:
        SQL dump as string if successful, None otherwise
    """
    print(f"\n{'=' * 60}")
    print(f"Dumping SQLite database: {db_path}")
    print(f"{'=' * 60}")

    if not db_path.exists():
        print(f"✗ Database file not found: {db_path}")
        return None

    try:
        result = subprocess.run(
            ["sqlite3", str(db_path), ".dump"],
            capture_output=True,
            text=True,
            timeout=300,
        )

        if result.returncode == 0:
            dump_size = len(result.stdout) / 1024 / 1024
            print(f"✓ Database dump created ({dump_size:.2f} MB)")
            return result.stdout
        else:
            print(f"✗ Failed to dump database: {result.stderr.strip()}")
            return None

    except subprocess.TimeoutExpired:
        print("✗ Database dump timed out")
        return None
    except FileNotFoundError:
        print("✗ sqlite3 command not found")
        print("  Please install SQLite3")
        return None
    except Exception as e:
        print(f"✗ Error dumping database: {e}")
        return None


def upload_to_turso(db_name: str, sql_dump: str, api_token: str, org: str | None = None, dry_run: bool = False) -> bool:
    """
    Upload SQL dump to Turso database.

    Args:
        db_name: Name of the Turso database
        sql_dump: SQL dump content
        api_token: Turso API token
        org: Organization name (optional)
        dry_run: If True, skip actual upload

    Returns:
        True if upload successful, False otherwise
    """
    print(f"\n{'=' * 60}")
    print(f"Uploading to Turso database: {db_name}")
    print(f"{'=' * 60}")

    if dry_run:
        print("  [DRY RUN] Would upload SQL dump to Turso")
        return True

    # Create a temporary file for the SQL dump
    with tempfile.NamedTemporaryFile(mode='w', suffix='.sql', delete=False) as temp_file:
        temp_path = temp_file.name
        temp_file.write(sql_dump)

    try:
        env = os.environ.copy()
        env["TURSO_API_TOKEN"] = api_token

        # Use turso db shell with input redirection
        cmd = ["turso", "db", "shell", db_name]
        if org:
            cmd.extend(["--org", org])

        print(f"  Executing SQL dump...")
        with open(temp_path, 'r') as sql_file:
            result = subprocess.run(
                cmd,
                stdin=sql_file,
                capture_output=True,
                text=True,
                env=env,
                timeout=600,
            )

        if result.returncode == 0:
            print(f"✓ Successfully uploaded database to Turso")
            return True
        else:
            print(f"✗ Failed to upload: {result.stderr.strip()}")
            return False

    except subprocess.TimeoutExpired:
        print("✗ Upload timed out")
        return False
    except Exception as e:
        print(f"✗ Error uploading to Turso: {e}")
        return False
    finally:
        # Clean up temporary file
        try:
            os.unlink(temp_path)
        except Exception:
            pass


def validate_deployment(db_name: str, api_token: str, org: str | None = None, dry_run: bool = False) -> bool:
    """
    Validate the Turso deployment with test queries.

    Args:
        db_name: Name of the Turso database
        api_token: Turso API token
        org: Organization name (optional)
        dry_run: If True, skip actual validation

    Returns:
        True if validation successful, False otherwise
    """
    print(f"\n{'=' * 60}")
    print("Validating deployment")
    print(f"{'=' * 60}")

    if dry_run:
        print("  [DRY RUN] Would run validation queries")
        return True

    validation_queries = [
        {
            "name": "Table count",
            "query": "SELECT COUNT(*) as table_count FROM sqlite_master WHERE type='table';",
            "description": "Checking if tables exist"
        },
        {
            "name": "Races count",
            "query": "SELECT COUNT(*) as race_count FROM races;",
            "description": "Counting races"
        },
        {
            "name": "Drivers count",
            "query": "SELECT COUNT(*) as driver_count FROM drivers;",
            "description": "Counting drivers"
        },
        {
            "name": "Wins from P3",
            "query": """
SELECT 
    d.forename || ' ' || d.surname as driver_name,
    r.year,
    races.name as race_name,
    r.grid as starting_position,
    r.position as finishing_position
FROM results r
JOIN drivers d ON r.driverId = d.driverId
JOIN races ON r.raceId = races.raceId
WHERE r.grid = 3 AND r.position = 1
ORDER BY r.raceId;
            """,
            "description": "Finding wins from P3 starting position"
        }
    ]

    env = os.environ.copy()
    env["TURSO_API_TOKEN"] = api_token

    all_passed = True

    for test in validation_queries:
        print(f"\n  → {test['description']}")

        try:
            cmd = ["turso", "db", "shell", db_name]
            if org:
                cmd.extend(["--org", org])

            result = subprocess.run(
                cmd,
                input=test["query"],
                capture_output=True,
                text=True,
                env=env,
                timeout=30,
            )

            if result.returncode == 0:
                output = result.stdout.strip()
                if output:
                    # Display first few lines of output
                    lines = output.split('\n')[:10]
                    for line in lines:
                        if line.strip():
                            print(f"    {line}")
                    if len(output.split('\n')) > 10:
                        print(f"    ... ({len(output.split('\n')) - 10} more lines)")
                print(f"    ✓ {test['name']} passed")
            else:
                print(f"    ✗ {test['name']} failed: {result.stderr.strip()}")
                all_passed = False

        except subprocess.TimeoutExpired:
            print(f"    ✗ {test['name']} timed out")
            all_passed = False
        except Exception as e:
            print(f"    ✗ {test['name']} error: {e}")
            all_passed = False

    if all_passed:
        print(f"\n✓ All validation queries passed")
    else:
        print(f"\n✗ Some validation queries failed")

    return all_passed


def main():
    """Main execution function."""
    parser = argparse.ArgumentParser(
        description="Deploy F1 SQLite database to Turso",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Environment Variables:
  TURSO_API_TOKEN    API token for Turso authentication (required)
  TURSO_DB_NAME      Name of the target Turso database (required)
  TURSO_ORG          Turso organization name (optional)

Examples:
  # Deploy with default settings
  python deploy_to_turso.py

  # Dry run with custom database path
  python deploy_to_turso.py --dry-run --db-path /path/to/f1.sqlite

  # Deploy without validation
  python deploy_to_turso.py --skip-validation
        """
    )

    parser.add_argument(
        "--db-path",
        type=Path,
        default=Path(__file__).parent / "data" / "f1.sqlite",
        help="Path to SQLite database file (default: data/f1.sqlite)"
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Perform a dry run without making actual changes"
    )

    parser.add_argument(
        "--skip-validation",
        action="store_true",
        help="Skip validation queries after deployment"
    )

    parser.add_argument(
        "--create-db",
        action="store_true",
        default=True,
        help="Create database if it doesn't exist (default: True)"
    )

    args = parser.parse_args()

    print("Turso Deployment Script for F1 Database")
    print("=" * 60)

    if args.dry_run:
        print("🔍 DRY RUN MODE - No changes will be made")
        print("=" * 60)

    # Check required environment variables
    api_token = os.environ.get("TURSO_API_TOKEN")
    db_name = os.environ.get("TURSO_DB_NAME")
    org = os.environ.get("TURSO_ORG")

    if not api_token:
        print("✗ TURSO_API_TOKEN environment variable is not set")
        print("\nPlease set your Turso API token:")
        print("  export TURSO_API_TOKEN='your-token-here'")
        return 1

    if not db_name:
        print("✗ TURSO_DB_NAME environment variable is not set")
        print("\nPlease set your target database name:")
        print("  export TURSO_DB_NAME='your-database-name'")
        return 1

    print(f"\nTarget database: {db_name}")
    if org:
        print(f"Organization: {org}")
    print(f"SQLite database: {args.db_path}")

    # Step 1: Check Turso CLI
    if not check_turso_cli():
        return 1

    # Step 2: Authenticate
    if not authenticate_turso(api_token, args.dry_run):
        return 1

    # Step 3: Check if database exists and create if needed
    if args.create_db:
        if not database_exists(db_name, api_token, org):
            if not create_database(db_name, api_token, org, args.dry_run):
                return 1
        else:
            print(f"\n  Database '{db_name}' already exists")

    # Step 4: Dump SQLite database
    sql_dump = dump_sqlite_database(args.db_path)
    if sql_dump is None:
        return 1

    # Step 5: Upload to Turso
    if not upload_to_turso(db_name, sql_dump, api_token, org, args.dry_run):
        return 1

    # Step 6: Validate deployment
    if not args.skip_validation:
        if not validate_deployment(db_name, api_token, org, args.dry_run):
            print("\n⚠️  Validation failed but deployment completed")
            print("    Check the database manually to ensure data integrity")
            return 1

    # Success
    print(f"\n{'=' * 60}")
    print("✓ Deployment completed successfully!")
    print(f"{'=' * 60}")

    if not args.dry_run:
        print(f"\nYour F1 database is now available on Turso:")
        print(f"  Database: {db_name}")
        if org:
            print(f"  Organization: {org}")
        print(f"\nConnect using:")
        print(f"  turso db shell {db_name}")

    return 0


if __name__ == "__main__":
    exit(main())
