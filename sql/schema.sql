-- Formula 1 Database Schema
-- Normalized schema with foreign keys and analytical indexes

-- ============================================================================
-- REFERENCE TABLES (no dependencies)
-- ============================================================================

-- Seasons reference table
CREATE TABLE seasons (
    year INTEGER PRIMARY KEY,
    url TEXT
);

-- Circuit information
CREATE TABLE circuits (
    circuitId INTEGER PRIMARY KEY,
    circuitRef TEXT NOT NULL,
    name TEXT NOT NULL,
    location TEXT,
    country TEXT,
    lat REAL,
    lng REAL,
    alt INTEGER,
    url TEXT
);

-- Constructor (team) information
CREATE TABLE constructors (
    constructorId INTEGER PRIMARY KEY,
    constructorRef TEXT NOT NULL,
    name TEXT NOT NULL,
    nationality TEXT,
    url TEXT
);

-- Driver information
CREATE TABLE drivers (
    driverId INTEGER PRIMARY KEY,
    driverRef TEXT NOT NULL,
    number INTEGER,
    code TEXT,
    forename TEXT NOT NULL,
    surname TEXT NOT NULL,
    dob DATE,
    nationality TEXT,
    url TEXT
);

-- Race result status codes
CREATE TABLE status (
    statusId INTEGER PRIMARY KEY,
    status TEXT NOT NULL
);

-- ============================================================================
-- RACE TABLES
-- ============================================================================

-- Race events
CREATE TABLE races (
    raceId INTEGER PRIMARY KEY,
    year INTEGER NOT NULL,
    round INTEGER NOT NULL,
    circuitId INTEGER NOT NULL,
    name TEXT NOT NULL,
    date DATE NOT NULL,
    time TEXT,
    url TEXT,
    fp1_date DATE,
    fp1_time TEXT,
    fp2_date DATE,
    fp2_time TEXT,
    fp3_date DATE,
    fp3_time TEXT,
    quali_date DATE,
    quali_time TEXT,
    sprint_date DATE,
    sprint_time TEXT,
    FOREIGN KEY (circuitId) REFERENCES circuits(circuitId),
    FOREIGN KEY (year) REFERENCES seasons(year)
);

-- ============================================================================
-- RESULTS AND QUALIFYING TABLES
-- ============================================================================

-- Race results
CREATE TABLE results (
    resultId INTEGER PRIMARY KEY,
    raceId INTEGER NOT NULL,
    driverId INTEGER NOT NULL,
    constructorId INTEGER NOT NULL,
    number INTEGER,
    grid INTEGER,
    position INTEGER,
    positionText TEXT,
    positionOrder INTEGER NOT NULL,
    points REAL NOT NULL,
    laps INTEGER NOT NULL,
    time TEXT,
    milliseconds INTEGER,
    fastestLap INTEGER,
    rank INTEGER,
    fastestLapTime TEXT,
    fastestLapSpeed REAL,
    statusId INTEGER NOT NULL,
    FOREIGN KEY (raceId) REFERENCES races(raceId),
    FOREIGN KEY (driverId) REFERENCES drivers(driverId),
    FOREIGN KEY (constructorId) REFERENCES constructors(constructorId),
    FOREIGN KEY (statusId) REFERENCES status(statusId)
);

-- Sprint race results
CREATE TABLE sprint_results (
    resultId INTEGER PRIMARY KEY,
    raceId INTEGER NOT NULL,
    driverId INTEGER NOT NULL,
    constructorId INTEGER NOT NULL,
    number INTEGER,
    grid INTEGER NOT NULL,
    position INTEGER,
    positionText TEXT NOT NULL,
    positionOrder INTEGER NOT NULL,
    points REAL NOT NULL,
    laps INTEGER NOT NULL,
    time TEXT,
    milliseconds INTEGER,
    fastestLap INTEGER,
    fastestLapTime TEXT,
    statusId INTEGER NOT NULL,
    rank INTEGER,
    FOREIGN KEY (raceId) REFERENCES races(raceId),
    FOREIGN KEY (driverId) REFERENCES drivers(driverId),
    FOREIGN KEY (constructorId) REFERENCES constructors(constructorId),
    FOREIGN KEY (statusId) REFERENCES status(statusId)
);

-- Qualifying results
CREATE TABLE qualifying (
    qualifyId INTEGER PRIMARY KEY,
    raceId INTEGER NOT NULL,
    driverId INTEGER NOT NULL,
    constructorId INTEGER NOT NULL,
    number INTEGER NOT NULL,
    position INTEGER NOT NULL,
    q1 TEXT,
    q2 TEXT,
    q3 TEXT,
    FOREIGN KEY (raceId) REFERENCES races(raceId),
    FOREIGN KEY (driverId) REFERENCES drivers(driverId),
    FOREIGN KEY (constructorId) REFERENCES constructors(constructorId)
);

-- ============================================================================
-- TIME-SERIES DATA (large tables)
-- ============================================================================

-- Lap times (largest table)
CREATE TABLE lap_times (
    raceId INTEGER NOT NULL,
    driverId INTEGER NOT NULL,
    lap INTEGER NOT NULL,
    position INTEGER,
    time TEXT,
    milliseconds INTEGER,
    PRIMARY KEY (raceId, driverId, lap),
    FOREIGN KEY (raceId) REFERENCES races(raceId),
    FOREIGN KEY (driverId) REFERENCES drivers(driverId)
);

