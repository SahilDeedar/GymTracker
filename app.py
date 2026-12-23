import json
import sqlite3
from datetime import date
from flask import Flask, Response, redirect, render_template, request

app = Flask(__name__)


def connect_db():
    # Creates or opens our SQLite database file
    return sqlite3.connect("gym.db")


def setup_db():
    db = connect_db()
    with open("schema.sql") as file:
        db.executescript(file.read())
    db.commit()
    db.close()


@app.route("/")
def index():
    db = connect_db()
    exercises = db.execute(
        "SELECT id, name, muscle_group FROM exercises ORDER BY name"
    ).fetchall()
    workouts = db.execute(
        "SELECT id, title, workout_date FROM workouts ORDER BY id DESC"
    ).fetchall()
    db.close()

    today = date.today().isoformat()
    return render_template(
        "index.html",
        exercises=exercises,
        workouts=workouts,
        today=today,
    )


@app.route("/add_workout", methods=["POST"])
def add_workout():
    title = (request.form.get("title") or "").strip()
    workout_date = request.form.get("workout_date")

    if not title:
        return redirect("/")

    db = connect_db()
    db.execute(
        "INSERT INTO workouts (title, workout_date) VALUES (?, ?)",
        (title, workout_date),
    )
    db.commit()
    db.close()
    return redirect("/")


@app.route("/add_exercise", methods=["POST"])
def add_exercise():
    name = (request.form.get("name") or "").strip()
    muscle_group = (request.form.get("muscle_group") or "").strip() or "Other"

    if not name:
        return redirect("/")

    db = connect_db()
    db.execute(
        "INSERT OR IGNORE INTO exercises (name, muscle_group) VALUES (?, ?)",
        (name, muscle_group),
    )
    db.commit()
    db.close()
    return redirect("/")


@app.route("/workout/<int:workout_id>")
def workout_detail(workout_id):
    db = connect_db()
    workout = db.execute(
        "SELECT id, title, workout_date FROM workouts WHERE id = ?",
        (workout_id,),
    ).fetchone()

    if workout is None:
        db.close()
        return redirect("/")

    exercises = db.execute(
        "SELECT id, name, muscle_group FROM exercises ORDER BY name"
    ).fetchall()

    sets = db.execute(
        """
        SELECT sets.id, exercises.name, sets.weight, sets.reps
        FROM sets
        JOIN exercises ON sets.exercise_id = exercises.id
        WHERE sets.workout_id = ?
        ORDER BY sets.id ASC
        """,
        (workout_id,),
    ).fetchall()

    db.close()
    return render_template(
        "workout.html",
        workout=workout,
        exercises=exercises,
        sets=sets,
    )


@app.route("/workout/<int:workout_id>/add_set", methods=["POST"])
def add_set(workout_id):
    exercise_id_raw = request.form.get("exercise_id")
    weight_raw = request.form.get("weight")
    reps_raw = request.form.get("reps")

    try:
        exercise_id = int(exercise_id_raw)
        weight = float(weight_raw)
        reps = int(reps_raw)
    except (TypeError, ValueError):
        return redirect(f"/workout/{workout_id}")

    if weight < 0 or reps <= 0:
        return redirect(f"/workout/{workout_id}")

    db = connect_db()
    workout = db.execute("SELECT id FROM workouts WHERE id = ?", (workout_id,)).fetchone()
    if workout is None:
        db.close()
        return redirect("/")

    db.execute(
        "INSERT INTO sets (workout_id, exercise_id, weight, reps) VALUES (?, ?, ?, ?)",
        (workout_id, exercise_id, weight, reps),
    )
    db.commit()
    db.close()
    return redirect(f"/workout/{workout_id}")


@app.route("/delete_set/<int:set_id>", methods=["POST"])
def delete_set(set_id):
    workout_id = request.form.get("workout_id")

    db = connect_db()
    db.execute("DELETE FROM sets WHERE id = ?", (set_id,))
    db.commit()
    db.close()

    if workout_id:
        return redirect(f"/workout/{workout_id}")
    return redirect("/")


@app.route("/history")
def history():
    db = connect_db()

    workouts = db.execute(
        """
        SELECT
            workouts.id,
            workouts.title,
            workouts.workout_date,
            COUNT(sets.id) AS set_count,
            COALESCE(SUM(sets.weight * sets.reps), 0) AS total_volume
        FROM workouts
        LEFT JOIN sets ON workouts.id = sets.workout_id
        GROUP BY workouts.id
        ORDER BY workouts.workout_date DESC, workouts.id DESC
        """
    ).fetchall()

    db.close()
    return render_template("history.html", workouts=workouts)


@app.route("/delete_workout/<int:workout_id>", methods=["POST"])
def delete_workout(workout_id):
    db = connect_db()

    db.execute("DELETE FROM sets WHERE workout_id = ?", (workout_id,))
    db.execute("DELETE FROM workouts WHERE id = ?", (workout_id,))
    db.commit()
    db.close()

    return redirect("/history")


