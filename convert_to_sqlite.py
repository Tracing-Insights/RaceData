#!/usr/bin/env python3
"""
Convert Formula 1 CSV datasets to SQLite database.

This script:
1. Reads all CSV files from the data directory
2. Creates an SQLite database with tables for each CSV file
3. Handles JSON files by creating appropriate tables
4. Designed to run in GitHub Actions after download_datasets.py
"""

import argparse
import csv
import json
import sqlite3
from pathlib import Path


def infer_column_types(csv_path: Path, sample_size: int = 100) -> dict[str, str]:
    """
    Infer column types by sampling the CSV file.
    
    Args:
        csv_path: Path to CSV file
        sample_size: Number of rows to sample for type inference
        
    Returns:
        Dictionary mapping column names to SQL types
    """
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = []
        for i, row in enumerate(reader):
            if i >= sample_size:
                break
            rows.append(row)
        
        if not rows:
            return {}
        
        column_types = {}
        fieldnames = reader.fieldnames or []
        
        for col in fieldnames:
            # Default to TEXT
            col_type = "TEXT"
            
            # Try to infer from sample data
            non_empty_values = [row[col] for row in rows if row.get(col, "").strip()]
            
            if non_empty_values:
                # Check if all values are integers
                try:
                    all([int(v) for v in non_empty_values if v])
                    col_type = "INTEGER"
                except (ValueError, TypeError):
                    # Check if all values are floats
                    try:
                        all([float(v) for v in non_empty_values if v])
                        col_type = "REAL"
                    except (ValueError, TypeError):
                        col_type = "TEXT"
            
            column_types[col] = col_type
        
        return column_types


def csv_to_sqlite(csv_path: Path, conn: sqlite3.Connection, table_name: str) -> int:
    """
    Import a CSV file into an SQLite table.
    
    Args:
        csv_path: Path to CSV file
        conn: SQLite database connection
        table_name: Name of the table to create
        
    Returns:
        Number of rows inserted
    """
    print(f"  Processing: {csv_path.name}")
    
    # Read CSV to get headers and infer types
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        
        if not fieldnames:
            print(f"    ⚠️  Skipping empty CSV: {csv_path.name}")
            return 0
    
    # Infer column types
    column_types = infer_column_types(csv_path)
    
    # Create table with inferred types
    columns_def = ", ".join([f'"{col}" {column_types.get(col, "TEXT")}' for col in fieldnames])
    create_table_sql = f'CREATE TABLE IF NOT EXISTS "{table_name}" ({columns_def})'
    
    conn.execute(f'DROP TABLE IF EXISTS "{table_name}"')
    conn.execute(create_table_sql)
    
    # Insert data
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        placeholders = ", ".join(["?" for _ in fieldnames])
        insert_sql = f'INSERT INTO "{table_name}" VALUES ({placeholders})'
        
        rows_inserted = 0
        for row in reader:
            values = [row.get(col, None) for col in fieldnames]
            # Convert empty strings to None for better NULL handling
            values = [v if v != "" else None for v in values]
            conn.execute(insert_sql, values)
            rows_inserted += 1
    
    conn.commit()
    print(f"    ✓ Inserted {rows_inserted} rows into table '{table_name}'")
    return rows_inserted