-- Pit stops
CREATE TABLE pit_stops (
    raceId INTEGER NOT NULL,
    driverId INTEGER NOT NULL,
    stop INTEGER NOT NULL,
    lap INTEGER NOT NULL,
    time TEXT NOT NULL,
    duration TEXT,
    milliseconds INTEGER,
    PRIMARY KEY (raceId, driverId, stop),
    FOREIGN KEY (raceId) REFERENCES races(raceId),
    FOREIGN KEY (driverId) REFERENCES drivers(driverId)
);

-- ============================================================================
-- STANDINGS TABLES
-- ============================================================================

-- Driver championship standings
CREATE TABLE driver_standings (
    driverStandingsId INTEGER PRIMARY KEY,
    raceId INTEGER NOT NULL,
    driverId INTEGER NOT NULL,
    points REAL NOT NULL,
    position INTEGER,
    positionText TEXT,
    wins INTEGER NOT NULL,
    FOREIGN KEY (raceId) REFERENCES races(raceId),
    FOREIGN KEY (driverId) REFERENCES drivers(driverId)
);

-- Constructor championship standings
CREATE TABLE constructor_standings (
    constructorStandingsId INTEGER PRIMARY KEY,
    raceId INTEGER NOT NULL,
    constructorId INTEGER NOT NULL,
    points REAL NOT NULL,
    position INTEGER NOT NULL,
    positionText TEXT,
    wins INTEGER NOT NULL,
    FOREIGN KEY (raceId) REFERENCES races(raceId),
    FOREIGN KEY (constructorId) REFERENCES constructors(constructorId)
);

-- Constructor race results
CREATE TABLE constructor_results (
    constructorResultsId INTEGER PRIMARY KEY,
    raceId INTEGER NOT NULL,
    constructorId INTEGER NOT NULL,
    points REAL,
    status TEXT,
    FOREIGN KEY (raceId) REFERENCES races(raceId),
    FOREIGN KEY (constructorId) REFERENCES constructors(constructorId)
);

-- ============================================================================
-- SAFETY AND INCIDENT TABLES
-- ============================================================================

-- Red flag incidents (no foreign keys - free-form text)
CREATE TABLE red_flags (
    Race TEXT NOT NULL,
    Lap INTEGER,
    Resumed TEXT,
    Incident TEXT,
    Excluded TEXT
);

-- Safety car deployments (no foreign keys - free-form text)
CREATE TABLE safety_cars (
    Race TEXT NOT NULL,
    Cause TEXT,
    Deployed INTEGER,
    Retreated REAL,
    FullLaps INTEGER
);

-- Fatal accidents - drivers (no foreign keys - historical data)
CREATE TABLE fatal_accidents_drivers (
    Driver TEXT NOT NULL,
    Age INTEGER,
    "Date Of Accident" TEXT,
    Event TEXT,
    Car TEXT,
    Session TEXT
);

-- Fatal accidents - marshalls (no foreign keys - historical data)
CREATE TABLE fatal_accidents_marshalls (
    Name TEXT NOT NULL,
    Age INTEGER,
    "Date Of Accident" TEXT,
    Event TEXT
);

-- ============================================================================
-- ANALYTICAL INDEXES
-- ============================================================================

-- Results indexes for analytics
CREATE INDEX idx_results_driver_grid_position ON results(driverId, grid, position);
CREATE INDEX idx_results_race_driver ON results(raceId, driverId);
CREATE INDEX idx_results_constructor ON results(constructorId);
CREATE INDEX idx_results_position ON results(position);

-- Sprint results indexes
CREATE INDEX idx_sprint_results_race_driver ON sprint_results(raceId, driverId);
CREATE INDEX idx_sprint_results_constructor ON sprint_results(constructorId);

-- Lap times indexes for time-series analysis
CREATE INDEX idx_lap_times_race_driver ON lap_times(raceId, driverId, lap);
CREATE INDEX idx_lap_times_driver ON lap_times(driverId);

-- Pit stops indexes
CREATE INDEX idx_pit_stops_race_driver ON pit_stops(raceId, driverId);
CREATE INDEX idx_pit_stops_driver ON pit_stops(driverId);

-- Qualifying indexes
CREATE INDEX idx_qualifying_race_driver ON qualifying(raceId, driverId);
CREATE INDEX idx_qualifying_driver ON qualifying(driverId);

-- Driver standings indexes for championship tracking
CREATE INDEX idx_driver_standings_race_driver ON driver_standings(raceId, driverId);
CREATE INDEX idx_driver_standings_driver ON driver_standings(driverId);

-- Constructor standings indexes
CREATE INDEX idx_constructor_standings_race_constructor ON constructor_standings(raceId, constructorId);
CREATE INDEX idx_constructor_standings_constructor ON constructor_standings(constructorId);

-- Constructor results indexes
CREATE INDEX idx_constructor_results_race_constructor ON constructor_results(raceId, constructorId);

-- Races indexes
CREATE INDEX idx_races_year ON races(year);
CREATE INDEX idx_races_circuit ON races(circuitId);
CREATE INDEX idx_races_date ON races(date);