@app.route("/repeat_workout/<int:workout_id>", methods=["POST"])
def repeat_workout(workout_id):
    today = date.today().isoformat()
    db = connect_db()

    original = db.execute(
        "SELECT title FROM workouts WHERE id = ?",
        (workout_id,),
    ).fetchone()

    if original is None:
        db.close()
        return redirect("/history")

    cursor = db.execute(
        "INSERT INTO workouts (title, workout_date) VALUES (?, ?)",
        (original[0], today),
    )
    new_workout_id = cursor.lastrowid

    old_sets = db.execute(
        "SELECT exercise_id, weight, reps FROM sets WHERE workout_id = ? ORDER BY id ASC",
        (workout_id,),
    ).fetchall()

    for s in old_sets:
        db.execute(
            "INSERT INTO sets (workout_id, exercise_id, weight, reps) VALUES (?, ?, ?, ?)",
            (new_workout_id, s[0], s[1], s[2]),
        )

    db.commit()
    db.close()

    return redirect(f"/workout/{new_workout_id}")


@app.route("/progress")
def progress():
    db = connect_db()
    exercises = db.execute(
        "SELECT id, name, muscle_group FROM exercises ORDER BY name"
    ).fetchall()

    if not exercises:
        db.close()
        return render_template(
            "progress.html",
            exercises=[],
            selected_id=None,
            max_weight=0,
            best_volume=0,
            best_e1rm=0,
            dates=[],
            volumes=[],
        )

    selected_id = request.args.get("exercise_id", type=int)
    if selected_id is None:
        selected_id = exercises[0][0]

    rows = db.execute(
        """
        SELECT workouts.workout_date, sets.weight, sets.reps
        FROM sets
        JOIN workouts ON sets.workout_id = workouts.id
        WHERE sets.exercise_id = ?
        ORDER BY workouts.workout_date ASC, sets.id ASC
        """,
        (selected_id,),
    ).fetchall()
    db.close()

    max_weight = 0
    best_e1rm = 0
    volume_by_date = {}

    for workout_date, weight, reps in rows:
        if weight > max_weight:
            max_weight = weight

        e1rm = round(weight * (1 + reps / 30), 1)
        if e1rm > best_e1rm:
            best_e1rm = e1rm

        volume_by_date[workout_date] = volume_by_date.get(workout_date, 0) + (weight * reps)

    dates = list(volume_by_date.keys())
    volumes = [round(volume_by_date[d], 1) for d in dates]
    best_volume = max(volumes) if volumes else 0

    return render_template(
        "progress.html",
        exercises=exercises,
        selected_id=selected_id,
        max_weight=max_weight,
        best_volume=best_volume,
        best_e1rm=best_e1rm,
        dates=dates,
        volumes=volumes,
    )


@app.route("/export")
def export_data():
    db = connect_db()

    exercises = db.execute("SELECT id, name, muscle_group FROM exercises ORDER BY id").fetchall()
    workouts = db.execute("SELECT id, title, workout_date FROM workouts ORDER BY id").fetchall()
    sets = db.execute(
        "SELECT id, workout_id, exercise_id, weight, reps FROM sets ORDER BY id"
    ).fetchall()
    db.close()

    payload = {
        "exercises": [
            {"id": r[0], "name": r[1], "muscle_group": r[2]} for r in exercises
        ],
        "workouts": [
            {"id": r[0], "title": r[1], "workout_date": r[2]} for r in workouts
        ],
        "sets": [
            {"id": r[0], "workout_id": r[1], "exercise_id": r[2], "weight": r[3], "reps": r[4]}
            for r in sets
        ],
    }

    return Response(
        json.dumps(payload, indent=2),
        mimetype="application/json",
        headers={"Content-Disposition": "attachment; filename=gym_backup.json"},
    )


@app.route("/import", methods=["POST"])
def import_data():
    upload = request.files.get("backup_file")
    if not upload or upload.filename == "":
        return redirect("/history")

    try:
        data = json.load(upload)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return redirect("/history")

    if not isinstance(data, dict):
        return redirect("/history")

    db = connect_db()

    for ex in data.get("exercises", []):
        name = str(ex.get("name", "")).strip()
        group = str(ex.get("muscle_group", "Other")).strip() or "Other"
        if name:
            db.execute(
                "INSERT OR IGNORE INTO exercises (name, muscle_group) VALUES (?, ?)",
                (name, group),
            )

    for w in data.get("workouts", []):
        title = str(w.get("title", "")).strip()
        w_date = str(w.get("workout_date", "")).strip()
        if title and w_date:
            db.execute(
                "INSERT INTO workouts (title, workout_date) VALUES (?, ?)",
                (title, w_date),
            )

    db.commit()
    db.close()
    return redirect("/history")


if __name__ == "__main__":
    setup_db()
    app.run(debug=True)
