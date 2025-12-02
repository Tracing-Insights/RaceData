# Formula 1 Database Schema

This directory contains the normalized SQLite schema for the Formula 1 dataset.

## Schema Overview

The database schema is designed to maintain referential integrity and support analytical queries on Formula 1 historical data from 1950 to present.

### Core Reference Tables

- **`seasons`** - F1 seasons with years and reference URLs
- **`circuits`** - Race track information with geographical coordinates
- **`constructors`** - Team information (Ferrari, Mercedes, Red Bull, etc.)
- **`drivers`** - Driver biographical information
- **`status`** - Race result status codes (Finished, Retired, DNF reasons)

### Race Tables

- **`races`** - Race events with date, time, circuit, and session schedules

### Results Tables

- **`results`** - Main race results with positions, points, lap times
- **`sprint_results`** - Sprint race results (introduced in 2021)
- **`qualifying`** - Qualifying session results (Q1, Q2, Q3 times)

### Time-Series Data

- **`lap_times`** - Lap-by-lap timing data (614k+ rows)
- **`pit_stops`** - Pit stop times and durations

### Standings Tables

- **`driver_standings`** - Driver championship points after each race
- **`constructor_standings`** - Constructor championship points after each race
- **`constructor_results`** - Constructor race results

### Safety and Incident Tables

- **`red_flags`** - Red flag incidents and safety stoppages
- **`safety_cars`** - Safety car deployment records
- **`fatal_accidents_drivers`** - Historical driver fatalities
- **`fatal_accidents_marshalls`** - Historical marshall fatalities

## Foreign Key Relationships

The schema enforces referential integrity through foreign keys:

```
races → circuits (circuitId)
races → seasons (year)

results → races (raceId)
results → drivers (driverId)
results → constructors (constructorId)
results → status (statusId)

lap_times → races (raceId)
lap_times → drivers (driverId)

pit_stops → races (raceId)
pit_stops → drivers (driverId)

qualifying → races (raceId)
qualifying → drivers (driverId)
qualifying → constructors (constructorId)

driver_standings → races (raceId)
driver_standings → drivers (driverId)

constructor_standings → races (raceId)
constructor_standings → constructors (constructorId)

constructor_results → races (raceId)
constructor_results → constructors (constructorId)

sprint_results → races (raceId)
sprint_results → drivers (driverId)
sprint_results → constructors (constructorId)
sprint_results → status (statusId)
```

## Analytical Indexes

The schema includes optimized indexes for common analytical queries:

### Results Analysis
- `idx_results_driver_grid_position` - Driver performance from grid positions
- `idx_results_race_driver` - Race-by-race driver results
- `idx_results_constructor` - Team performance
- `idx_results_position` - Finishing positions

### Time-Series Analysis
- `idx_lap_times_race_driver` - Lap-by-lap progression
- `idx_pit_stops_race_driver` - Pit stop strategy analysis

### Championship Tracking
- `idx_driver_standings_race_driver` - Driver championship evolution
- `idx_constructor_standings_race_constructor` - Constructor championship evolution

### Other Indexes
- Race date and circuit lookups
- Qualifying and sprint results

## Example Queries

### Top 10 Drivers by Total Points
```sql
SELECT 
    d.surname || ', ' || d.forename as driver,
    COUNT(DISTINCT r.raceId) as races,
    SUM(CASE WHEN res.position = 1 THEN 1 ELSE 0 END) as wins,
    SUM(res.points) as total_points
FROM drivers d
LEFT JOIN results res ON d.driverId = res.driverId
LEFT JOIN races r ON res.raceId = r.raceId
GROUP BY d.driverId
ORDER BY total_points DESC
LIMIT 10;
```

### Wins from Grid Position 3
```sql
SELECT 
    r.year,
    r.name as race_name,
    d.surname || ', ' || d.forename as driver,
    c.name as team
FROM results res
JOIN races r ON res.raceId = r.raceId
JOIN drivers d ON res.driverId = d.driverId
JOIN constructors c ON res.constructorId = c.constructorId
WHERE res.grid = 3 AND res.position = 1
ORDER BY r.year, r.round;
```

### Average Pit Stop Duration by Team
```sql
SELECT 
    c.name as team,
    r.year,
    COUNT(*) as stops,
    AVG(ps.milliseconds) / 1000.0 as avg_duration_seconds
FROM pit_stops ps
JOIN results res ON ps.raceId = res.raceId AND ps.driverId = res.driverId
JOIN constructors c ON res.constructorId = c.constructorId
JOIN races r ON ps.raceId = r.raceId
GROUP BY c.constructorId, r.year
HAVING COUNT(*) > 10
ORDER BY r.year DESC, avg_duration_seconds ASC
LIMIT 20;
```

### Championship Battles
```sql
SELECT 
    r.year,
    r.round,
    r.name as race,
    d.surname,
    ds.points,
    ds.position
FROM driver_standings ds
JOIN drivers d ON ds.driverId = d.driverId
JOIN races r ON ds.raceId = r.raceId
WHERE r.year = 2021 AND ds.position <= 2
ORDER BY r.round, ds.position;
```

## Schema File

The complete DDL is available in `schema.sql` and includes:
- Table definitions with proper data types
- Primary key constraints
- Foreign key constraints with cascading
- All analytical indexes
- Proper handling of NULL values where applicable

## Usage

To create a database from CSV files:

```bash
python convert_to_sqlite.py
```

Or with custom paths:

```bash
python convert_to_sqlite.py \
  --input /path/to/csv/files \
  --output /path/to/output.sqlite \
  --schema sql/schema.sql
```

## Verification

The converter performs automatic verification:
- Row count validation for all tables
- Orphan foreign key checks
- Analytical query testing

To run smoke tests:

```bash
python test_converter.py
```