def json_to_sqlite(json_path: Path, conn: sqlite3.Connection, table_name: str) -> int:
    """
    Import a JSON file into an SQLite table.
    
    Args:
        json_path: Path to JSON file
        conn: SQLite database connection
        table_name: Name of the table to create
        
    Returns:
        Number of rows inserted
    """
    print(f"  Processing: {json_path.name}")
    
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    # Handle different JSON structures
    if isinstance(data, list):
        if not data:
            print(f"    ⚠️  Skipping empty JSON: {json_path.name}")
            return 0
        
        # Get all unique keys from all objects
        all_keys = set()
        for item in data:
            if isinstance(item, dict):
                all_keys.update(item.keys())
        
        fieldnames = sorted(all_keys)
        
        # Create table
        columns_def = ", ".join([f'"{col}" TEXT' for col in fieldnames])
        create_table_sql = f'CREATE TABLE IF NOT EXISTS "{table_name}" ({columns_def})'
        
        conn.execute(f'DROP TABLE IF EXISTS "{table_name}"')
        conn.execute(create_table_sql)
        
        # Insert data
        placeholders = ", ".join(["?" for _ in fieldnames])
        insert_sql = f'INSERT INTO "{table_name}" VALUES ({placeholders})'
        
        rows_inserted = 0
        for item in data:
            if isinstance(item, dict):
                values = [item.get(col, None) for col in fieldnames]
                # Convert to strings for JSON values
                values = [json.dumps(v) if isinstance(v, (dict, list)) else str(v) if v is not None else None for v in values]
                conn.execute(insert_sql, values)
                rows_inserted += 1
        
        conn.commit()
        print(f"    ✓ Inserted {rows_inserted} rows into table '{table_name}'")
        return rows_inserted
    
    elif isinstance(data, dict):
        # Convert dict to a single-row table
        fieldnames = sorted(data.keys())
        
        columns_def = ", ".join([f'"{col}" TEXT' for col in fieldnames])
        create_table_sql = f'CREATE TABLE IF NOT EXISTS "{table_name}" ({columns_def})'
        
        conn.execute(f'DROP TABLE IF EXISTS "{table_name}"')
        conn.execute(create_table_sql)
        
        placeholders = ", ".join(["?" for _ in fieldnames])
        insert_sql = f'INSERT INTO "{table_name}" VALUES ({placeholders})'
        
        values = [json.dumps(data[col]) if isinstance(data[col], (dict, list)) else str(data[col]) for col in fieldnames]
        conn.execute(insert_sql, values)
        conn.commit()
        
        print(f"    ✓ Inserted 1 row into table '{table_name}'")
        return 1
    
    else:
        print(f"    ⚠️  Unsupported JSON structure in {json_path.name}")
        return 0


def convert_to_sqlite(data_dir: Path, output_path: Path) -> bool:
    """
    Convert all CSV and JSON files in data directory to SQLite database.
    
    Args:
        data_dir: Directory containing CSV/JSON files
        output_path: Output SQLite database file path
        
    Returns:
        True if successful, False otherwise
    """
    print(f"\n{'=' * 60}")
    print(f"Converting data to SQLite: {output_path.name}")
    print(f"{'=' * 60}")
    
    if not data_dir.exists():
        print(f"✗ Data directory does not exist: {data_dir}")
        return False
    
    # Remove existing database
    if output_path.exists():
        output_path.unlink()
        print(f"  Removed existing database")
    
    # Create parent directory if needed
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    try:
        # Connect to SQLite database
        conn = sqlite3.connect(output_path)
        print(f"✓ Created database: {output_path}")
        
        # Process all CSV files
        csv_files = sorted(data_dir.glob("*.csv"))
        json_files = sorted(data_dir.glob("*.json"))
        
        total_rows = 0
        tables_created = 0
        
        for csv_file in csv_files:
            table_name = csv_file.stem
            rows = csv_to_sqlite(csv_file, conn, table_name)
            total_rows += rows
            if rows > 0:
                tables_created += 1
        
        for json_file in json_files:
            table_name = json_file.stem
            rows = json_to_sqlite(json_file, conn, table_name)
            total_rows += rows
            if rows > 0:
                tables_created += 1
        
        # Close connection
        conn.close()
        
        # Get database file size
        db_size_mb = output_path.stat().st_size / (1024 * 1024)
        
        print(f"\n{'=' * 60}")
        print(f"✓ Conversion complete!")
        print(f"  Tables created: {tables_created}")
        print(f"  Total rows: {total_rows}")
        print(f"  Database size: {db_size_mb:.2f} MB")
        print(f"{'=' * 60}")
        
        return True
    
    except Exception as e:
        print(f"✗ Error converting to SQLite: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Main execution function."""
    parser = argparse.ArgumentParser(
        description="Convert F1 CSV datasets to SQLite database"
    )
    parser.add_argument(
        "--output",
        type=str,
        default="data/f1.sqlite",
        help="Output SQLite database file path (default: data/f1.sqlite)",
    )
    parser.add_argument(
        "--data-dir",
        type=str,
        default="data",
        help="Directory containing CSV/JSON files (default: data)",
    )
    
    args = parser.parse_args()
    
    # Define paths
    project_root = Path(__file__).parent
    data_dir = project_root / args.data_dir
    output_path = project_root / args.output
    
    print("Formula 1 SQLite Converter")
    print("=" * 60)
    print(f"Data directory: {data_dir}")
    print(f"Output database: {output_path}")
    
    if convert_to_sqlite(data_dir, output_path):
        return 0
    else:
        return 1


if __name__ == "__main__":
    exit(main())
