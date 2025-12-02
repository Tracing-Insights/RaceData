# SQLite Converter Guide

## Overview

The SQLite converter transforms the Formula 1 CSV datasets into a normalized, indexed SQLite database with proper foreign key relationships and analytical indexes. This enables efficient querying and data analysis without the overhead of loading large CSV files.

## Features

### 🗄️ Normalized Schema
- **18 tables** with proper data types
- **Primary keys** on all tables
- **Foreign key relationships** enforcing referential integrity
- **NULL handling** for optional fields

### ⚡ Performance Optimizations
- **20+ analytical indexes** for common query patterns
- **Chunked loading** for large tables (614k+ lap times)
- **Transaction batching** for fast bulk inserts
- **WAL mode** for concurrent read access

### ✅ Data Quality
- **Row count verification** for all tables
- **Orphan detection** for foreign key relationships
- **Integrity checks** via PRAGMA foreign_key_check
- **Verification queries** to prove correctness

## Files

```
.
├── convert_to_sqlite.py    # Main converter CLI
├── test_converter.py        # Smoke test suite
├── sql/
│   ├── schema.sql           # Complete DDL
│   └── README.md            # Schema documentation
└── data/
    ├── *.csv                # Source CSV files
    └── f1.sqlite            # Generated database (52MB)
```

## Usage

### Basic Usage

```bash
# Create database with defaults (data/ → data/f1.sqlite)
python convert_to_sqlite.py
```

### Advanced Options

```bash
# Custom input/output paths
python convert_to_sqlite.py \
  --input /path/to/csv/files \
  --output /path/to/output.sqlite

# Custom schema file
python convert_to_sqlite.py \
  --schema /path/to/custom/schema.sql

# Skip verification for faster conversion
python convert_to_sqlite.py --no-verify
```

### Running Tests

```bash
# Run smoke tests
python test_converter.py

# Should output:
# ============================================================
# SQLite Converter Smoke Test
# ============================================================
# 1. Running converter...
# ✓ Converter completed successfully
# 2. Verifying database...
# ✓ All 18 expected tables exist
# 3. Checking foreign key integrity...
# ✓ No foreign key violations
# 4. Checking indexes...
# ✓ 20 indexes created
# 5. Testing queries...
# ✓ Results table has 27,218 rows
# ✓ Found 1,151 race wins with proper joins
# 6. Testing analytical query...
# ✓ Top 5 winners:
#   - Hamilton: 105 wins
#   - Schumacher: 91 wins
#   - Verstappen: 70 wins
#   - Vettel: 53 wins
#   - Prost: 51 wins
# ============================================================
# ✓ All tests passed!
# ============================================================
```

## Converter Output

When run, the converter displays:

1. **Setup info** - Input/output paths, schema location
2. **Progress** - Each table loaded with row counts
3. **Row counts** - Summary of all tables
4. **Orphan checks** - Foreign key relationship validation
5. **Verification query** - Example analytical query results

Example output:

```
============================================================
Formula 1 SQLite Converter
============================================================
Input:  data
Output: data/f1.sqlite
Schema: sql/schema.sql
============================================================

Creating schema... ✓

=== Loading Data ===
Loading seasons... ✓ 76 rows
Loading circuits... ✓ 77 rows
Loading constructors... ✓ 212 rows
Loading drivers... ✓ 864 rows
Loading status... ✓ 139 rows
Loading races... ✓ 1,149 rows
Loading results... ✓ 27,218 rows
Loading sprint_results... ✓ 480 rows
Loading qualifying... ✓ 10,953 rows
Loading lap_times... ✓ 614,582 rows
Loading pit_stops... ✓ 12,165 rows
Loading driver_standings... ✓ 35,340 rows
Loading constructor_standings... ✓ 13,621 rows
Loading constructor_results... ✓ 12,855 rows
Loading red_flags... ✓ 98 rows
Loading safety_cars... ✓ 364 rows
Loading fatal_accidents_drivers... ✓ 51 rows
Loading fatal_accidents_marshalls... ✓ 4 rows

=== Row Counts ===
  circuits                             77
  constructor_results              12,855
  constructor_standings            13,621
  constructors                        212
  driver_standings                 35,340
  drivers                             864
  fatal_accidents_drivers              51
  fatal_accidents_marshalls             4
  lap_times                       614,582
  pit_stops                        12,165
  qualifying                       10,953
  races                             1,149
  red_flags                            98
  results                          27,218
  safety_cars                         364
  seasons                              76
  sprint_results                      480
  status                              139

=== Orphan Checks ===
  ✓ results.raceId -> races.raceId: 0 orphans
  ✓ results.driverId -> drivers.driverId: 0 orphans
  ✓ results.constructorId -> constructors.constructorId: 0 orphans
  ✓ results.statusId -> status.statusId: 0 orphans
  ✓ races.circuitId -> circuits.circuitId: 0 orphans
  ✓ lap_times.raceId -> races.raceId: 0 orphans
  ✓ lap_times.driverId -> drivers.driverId: 0 orphans
  ✓ pit_stops.raceId -> races.raceId: 0 orphans
  ✓ pit_stops.driverId -> drivers.driverId: 0 orphans
  ✓ qualifying.raceId -> races.raceId: 0 orphans
  ✓ qualifying.driverId -> drivers.driverId: 0 orphans
  ✓ qualifying.constructorId -> constructors.constructorId: 0 orphans
  ✓ driver_standings.raceId -> races.raceId: 0 orphans
  ✓ driver_standings.driverId -> drivers.driverId: 0 orphans
  ✓ constructor_standings.raceId -> races.raceId: 0 orphans
  ✓ constructor_standings.constructorId -> constructors.constructorId: 0 orphans
  ✓ constructor_results.raceId -> races.raceId: 0 orphans
  ✓ constructor_results.constructorId -> constructors.constructorId: 0 orphans
  ✓ sprint_results.raceId -> races.raceId: 0 orphans
  ✓ sprint_results.driverId -> drivers.driverId: 0 orphans
  ✓ sprint_results.constructorId -> constructors.constructorId: 0 orphans
  ✓ sprint_results.statusId -> status.statusId: 0 orphans

=== Verification Query ===
Max Verstappen wins from grid position P3:

  Year  | Race                          | Grid | Finish | Team
  ------|-------------------------------|------|--------|--------------------
  2017  | Malaysian Grand Prix          | P3   | P1     | Red Bull
  2021  | Emilia Romagna Grand Prix     | P3   | P1     | Red Bull
  2021  | Mexico City Grand Prix        | P3   | P1     | Red Bull
  2022  | Miami Grand Prix              | P3   | P1     | Red Bull
  2022  | Azerbaijan Grand Prix         | P3   | P1     | Red Bull
  2023  | Mexico City Grand Prix        | P3   | P1     | Red Bull

  Total: 6 win(s) from grid P3

============================================================
✓ Database created successfully: data/f1.sqlite
============================================================
```

## Database Schema

### Table Relationships

```
seasons (year)
    ↓
races (raceId, circuitId, year)
    ↓
results (resultId, raceId, driverId, constructorId, statusId)
qualifying (qualifyId, raceId, driverId, constructorId)
sprint_results (resultId, raceId, driverId, constructorId, statusId)
lap_times (raceId, driverId, lap)
pit_stops (raceId, driverId, stop)
driver_standings (driverStandingsId, raceId, driverId)
constructor_standings (constructorStandingsId, raceId, constructorId)
constructor_results (constructorResultsId, raceId, constructorId)

Reference Tables:
- circuits (circuitId)
- drivers (driverId)
- constructors (constructorId)
- status (statusId)
```

### Analytical Indexes

The schema includes optimized indexes for:

1. **Driver Performance**
   - `idx_results_driver_grid_position` - Starting position vs finish
   - `idx_qualifying_driver` - Qualifying performance
   - `idx_driver_standings_driver` - Championship progression

