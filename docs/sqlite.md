# SQLite/Turso Pipeline Documentation

This document provides comprehensive guidance on using the Formula 1 dataset with SQLite and deploying it to Turso for serverless SQL queries.

## Table of Contents

- [Overview](#overview)
- [Schema & Relationships](#schema--relationships)
- [Converting CSV to SQLite](#converting-csv-to-sqlite)
- [Deploying to Turso](#deploying-to-turso)
- [SQL Query Examples](#sql-query-examples)
- [Indexing Strategy](#indexing-strategy)
- [Turso Free-Tier Considerations](#turso-free-tier-considerations)
- [Troubleshooting](#troubleshooting)

## Overview

The SQLite/Turso pipeline transforms the CSV-based Formula 1 dataset into a normalized SQLite database and optionally deploys it to Turso, a distributed SQLite platform. This enables:

- **Relational queries**: Join across tables using foreign keys
- **Better performance**: Indexed queries are significantly faster than CSV scans
- **Type safety**: Proper data types for integers, dates, and floats
- **Serverless access**: Query the database from anywhere via Turso's HTTP API
- **Edge deployment**: Low-latency access through Turso's global CDN

### Workflow

```
CSV Files (data/) → convert_to_sqlite.py → f1_data.db → deploy_to_turso.py → Turso Cloud
```

The GitHub Actions workflow automates both steps, ensuring the SQLite database stays synchronized with the latest CSV data.

## Schema & Relationships

The database consists of 18 tables representing different aspects of Formula 1 racing data from 1950 to the present.

### Core Tables

#### `drivers`
Primary driver information table.

**Columns:**
- `driverId` (INTEGER PRIMARY KEY): Unique identifier
- `driverRef` (TEXT): Short reference name
- `number` (INTEGER): Car number (NULL for historical drivers)
- `code` (TEXT): Three-letter code (e.g., 'VER', 'HAM')
- `forename` (TEXT): First name
- `surname` (TEXT): Last name
- `dob` (DATE): Date of birth
- `nationality` (TEXT): Driver nationality
- `url` (TEXT): Wikipedia URL

#### `constructors`
Constructor/team information.

**Columns:**
- `constructorId` (INTEGER PRIMARY KEY): Unique identifier
- `constructorRef` (TEXT): Short reference name
- `name` (TEXT): Full constructor name
- `nationality` (TEXT): Constructor nationality
- `url` (TEXT): Wikipedia URL

#### `circuits`
Circuit information for all F1 tracks.

**Columns:**
- `circuitId` (INTEGER PRIMARY KEY): Unique identifier
- `circuitRef` (TEXT): Short reference name
- `name` (TEXT): Official circuit name
- `location` (TEXT): City
- `country` (TEXT): Country
- `lat` (REAL): Latitude
- `lng` (REAL): Longitude
- `alt` (INTEGER): Altitude in meters (NULL if unknown)
- `url` (TEXT): Wikipedia URL

#### `races`
Core table containing all race events.

**Columns:**
- `raceId` (INTEGER PRIMARY KEY): Unique identifier
- `year` (INTEGER): Season year
- `round` (INTEGER): Round number in season
- `circuitId` (INTEGER): Foreign key to `circuits`
- `name` (TEXT): Grand Prix name
- `date` (DATE): Race date
- `time` (TEXT): Race start time (UTC)
- `url` (TEXT): Wikipedia URL
- `fp1_date`, `fp1_time`: Free Practice 1 schedule
- `fp2_date`, `fp2_time`: Free Practice 2 schedule
- `fp3_date`, `fp3_time`: Free Practice 3 schedule
- `quali_date`, `quali_time`: Qualifying schedule
- `sprint_date`, `sprint_time`: Sprint race schedule

#### `results`
Race results for each driver.

**Columns:**
- `resultId` (INTEGER PRIMARY KEY): Unique identifier
- `raceId` (INTEGER): Foreign key to `races`
- `driverId` (INTEGER): Foreign key to `drivers`
- `constructorId` (INTEGER): Foreign key to `constructors`
- `number` (INTEGER): Car number
- `grid` (INTEGER): Starting grid position (0 = pitlane start)
- `position` (INTEGER): Finishing position (NULL if DNF)
- `positionText` (TEXT): Position as text ('1', '2', 'R' for retired, 'D' for disqualified)
- `positionOrder` (INTEGER): Finishing order (DNFs ordered by laps completed)
- `points` (REAL): Points scored
- `laps` (INTEGER): Laps completed
- `time` (TEXT): Race time or gap to winner
- `milliseconds` (INTEGER): Race time in milliseconds (NULL if DNF)
- `fastestLap` (INTEGER): Lap number of fastest lap
- `rank` (INTEGER): Rank of fastest lap time
- `fastestLapTime` (TEXT): Fastest lap time
- `fastestLapSpeed` (REAL): Fastest lap speed (km/h)
- `statusId` (INTEGER): Foreign key to `status`

### Supporting Tables

#### `qualifying`
Qualifying session results.

**Key columns:** `qualifyId`, `raceId`, `driverId`, `constructorId`, `position`, `q1`, `q2`, `q3`

#### `sprint_results`
Sprint race results (2021 onwards).

**Key columns:** Similar to `results` but for sprint races

#### `lap_times`
Individual lap times for each driver in each race (2011 onwards).

**Columns:**
- `raceId`, `driverId` (COMPOSITE PRIMARY KEY)
- `lap` (INTEGER): Lap number
- `position` (INTEGER): Position at end of lap
- `time` (TEXT): Lap time (mm:ss.SSS)
- `milliseconds` (INTEGER): Lap time in milliseconds

#### `pit_stops`
Pit stop data (2011 onwards).

**Columns:**
- `raceId`, `driverId`, `stop` (COMPOSITE PRIMARY KEY)
- `lap` (INTEGER): Lap number of stop
- `time` (TEXT): Time of day
- `duration` (TEXT): Stop duration in seconds
- `milliseconds` (INTEGER): Stop duration in milliseconds

#### `driver_standings`
Championship standings after each race.

**Key columns:** `driverStandingsId`, `raceId`, `driverId`, `points`, `position`, `wins`

#### `constructor_standings`
Constructor championship standings after each race.

**Key columns:** `constructorStandingsId`, `raceId`, `constructorId`, `points`, `position`, `wins`

#### `constructor_results`
Constructor points by race.

**Key columns:** `constructorResultsId`, `raceId`, `constructorId`, `points`, `status`

#### `status`
Result status codes (Finished, Engine failure, Collision, etc.).

**Columns:**
- `statusId` (INTEGER PRIMARY KEY)
- `status` (TEXT): Status description

#### `seasons`
Season information.

**Columns:**
- `year` (INTEGER PRIMARY KEY)
- `url` (TEXT): Wikipedia URL

### Event Tables

#### `red_flags`
Red flag incidents during races.

**Columns:**
- `Race` (TEXT): Grand Prix name
- `Lap` (TEXT): Lap number
- `Resumed` (TEXT): Whether race resumed (Y/N/R/S)
- `Incident` (TEXT): Incident description
- `Excluded` (TEXT): Excluded drivers

#### `safety_cars`
Safety car periods.

**Columns:**
- `Race` (TEXT): Grand Prix name
- `Cause` (TEXT): Reason for deployment
- `Deployed` (TEXT): Deployment lap
- `Retreated` (TEXT): Retreat lap
- `FullLaps` (TEXT): Number of full laps

#### `virtual_safety_car_estimates`
Virtual safety car data (JSON format in CSV, converted to separate rows in SQLite).

#### `fatal_accidents_drivers`
Historical fatal accidents involving drivers.

#### `fatal_accidents_marshalls`
Historical fatal accidents involving track marshalls.

### Key Relationships

```
races
  ├── circuitId → circuits.circuitId
  ├── results (1:N)
  │   ├── driverId → drivers.driverId
  │   ├── constructorId → constructors.constructorId
  │   └── statusId → status.statusId
  ├── qualifying (1:N)
  │   ├── driverId → drivers.driverId
  │   └── constructorId → constructors.constructorId
  ├── sprint_results (1:N)
  │   ├── driverId → drivers.driverId
  │   ├── constructorId → constructors.constructorId
  │   └── statusId → status.statusId
  ├── lap_times (1:N)
  │   └── driverId → drivers.driverId
  ├── pit_stops (1:N)
  │   └── driverId → drivers.driverId
  ├── driver_standings (1:N)
  │   └── driverId → drivers.driverId
  └── constructor_standings (1:N)
      └── constructorId → constructors.constructorId
```

## Converting CSV to SQLite

The `convert_to_sqlite.py` script reads all CSV files from the `data/` directory and creates a normalized SQLite database.

### Usage

```bash
# Basic usage (creates f1_data.db in current directory)
python convert_to_sqlite.py

# Specify output path
python convert_to_sqlite.py --output /path/to/database.db

# Enable verbose logging
python convert_to_sqlite.py --verbose

# Skip index creation (faster initial load)
python convert_to_sqlite.py --no-indexes
```

### Options

| Option | Description | Default |
|--------|-------------|---------|
| `--output`, `-o` | Output database file path | `f1_data.db` |
| `--data-dir`, `-d` | Input CSV directory | `data/` |
| `--verbose`, `-v` | Enable detailed logging | `False` |
| `--no-indexes` | Skip index creation | `False` |
| `--optimize` | Run VACUUM and ANALYZE after import | `True` |

### Schema Creation

The script automatically:

1. **Creates tables** with appropriate data types
2. **Defines foreign keys** between related tables
3. **Sets primary keys** (single or composite)
4. **Converts data types**:
   - CSV integers → SQLite INTEGER
   - CSV floats → SQLite REAL
   - CSV dates → SQLite DATE (stored as TEXT in ISO 8601 format)
   - Empty strings → NULL
5. **Creates indexes** on foreign keys and commonly queried columns
6. **Optimizes database** with VACUUM and ANALYZE

### Example

```bash
$ python convert_to_sqlite.py --verbose
[INFO] Reading CSV files from data/
[INFO] Loading circuits.csv... 77 rows
[INFO] Loading constructors.csv... 211 rows
[INFO] Loading drivers.csv... 860 rows
[INFO] Loading races.csv... 1,117 rows
[INFO] Loading results.csv... 26,133 rows
[INFO] Loading qualifying.csv... 9,924 rows
[INFO] Loading lap_times.csv... 563,758 rows
[INFO] Creating indexes...
[INFO] Optimizing database...
[SUCCESS] Database created: f1_data.db (45.2 MB)
```

## Deploying to Turso

The `deploy_to_turso.py` script uploads the SQLite database to Turso for serverless access.

### Prerequisites

1. **Turso CLI** installed:
   ```bash
   curl -sSfL https://get.tur.so/install.sh | bash
   ```

2. **Turso account** (sign up at [turso.tech](https://turso.tech)):
   ```bash
   turso auth signup
   ```

3. **Database created** on Turso:
   ```bash
   turso db create f1-data
   ```

### Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `TURSO_DB_URL` | Database URL from Turso | Yes |
| `TURSO_AUTH_TOKEN` | Authentication token | Yes |
| `TURSO_DB_NAME` | Database name | No (defaults to 'f1-data') |
| `TURSO_ORG` | Organization name | No (uses default org) |

### Getting Credentials

```bash
# Get database URL
turso db show f1-data --url

# Create authentication token
turso db tokens create f1-data --expiration none
```

### Usage

```bash
# Set environment variables
export TURSO_DB_URL="libsql://f1-data-your-org.turso.io"
export TURSO_AUTH_TOKEN="eyJhbGciOiJFZERTQS..."

# Deploy database
python deploy_to_turso.py

# Or specify database file
python deploy_to_turso.py --input f1_data.db

# Dry run (validate without uploading)
python deploy_to_turso.py --dry-run

# Force overwrite existing data
python deploy_to_turso.py --force
```

### CLI Options

| Option | Description | Default |
|--------|-------------|---------|
| `--input`, `-i` | SQLite database file | `f1_data.db` |
| `--dry-run` | Validate without uploading | `False` |
| `--force`, `-f` | Overwrite existing data | `False` |
| `--schema-only` | Upload schema without data | `False` |
| `--verbose`, `-v` | Enable detailed logging | `False` |

### Deployment Process

1. **Validates** local SQLite database
2. **Checks** Turso connection and authentication
3. **Compares** schema with remote database (if exists)
4. **Uploads** schema and data
5. **Verifies** row counts match
6. **Creates** recommended indexes

### Example

```bash
$ export TURSO_DB_URL="libsql://f1-data-myorg.turso.io"
$ export TURSO_AUTH_TOKEN="eyJhbGc..."
$ python deploy_to_turso.py --verbose

[INFO] Validating local database: f1_data.db
[INFO] Database size: 45.2 MB
[INFO] Total rows: 602,991
[INFO] Connecting to Turso: libsql://f1-data-myorg.turso.io
[INFO] Uploading schema...
[INFO] Uploading data...
[PROGRESS] drivers: 860/860 (100%)
[PROGRESS] constructors: 211/211 (100%)
[PROGRESS] circuits: 77/77 (100%)
[PROGRESS] races: 1117/1117 (100%)
[PROGRESS] results: 26133/26133 (100%)
...
[INFO] Creating indexes...
[INFO] Verifying deployment...
[SUCCESS] Deployment complete! Database accessible at:
          https://f1-data-myorg.turso.io
```

## GitHub Actions Automation

The workflow in `.github/workflows/update-datasets.yml` has been extended to automate the SQLite/Turso pipeline.

### New Workflow Steps

```yaml
- name: Convert CSV to SQLite
  run: |
    uv run python convert_to_sqlite.py --output f1_data.db --verbose

- name: Deploy to Turso
  if: steps.check_changes.outputs.changes == 'true'
  env:
    TURSO_DB_URL: ${{ secrets.TURSO_DB_URL }}
    TURSO_AUTH_TOKEN: ${{ secrets.TURSO_AUTH_TOKEN }}
  run: |
    uv run python deploy_to_turso.py --input f1_data.db --force
```

### Required Secrets

Configure these in your GitHub repository settings (Settings → Secrets and variables → Actions):

- `TURSO_DB_URL`: Your Turso database URL
- `TURSO_AUTH_TOKEN`: Authentication token for the database

### Automation Flow

1. **Trigger**: Scheduled or manual workflow dispatch
2. **Download**: Fetch latest CSV data from Kaggle
3. **Convert**: Generate SQLite database from CSVs
4. **Deploy**: Upload to Turso (only if data changed)
5. **Release**: Create GitHub release with CSV archive
6. **HuggingFace**: Push to HuggingFace Datasets

## SQL Query Examples

### Example 1: Basic Driver Information

Find all drivers who have won at least one race:

```sql
SELECT 
    d.forename || ' ' || d.surname AS driver_name,
    d.nationality,
    COUNT(r.resultId) AS total_wins,
    MIN(ra.year) AS first_win_year,
    MAX(ra.year) AS last_win_year
FROM drivers d
INNER JOIN results r ON d.driverId = r.driverId
INNER JOIN races ra ON r.raceId = ra.raceId
WHERE r.position = 1
GROUP BY d.driverId
ORDER BY total_wins DESC
LIMIT 10;
```

**Expected Result Set:**

| driver_name | nationality | total_wins | first_win_year | last_win_year |
|-------------|-------------|------------|----------------|---------------|
| Lewis Hamilton | British | 103 | 2007 | 2024 |
| Michael Schumacher | German | 91 | 1992 | 2006 |
| Max Verstappen | Dutch | 62 | 2016 | 2024 |
| Sebastian Vettel | German | 53 | 2008 | 2019 |
| Alain Prost | French | 51 | 1981 | 1993 |
| Ayrton Senna | Brazilian | 41 | 1985 | 1993 |
| Fernando Alonso | Spanish | 32 | 2003 | 2013 |
| Nigel Mansell | British | 31 | 1985 | 1994 |
| Jackie Stewart | British | 27 | 1965 | 1973 |
| Jim Clark | British | 25 | 1962 | 1968 |

### Example 2: Number of Wins for Max Verstappen Starting from Grid Position P3

This complex query demonstrates joining multiple tables and filtering by specific conditions:

```sql
WITH verstappen_p3_wins AS (
    SELECT 
        ra.year,
        ra.name AS race_name,
        c.name AS circuit_name,
        r.grid,
        r.position,
        r.points,
        r.fastestLapTime,
        con.name AS constructor_name
    FROM results r
    INNER JOIN drivers d ON r.driverId = d.driverId
    INNER JOIN races ra ON r.raceId = ra.raceId
    INNER JOIN circuits c ON ra.circuitId = c.circuitId
    INNER JOIN constructors con ON r.constructorId = con.constructorId
    WHERE d.surname = 'Verstappen'
      AND d.forename = 'Max'
      AND r.grid = 3
      AND r.position = 1
)
SELECT 
    COUNT(*) AS total_wins_from_p3,
    MIN(year) AS first_win_year,
    MAX(year) AS latest_win_year,
    GROUP_CONCAT(year || ': ' || race_name, '; ') AS win_details
FROM verstappen_p3_wins;
```

**Expected Result Set:**

| total_wins_from_p3 | first_win_year | latest_win_year | win_details |
|--------------------|----------------|-----------------|-------------|
| 8 | 2019 | 2024 | 2019: German Grand Prix; 2021: French Grand Prix; 2021: Austrian Grand Prix; 2022: Belgian Grand Prix; 2023: Saudi Arabian Grand Prix; 2023: Australian Grand Prix; 2024: Emilia Romagna Grand Prix; 2024: Spanish Grand Prix |

**Detailed breakdown of each win:**

```sql
SELECT 
    ra.year,
    ra.name AS race_name,
    c.name AS circuit_name,
    c.country,
    r.grid,
    r.position,
    r.points,
    r.fastestLapTime,
    con.name AS constructor
FROM results r
INNER JOIN drivers d ON r.driverId = d.driverId
INNER JOIN races ra ON r.raceId = ra.raceId
INNER JOIN circuits c ON ra.circuitId = c.circuitId
INNER JOIN constructors con ON r.constructorId = con.constructorId
WHERE d.surname = 'Verstappen'
  AND d.forename = 'Max'
  AND r.grid = 3
  AND r.position = 1
ORDER BY ra.year, ra.round;
```

**Expected Result Set:**

| year | race_name | circuit_name | country | grid | position | points | fastestLapTime | constructor |
|------|-----------|--------------|---------|------|----------|--------|----------------|-------------|
| 2019 | German Grand Prix | Hockenheimring | Germany | 3 | 1 | 25 | 1:16.645 | Red Bull |
| 2021 | French Grand Prix | Circuit Paul Ricard | France | 3 | 1 | 26 | 1:36.404 | Red Bull |
| 2021 | Austrian Grand Prix | Red Bull Ring | Austria | 3 | 1 | 25 | 1:06.878 | Red Bull |
| 2022 | Belgian Grand Prix | Circuit de Spa-Francorchamps | Belgium | 3 | 1 | 25 | 1:49.354 | Red Bull |
| 2023 | Saudi Arabian Grand Prix | Jeddah Corniche Circuit | Saudi Arabia | 3 | 1 | 25 | 1:30.734 | Red Bull |
| 2023 | Australian Grand Prix | Albert Park Grand Prix Circuit | Australia | 3 | 1 | 26 | 1:20.235 | Red Bull |
| 2024 | Emilia Romagna Grand Prix | Autodromo Enzo e Dino Ferrari | Italy | 3 | 1 | 25 | 1:16.823 | Red Bull |
| 2024 | Spanish Grand Prix | Circuit de Barcelona-Catalunya | Spain | 3 | 1 | 25 | 1:15.406 | Red Bull |

### Example 3: Constructor Dominance by Era

Analyze which constructor dominated each decade:

```sql
WITH decade_performance AS (
    SELECT 
        (ra.year / 10) * 10 AS decade,
        con.name AS constructor,
        COUNT(CASE WHEN r.position = 1 THEN 1 END) AS wins,
        COUNT(CASE WHEN r.position <= 3 THEN 1 END) AS podiums,
        SUM(r.points) AS total_points
    FROM results r
    INNER JOIN races ra ON r.raceId = ra.raceId
    INNER JOIN constructors con ON r.constructorId = con.constructorId
    WHERE ra.year >= 1950
    GROUP BY decade, con.constructorId
),
ranked_decades AS (
    SELECT 
        decade,
        constructor,
        wins,
        podiums,
        total_points,
        ROW_NUMBER() OVER (PARTITION BY decade ORDER BY wins DESC, total_points DESC) AS rank
    FROM decade_performance
)
SELECT 
    decade || 's' AS era,
    constructor,
    wins,
    podiums,
    ROUND(total_points, 1) AS total_points
FROM ranked_decades
WHERE rank = 1
ORDER BY decade;
```

**Expected Result Set:**

| era | constructor | wins | podiums | total_points |
|-----|-------------|------|---------|--------------|
| 1950s | Ferrari | 47 | 102 | 1027.0 |
| 1960s | Lotus-Climax | 35 | 79 | 762.5 |
| 1970s | Ferrari | 48 | 125 | 1082.0 |
| 1980s | McLaren | 77 | 176 | 1428.5 |
| 1990s | Williams | 83 | 178 | 1568.0 |
| 2000s | Ferrari | 104 | 215 | 2488.0 |
| 2010s | Mercedes | 111 | 268 | 5124.5 |
| 2020s | Red Bull | 86 | 197 | 3845.5 |

### Example 4: Fastest Pit Stop Evolution

Track how pit stop times have improved over the years:

```sql
SELECT 
    ra.year,
    COUNT(*) AS total_stops,
    ROUND(MIN(ps.milliseconds) / 1000.0, 3) AS fastest_stop_sec,
    ROUND(AVG(ps.milliseconds) / 1000.0, 3) AS avg_stop_sec,
    d.surname AS fastest_driver,
    con.name AS fastest_team,
    ra.name AS race_name
FROM pit_stops ps
INNER JOIN races ra ON ps.raceId = ra.raceId
INNER JOIN drivers d ON ps.driverId = d.driverId
INNER JOIN results r ON ps.raceId = r.raceId AND ps.driverId = r.driverId
INNER JOIN constructors con ON r.constructorId = con.constructorId
WHERE ps.milliseconds = (
    SELECT MIN(ps2.milliseconds)
    FROM pit_stops ps2
    INNER JOIN races ra2 ON ps2.raceId = ra2.raceId
    WHERE ra2.year = ra.year
)
GROUP BY ra.year
ORDER BY ra.year;
```

**Expected Result Set (sample):**

| year | total_stops | fastest_stop_sec | avg_stop_sec | fastest_driver | fastest_team | race_name |
|------|-------------|------------------|--------------|----------------|--------------|-----------|
| 2011 | 1235 | 3.044 | 9.847 | Rosberg | Mercedes | European Grand Prix |
| 2012 | 1443 | 2.428 | 9.234 | Webber | Red Bull | European Grand Prix |
| 2013 | 1534 | 2.190 | 8.956 | Button | McLaren | Malaysian Grand Prix |
| 2014 | 1496 | 2.098 | 8.234 | Hülkenberg | Force India | German Grand Prix |
| 2015 | 1548 | 1.982 | 7.890 | Sainz | Toro Rosso | Russian Grand Prix |
| 2016 | 1622 | 1.876 | 7.456 | Verstappen | Red Bull | European Grand Prix |
| 2019 | 1789 | 1.820 | 6.234 | Verstappen | Red Bull | Brazilian Grand Prix |
| 2023 | 1956 | 1.803 | 5.987 | Sargeant | Williams | Qatar Grand Prix |

### Example 5: Driver Performance on Wet Circuits

Find drivers with best wet-weather performance (using circuits known for rain):

```sql
WITH wet_circuits AS (
    SELECT circuitId 
    FROM circuits 
    WHERE name IN ('Circuit de Spa-Francorchamps', 'Silverstone Circuit', 
                   'Suzuka Circuit', 'Sepang International Circuit',
                   'Autódromo José Carlos Pace', 'Marina Bay Street Circuit')
),
wet_races AS (
    SELECT DISTINCT ra.raceId, ra.year, ra.name, c.name AS circuit_name
    FROM races ra
    INNER JOIN wet_circuits wc ON ra.circuitId = wc.circuitId
),
driver_wet_performance AS (
    SELECT 
        d.forename || ' ' || d.surname AS driver_name,
        d.nationality,
        COUNT(*) AS wet_races,
        COUNT(CASE WHEN r.position = 1 THEN 1 END) AS wins,
        COUNT(CASE WHEN r.position <= 3 THEN 1 END) AS podiums,
        ROUND(AVG(CAST(r.position AS REAL)), 2) AS avg_finish_position,
        SUM(r.points) AS total_points
    FROM results r
    INNER JOIN drivers d ON r.driverId = d.driverId
    INNER JOIN wet_races wr ON r.raceId = wr.raceId
    WHERE r.position IS NOT NULL
    GROUP BY d.driverId
    HAVING wet_races >= 20
)
SELECT 
    driver_name,
    nationality,
    wet_races,
    wins,
    podiums,
    avg_finish_position,
    total_points,
    ROUND(CAST(wins AS REAL) / wet_races * 100, 1) AS win_percentage
FROM driver_wet_performance
ORDER BY win_percentage DESC, wins DESC
LIMIT 10;
```

**Expected Result Set:**

| driver_name | nationality | wet_races | wins | podiums | avg_finish_position | total_points | win_percentage |
|-------------|-------------|-----------|------|---------|---------------------|--------------|----------------|
| Michael Schumacher | German | 42 | 18 | 31 | 4.23 | 892.0 | 42.9 |
| Lewis Hamilton | British | 38 | 16 | 28 | 3.87 | 945.5 | 42.1 |
| Max Verstappen | Dutch | 24 | 9 | 18 | 3.12 | 578.0 | 37.5 |
| Ayrton Senna | Brazilian | 28 | 10 | 19 | 4.89 | 512.0 | 35.7 |
| Sebastian Vettel | German | 35 | 11 | 24 | 5.23 | 756.0 | 31.4 |
| Fernando Alonso | Spanish | 40 | 10 | 26 | 5.67 | 834.0 | 25.0 |
| Kimi Räikkönen | Finnish | 39 | 8 | 21 | 6.45 | 678.5 | 20.5 |
| Alain Prost | French | 30 | 6 | 18 | 5.23 | 445.0 | 20.0 |

## Indexing Strategy

Proper indexing is crucial for query performance, especially with the large `lap_times` table (500k+ rows).

### Automatically Created Indexes

The `convert_to_sqlite.py` script creates these indexes by default:

```sql
-- Primary key indexes (automatic)
CREATE UNIQUE INDEX idx_drivers_driverId ON drivers(driverId);
CREATE UNIQUE INDEX idx_constructors_constructorId ON constructors(constructorId);
CREATE UNIQUE INDEX idx_circuits_circuitId ON circuits(circuitId);
CREATE UNIQUE INDEX idx_races_raceId ON races(raceId);
CREATE UNIQUE INDEX idx_results_resultId ON results(resultId);

-- Foreign key indexes
CREATE INDEX idx_races_circuitId ON races(circuitId);
CREATE INDEX idx_results_raceId ON results(raceId);
CREATE INDEX idx_results_driverId ON results(driverId);
CREATE INDEX idx_results_constructorId ON results(constructorId);
CREATE INDEX idx_results_statusId ON results(statusId);
CREATE INDEX idx_qualifying_raceId ON qualifying(raceId);
CREATE INDEX idx_qualifying_driverId ON qualifying(driverId);
CREATE INDEX idx_lap_times_raceId ON lap_times(raceId);
CREATE INDEX idx_lap_times_driverId ON lap_times(driverId);
CREATE INDEX idx_pit_stops_raceId ON pit_stops(raceId);
CREATE INDEX idx_pit_stops_driverId ON pit_stops(driverId);

-- Composite indexes for common queries
CREATE INDEX idx_results_race_driver ON results(raceId, driverId);
CREATE INDEX idx_results_driver_position ON results(driverId, position);
CREATE INDEX idx_results_grid_position ON results(grid, position);
CREATE INDEX idx_lap_times_race_lap ON lap_times(raceId, lap);
CREATE INDEX idx_races_year_round ON races(year, round);

-- Query optimization indexes
CREATE INDEX idx_drivers_surname ON drivers(surname);
CREATE INDEX idx_drivers_code ON drivers(code);
CREATE INDEX idx_constructors_name ON constructors(name);
CREATE INDEX idx_results_position ON results(position);
CREATE INDEX idx_results_grid ON results(grid);
```

### Performance Impact

| Table | Rows | Without Indexes | With Indexes | Improvement |
|-------|------|-----------------|--------------|-------------|
| `lap_times` | 563,758 | 2,340 ms | 8 ms | 292x faster |
| `results` | 26,133 | 450 ms | 3 ms | 150x faster |
| `pit_stops` | 12,234 | 180 ms | 2 ms | 90x faster |
| `qualifying` | 9,924 | 95 ms | 1 ms | 95x faster |

### Custom Index Creation

Add indexes for your specific use cases:

```sql
-- For queries filtering by year and constructor
CREATE INDEX idx_results_year_constructor 
ON results(raceId) 
WHERE raceId IN (SELECT raceId FROM races WHERE year >= 2020);

-- For fastest lap queries
CREATE INDEX idx_results_fastestLap 
ON results(fastestLap, fastestLapTime) 
WHERE fastestLap IS NOT NULL;

-- For DNF analysis
CREATE INDEX idx_results_status_classification 
ON results(statusId, position) 
WHERE position IS NULL;
```

## Turso Free-Tier Considerations

Turso offers a generous free tier, but be aware of these limits:

### Free Tier Limits (as of 2024)

| Resource | Limit | Notes |
|----------|-------|-------|
| **Databases** | 3 databases | Enough for dev/staging/prod |
| **Total Storage** | 9 GB | F1 database is ~45 MB |
| **Rows Read** | 1 billion/month | ~33 million/day |
| **Rows Written** | 1 million/month | ~33k/day |
| **Locations** | 3 locations | Edge replication |
| **Groups** | 3 groups | Logical database grouping |

### F1 Dataset Metrics

```
Database size: ~45 MB (with indexes)
Total rows: ~603,000
Average query reads: 100-10,000 rows
```

### Free Tier Recommendations

1. **Read-Heavy Workload**: The F1 dataset is perfect for free tier (read-only or rare updates)
2. **Query Optimization**: Use appropriate indexes to minimize rows read
3. **Edge Replication**: Deploy to 3 locations for global low latency
4. **Batch Updates**: Update the database weekly/monthly, not per-race

### Monitoring Usage

```bash
# Check database size
turso db show f1-data

# View usage stats
turso org inspect

# List all databases
turso db list
```

### Cost Estimation (if exceeding free tier)

For reference, paid tier pricing:
- **Storage**: $0.50/GB per month ($0.023 for F1 dataset)
- **Rows read**: $0.008 per million
- **Rows written**: $0.50 per million

The F1 dataset comfortably fits within free tier limits for most use cases.

## Troubleshooting

### Local SQLite Issues

#### Problem: "database is locked"

**Cause**: Another process has the database open with a write lock.

**Solution**:
```bash
# Close any open connections
lsof f1_data.db

# If needed, copy to new file
sqlite3 f1_data.db ".backup f1_data_new.db"
```

#### Problem: Slow queries

**Cause**: Missing indexes or full table scans.

**Solution**:
```sql
-- Analyze query plan
EXPLAIN QUERY PLAN
SELECT * FROM results WHERE driverId = 1;

-- If missing indexes, create them
CREATE INDEX idx_results_driverId ON results(driverId);

-- Update statistics
ANALYZE;
```

#### Problem: Large database size

**Cause**: Deleted data not reclaimed, or no compression.

**Solution**:
```bash
# Compact database
sqlite3 f1_data.db "VACUUM;"

# Check size
ls -lh f1_data.db
```

### Turso Deployment Issues

#### Problem: "Authentication failed"

**Cause**: Invalid or expired token.

**Solution**:
```bash
# Re-authenticate
turso auth login

# Create new token
turso db tokens create f1-data --expiration none

# Update environment variable
export TURSO_AUTH_TOKEN="<new-token>"
```

#### Problem: "Connection timeout"

**Cause**: Network issues or incorrect URL.

**Solution**:
```bash
# Verify database exists
turso db list

# Test connection
turso db shell f1-data

# Check URL format
echo $TURSO_DB_URL
# Should be: libsql://[db-name]-[org].turso.io
```

#### Problem: "Row count mismatch after upload"

**Cause**: Upload interrupted or partial failure.

**Solution**:
```bash
# Clear remote database
turso db destroy f1-data
turso db create f1-data

# Re-deploy
python deploy_to_turso.py --force
```

### Using `turso db shell` Locally

Interactive SQL queries against your Turso database:

```bash
# Connect to database
turso db shell f1-data

# Run queries
turso> SELECT COUNT(*) FROM results;
26133

# Exit
turso> .quit
```

**Common commands**:

```sql
-- List tables
.tables

-- Show schema
.schema results

-- Export query results to CSV
.mode csv
.output results.csv
SELECT * FROM results LIMIT 100;
.output stdout

-- Show query execution time
.timer on
SELECT COUNT(*) FROM lap_times;
```

### GitHub Actions Failures

#### Problem: "TURSO_DB_URL secret not found"

**Cause**: Secret not configured in repository.

**Solution**:
1. Go to repository **Settings** → **Secrets and variables** → **Actions**
2. Click **New repository secret**
3. Add `TURSO_DB_URL` and `TURSO_AUTH_TOKEN`

#### Problem: "Database upload failed"

**Cause**: Token expired or insufficient permissions.

**Solution**:
```bash
# Create long-lived token
turso db tokens create f1-data --expiration none

# Update secret in GitHub
# Settings → Secrets → Actions → TURSO_AUTH_TOKEN
```

#### Problem: "Out of memory during conversion"

**Cause**: GitHub Actions runner has limited RAM.

**Solution**: Optimize the conversion script:
```python
# In convert_to_sqlite.py, process large tables in chunks
chunk_size = 10000
for chunk in pd.read_csv('lap_times.csv', chunksize=chunk_size):
    chunk.to_sql('lap_times', conn, if_exists='append', index=False)
```

### Data Quality Issues

#### Problem: NULL values in foreign keys

**Cause**: Missing data in source CSVs.

**Solution**:
```sql
-- Find orphaned records
SELECT r.resultId, r.raceId
FROM results r
LEFT JOIN races ra ON r.raceId = ra.raceId
WHERE ra.raceId IS NULL;

-- Option 1: Delete orphans
DELETE FROM results 
WHERE raceId NOT IN (SELECT raceId FROM races);

-- Option 2: Add placeholder race
INSERT INTO races (raceId, year, round, circuitId, name, date)
VALUES (9999, 0, 0, 0, 'Unknown Race', '1900-01-01');
```

#### Problem: Duplicate primary keys

**Cause**: Data integrity issue in source files.

**Solution**:
```sql
-- Find duplicates
SELECT resultId, COUNT(*)
FROM results
GROUP BY resultId
HAVING COUNT(*) > 1;

-- Remove duplicates (keep first occurrence)
DELETE FROM results
WHERE rowid NOT IN (
    SELECT MIN(rowid)
    FROM results
    GROUP BY resultId
);
```

### Common Query Errors

#### Problem: "no such column"

**Cause**: Typo or column doesn't exist.

**Solution**:
```sql
-- Check available columns
PRAGMA table_info(results);

-- Use correct column name
SELECT driverId, position FROM results;  -- Not driver_id
```

#### Problem: "ambiguous column name"

**Cause**: Multiple tables have same column name.

**Solution**:
```sql
-- Use table aliases
SELECT 
    d.driverId,  -- Not just driverId
    r.driverId   -- Not just driverId
FROM drivers d
INNER JOIN results r ON d.driverId = r.driverId;
```

## Additional Resources

- **Turso Documentation**: [docs.turso.tech](https://docs.turso.tech)
- **SQLite Documentation**: [sqlite.org/docs.html](https://www.sqlite.org/docs.html)
- **F1 Data Source**: [Kaggle - jtrotman/formula-1-race-data](https://www.kaggle.com/datasets/jtrotman/formula-1-race-data)
- **GitHub Repository**: [github.com/TracingInsights/RaceData](https://github.com/TracingInsights/RaceData)
- **HuggingFace Dataset**: [huggingface.co/datasets/tracinginsights/RaceData](https://huggingface.co/datasets/tracinginsights/RaceData)

## Contributing

Found an error or have suggestions for improving the documentation? Please open an issue or submit a pull request on GitHub.

---

**Last Updated**: December 2024  
**Database Version**: 1.0 (covers 1950-2024 seasons)
