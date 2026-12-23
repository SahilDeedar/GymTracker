CREATE TABLE IF NOT EXISTS exercises (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    muscle_group TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS workouts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    workout_date TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sets(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workout_id INTEGER NOT NULL,
    exercise_id INTEGER NOT NULL,
    weight REAL NOT NULL,
    reps INTEGER NOT NULL
);

-- to add or remove exercises in the future
INSERT OR IGNORE INTO exercises (name, muscle_group) VALUES
 ('Bench Press', 'Chest'),
 ('Incline Chest Press', 'Chest'),
 ('Shoulder Press', 'Shoulder'),
 ('Lateral Raises', 'Shoulder'),
 ('Tricep Push Down', 'Tricep'),
 ('Overhead Tricep Extension', 'Tricep');
