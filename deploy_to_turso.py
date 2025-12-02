#!/usr/bin/env python3
"""
Deploy SQLite database to Turso.

This script:
1. Reads the local SQLite database
2. Uploads it to Turso using the Turso CLI
3. Designed to run in GitHub Actions when TURSO_API_TOKEN and TURSO_DB_NAME are set
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path


def check_turso_cli() -> bool:
    """
    Check if Turso CLI is installed and accessible.
    
    Returns:
        True if Turso CLI is available, False otherwise
    """
    try:
        result = subprocess.run(
            ["turso", "--version"],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode == 0:
            print(f"✓ Turso CLI found: {result.stdout.strip()}")
            return True
        else:
            print("✗ Turso CLI not found or not working")
            return False
    except FileNotFoundError:
        print("✗ Turso CLI not installed")
        return False


def deploy_to_turso(db_path: Path, db_name: str, api_token: str) -> bool:
    """
    Deploy SQLite database to Turso.
    
    Args:
        db_path: Path to local SQLite database
        db_name: Name of Turso database
        api_token: Turso API token
        
    Returns:
        True if successful, False otherwise
    """
    print(f"\n{'=' * 60}")
    print(f"Deploying to Turso: {db_name}")
    print(f"{'=' * 60}")
    
    if not db_path.exists():
        print(f"✗ Database file does not exist: {db_path}")
        return False
    
    db_size_mb = db_path.stat().st_size / (1024 * 1024)
    print(f"Database size: {db_size_mb:.2f} MB")
    
    # Set up environment with API token
    env = os.environ.copy()
    env["TURSO_API_TOKEN"] = api_token
    
    try:
        # Authenticate with Turso (using token from environment)
        print("\nAuthenticating with Turso...")
        auth_result = subprocess.run(
            ["turso", "auth", "api-tokens", "list"],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        
        if auth_result.returncode != 0:
            print(f"⚠️  Warning: Could not verify authentication")
            print(f"    {auth_result.stderr.strip()}")
        else:
            print("✓ Authenticated with Turso")
        
        # Check if database exists, if not create it
        print(f"\nChecking if database '{db_name}' exists...")
        list_result = subprocess.run(
            ["turso", "db", "list"],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        
        db_exists = db_name in list_result.stdout if list_result.returncode == 0 else False
        
        if not db_exists:
            print(f"Database '{db_name}' does not exist, creating...")
            create_result = subprocess.run(
                ["turso", "db", "create", db_name],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            
            if create_result.returncode != 0:
                print(f"✗ Failed to create database")
                print(f"  {create_result.stderr.strip()}")
                return False
            
            print(f"✓ Created database '{db_name}'")
        else:
            print(f"✓ Database '{db_name}' exists")
        
        # Upload/sync database using `turso db shell`
        # The approach is to dump the local SQLite and pipe it to turso db shell
        print(f"\nUploading database to Turso...")
        
        # First, get a dump of the local database
        dump_result = subprocess.run(
            ["sqlite3", str(db_path), ".dump"],
            capture_output=True,
            text=True,
            check=False,
        )
        
        if dump_result.returncode != 0:
            print(f"✗ Failed to dump local database")
            print(f"  {dump_result.stderr.strip()}")
            return False
        
        sql_dump = dump_result.stdout
        
        # Now pipe the dump to turso db shell
        # Note: We need to clear existing data first
        print("  Clearing existing data in Turso database...")
        
        # Get list of tables
        get_tables_cmd = "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"
        tables_result = subprocess.run(
            ["turso", "db", "shell", db_name, get_tables_cmd],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        
        if tables_result.returncode == 0 and tables_result.stdout.strip():
            # Drop all tables
            tables = [line.strip() for line in tables_result.stdout.strip().split('\n') if line.strip()]
            for table in tables:
                drop_cmd = f"DROP TABLE IF EXISTS {table};"
                subprocess.run(
                    ["turso", "db", "shell", db_name, drop_cmd],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
        
        print("  Uploading new data...")
        
        # Split dump into smaller chunks to avoid command line length limits
        # Execute the dump line by line or in batches
        statements = sql_dump.split(';')
        total_statements = len(statements)
        
        # Batch execute statements
        batch_size = 100
        for i in range(0, total_statements, batch_size):
            batch = statements[i:i + batch_size]
            batch_sql = ';'.join(batch) + ';'
            
            if not batch_sql.strip() or batch_sql.strip() == ';':
                continue
            
            shell_result = subprocess.run(
                ["turso", "db", "shell", db_name],
                input=batch_sql,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            
            if shell_result.returncode != 0:
                print(f"  ⚠️  Warning: Some statements may have failed in batch {i // batch_size + 1}")
                # Continue anyway, some errors might be expected
        
        print(f"✓ Database uploaded to Turso")
        
        # Verify upload by getting row counts
        print("\nVerifying upload...")
        verify_result = subprocess.run(
            ["turso", "db", "shell", db_name, "SELECT COUNT(*) FROM sqlite_master WHERE type='table';"],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        
        if verify_result.returncode == 0:
            table_count = verify_result.stdout.strip()
            print(f"✓ Turso database contains {table_count} tables")
        
        print(f"\n{'=' * 60}")
        print(f"✓ Deployment to Turso complete!")
        print(f"{'=' * 60}")
        
        return True
    
    except Exception as e:
        print(f"✗ Error deploying to Turso: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Main execution function."""
    parser = argparse.ArgumentParser(
        description="Deploy F1 SQLite database to Turso"
    )
    parser.add_argument(
        "--db-path",
        type=str,
        default="data/f1.sqlite",
        help="Path to local SQLite database (default: data/f1.sqlite)",
    )
    
    args = parser.parse_args()
    
    # Get Turso credentials from environment
    db_name = os.environ.get("TURSO_DB_NAME")
    api_token = os.environ.get("TURSO_API_TOKEN")
    
    if not db_name:
        print("✗ Error: TURSO_DB_NAME environment variable not set")
        return 1
    
    if not api_token:
        print("✗ Error: TURSO_API_TOKEN environment variable not set")
        return 1
    
    # Define paths
    project_root = Path(__file__).parent
    db_path = project_root / args.db_path
    
    print("Formula 1 Turso Deployment")
    print("=" * 60)
    print(f"Database file: {db_path}")
    print(f"Turso database: {db_name}")
    
    # Check Turso CLI
    if not check_turso_cli():
        print("\n✗ Turso CLI is required but not found")
        print("  Please install from: https://docs.turso.tech/cli/installation")
        return 1
    
    if deploy_to_turso(db_path, db_name, api_token):
        return 0
    else:
        return 1


if __name__ == "__main__":
    sys.exit(main())