2. **Team Analysis**
   - `idx_results_constructor` - Team results
   - `idx_constructor_standings_constructor` - Team championships

3. **Race Analysis**
   - `idx_results_race_driver` - Race-by-race results
   - `idx_lap_times_race_driver` - Lap-by-lap timing
   - `idx_pit_stops_race_driver` - Pit stop strategies

4. **Time-Series Queries**
   - `idx_races_year` - Season-by-season
   - `idx_races_date` - Chronological ordering

## Implementation Details

### Chunked Loading

Large tables (lap_times with 614k+ rows) are loaded in chunks of 10,000 rows to avoid memory issues:

```python
def read_csv_chunked(filepath: Path, chunk_size: int = 10000):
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
```

### NULL Value Handling

CSV files use `\N` to represent NULL values:

```python
def parse_null(value: str) -> Any:
    return None if value == "\\N" or value == "" else value
```

### UTF-8 BOM Handling

Some CSV files have UTF-8 BOM markers that are automatically handled by using `encoding="utf-8-sig"`.

### Transaction Optimization

All inserts are wrapped in transactions and use `executemany()` for batch efficiency:

```python
cursor.executemany(insert_sql, rows)
conn.commit()
```

### SQLite Pragmas

The converter enables optimal settings:

```python
conn.execute("PRAGMA foreign_keys = ON")      # Enforce FK constraints
conn.execute("PRAGMA journal_mode = WAL")     # Write-Ahead Logging
conn.execute("PRAGMA synchronous = NORMAL")   # Balanced durability/speed
```

## Common Queries

See [`sql/README.md`](sql/README.md) for extensive query examples including:

- Top drivers by points/wins
- Championship battles
- Qualifying vs race performance
- Pit stop analysis
- Lap time trends
- Team dominance periods
- Circuit-specific statistics

## Troubleshooting

### Issue: "NOT NULL constraint failed"

**Cause**: CSV data contains NULL values in a column marked as NOT NULL in schema.

**Solution**: Check the CSV data and update the schema to allow NULLs where appropriate. The converter has already been updated to handle known nullable columns.

### Issue: "FOREIGN KEY constraint failed"

**Cause**: CSV data contains orphaned foreign keys (references to non-existent records).

**Solution**: Run with verification enabled to see which relationships have orphans:

```bash
python convert_to_sqlite.py
# Check the "Orphan Checks" section in output
```

### Issue: Out of memory

**Cause**: Very large CSV files being loaded.

**Solution**: The converter already uses chunked loading. If issues persist, reduce `CHUNK_SIZE` in the script.

### Issue: Slow conversion

**Cause**: SQLite creating indexes during data load.

**Solution**: The schema is optimized to create indexes after data load. For even faster conversion:

```bash
python convert_to_sqlite.py --no-verify
```

## Dependencies

The converter uses only Python standard library modules:
- `sqlite3` - Database operations
- `csv` - CSV file parsing
- `argparse` - CLI argument parsing
- `pathlib` - Path handling
- `typing` - Type hints

**No external dependencies required** - works with any Python 3.11+ installation.

## Performance

Typical conversion times on a modern system:

- **Total rows**: 716,181
- **Total time**: ~10-15 seconds
- **Database size**: 52 MB
- **Largest table**: lap_times (614,582 rows)

## Future Enhancements

Potential improvements:

1. **Incremental updates** - Only update changed data
2. **Index selection** - Allow custom index sets via config
3. **Compression** - Enable SQLite compression for smaller files
4. **Parallel loading** - Load independent tables concurrently
5. **Migration system** - Schema versioning and upgrades
6. **Query library** - Pre-built common queries as views

## License

This converter is part of the RaceData project and follows the same license as the parent repository.

The source data is from Kaggle under CC0: Public Domain license.

## Support

For issues or questions:
- Open an issue on GitHub
- Check the [main README](README.md)
- See [sql/README.md](sql/README.md) for schema details
- Contact via [TracingInsights](https://tracinginsights.com/contact/)
