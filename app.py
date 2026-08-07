"""
Habit Tracker — Backend (Flask + SQLite)
------------------------------------------------
Architecture:
    Browser (Chart.js UI)  <--REST/JSON-->  Flask App  <-->  SQLite (habit_tracker.db)

Endpoints:
    GET    /api/habits                 -> list all habits with current streak
    POST   /api/habits                 -> create a habit  {name, frequency}
    DELETE /api/habits/<id>            -> delete a habit
    POST   /api/habits/<id>/checkin    -> mark habit done for a date (default: today)
    GET    /api/habits/<id>/stats      -> streak, longest streak, completion history (for charts)
    GET    /api/habits/<id>/suggestions-> rule-based "AI coaching" suggestion (bonus feature)
"""

import sqlite3
from datetime import date, timedelta, datetime
from flask import Flask, jsonify, request, g, render_template

DB_PATH = "habit_tracker.db"
app = Flask(__name__)


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DB_PATH)
    db.execute(
        """CREATE TABLE IF NOT EXISTS habits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            frequency TEXT NOT NULL DEFAULT 'daily',
            created_at TEXT NOT NULL
        )"""
    )
    db.execute(
        """CREATE TABLE IF NOT EXISTS checkins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            habit_id INTEGER NOT NULL,
            checkin_date TEXT NOT NULL,
            UNIQUE(habit_id, checkin_date),
            FOREIGN KEY(habit_id) REFERENCES habits(id) ON DELETE CASCADE
        )"""
    )
    db.commit()
    db.close()


# ---------------------------------------------------------------------------
# Core logic
# ---------------------------------------------------------------------------
def calculate_streaks(dates_set):
    """Given a set of date objects the habit was completed on,
    return (current_streak, longest_streak)."""
    if not dates_set:
        return 0, 0

    longest = current = 1
    sorted_dates = sorted(dates_set)
    for i in range(1, len(sorted_dates)):
        if (sorted_dates[i] - sorted_dates[i - 1]).days == 1:
            current += 1
        else:
            current = 1
        longest = max(longest, current)

    # current streak must be anchored at today or yesterday to still be "alive"
    today = date.today()
    current_streak = 0
    cursor = today
    if cursor not in dates_set:
        cursor -= timedelta(days=1)  # allow "not yet checked in today"
    while cursor in dates_set:
        current_streak += 1
        cursor -= timedelta(days=1)

    return current_streak, longest


def rule_based_suggestion(name, current_streak, completion_rate):
    """Bonus feature: lightweight heuristic 'AI coach'.
    (No external LLM call required — deterministic rules keep the demo
    self-contained; swap this function for an LLM API call in production.)"""
    if current_streak == 0 and completion_rate < 0.3:
        return f"You've been away from '{name}' for a while. Try a tiny version today — even 2 minutes restarts momentum."
    if current_streak >= 7:
        return f"{current_streak}-day streak on '{name}'! You're building real momentum — consider a small reward to reinforce it."
    if 0 < current_streak < 7:
        return f"Good start on '{name}'. Habits become automatic around day 21 — keep the streak alive one more day."
    if completion_rate >= 0.8:
        return f"'{name}' is highly consistent ({completion_rate*100:.0f}%). You could stack a new habit right after it."
    return f"Try anchoring '{name}' to an existing routine (e.g. right after breakfast) to boost consistency."


# ---------------------------------------------------------------------------
# Routes — pages
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


# ---------------------------------------------------------------------------
# Routes — API
# ---------------------------------------------------------------------------
@app.route("/api/habits", methods=["GET"])
def list_habits():
    db = get_db()
    habits = db.execute("SELECT * FROM habits ORDER BY created_at DESC").fetchall()
    result = []
    for h in habits:
        rows = db.execute(
            "SELECT checkin_date FROM checkins WHERE habit_id = ?", (h["id"],)
        ).fetchall()
        dates_set = {datetime.strptime(r["checkin_date"], "%Y-%m-%d").date() for r in rows}
        current, longest = calculate_streaks(dates_set)
        result.append(
            {
                "id": h["id"],
                "name": h["name"],
                "frequency": h["frequency"],
                "current_streak": current,
                "longest_streak": longest,
                "total_checkins": len(dates_set),
                "checked_in_today": date.today() in dates_set,
            }
        )
    return jsonify(result)


@app.route("/api/habits", methods=["POST"])
def create_habit():
    data = request.get_json(force=True)
    name = (data.get("name") or "").strip()
    frequency = data.get("frequency", "daily")
    if not name:
        return jsonify({"error": "name is required"}), 400
    db = get_db()
    cur = db.execute(
        "INSERT INTO habits (name, frequency, created_at) VALUES (?, ?, ?)",
        (name, frequency, datetime.now().isoformat()),
    )
    db.commit()
    return jsonify({"id": cur.lastrowid, "name": name, "frequency": frequency}), 201


@app.route("/api/habits/<int:habit_id>", methods=["DELETE"])
def delete_habit(habit_id):
    db = get_db()
    db.execute("DELETE FROM checkins WHERE habit_id = ?", (habit_id,))
    db.execute("DELETE FROM habits WHERE id = ?", (habit_id,))
    db.commit()
    return jsonify({"deleted": habit_id})


@app.route("/api/habits/<int:habit_id>/checkin", methods=["POST"])
def checkin(habit_id):
    data = request.get_json(silent=True) or {}
    checkin_date = data.get("date", date.today().isoformat())
    db = get_db()
    try:
        db.execute(
            "INSERT INTO checkins (habit_id, checkin_date) VALUES (?, ?)",
            (habit_id, checkin_date),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify({"message": "already checked in for this date"}), 200
    return jsonify({"habit_id": habit_id, "date": checkin_date}), 201


@app.route("/api/habits/<int:habit_id>/stats", methods=["GET"])
def stats(habit_id):
    db = get_db()
    habit = db.execute("SELECT * FROM habits WHERE id = ?", (habit_id,)).fetchone()
    if not habit:
        return jsonify({"error": "not found"}), 404

    rows = db.execute(
        "SELECT checkin_date FROM checkins WHERE habit_id = ? ORDER BY checkin_date",
        (habit_id,),
    ).fetchall()
    dates_set = {datetime.strptime(r["checkin_date"], "%Y-%m-%d").date() for r in rows}
    current, longest = calculate_streaks(dates_set)

    # last 30 days series for the progress chart
    today = date.today()
    last_30 = []
    for i in range(29, -1, -1):
        d = today - timedelta(days=i)
        last_30.append({"date": d.isoformat(), "done": 1 if d in dates_set else 0})

    days_since_created = max(
        (today - datetime.fromisoformat(habit["created_at"]).date()).days + 1, 1, len(dates_set)
    )
    completion_rate = round(min(len(dates_set) / days_since_created, 1.0), 2)

    return jsonify(
        {
            "habit": {"id": habit["id"], "name": habit["name"], "frequency": habit["frequency"]},
            "current_streak": current,
            "longest_streak": longest,
            "completion_rate": completion_rate,
            "history": last_30,
        }
    )


@app.route("/api/dashboard", methods=["GET"])
def dashboard():
    """Powers the Statistics cards + Weekly Heatmap on the homepage."""
    db = get_db()
    habits = db.execute("SELECT * FROM habits").fetchall()
    today = date.today()

    total_habits = len(habits)
    done_today = 0
    best_streak = 0

    # Monday -> Sunday of the current week
    week_start = today - timedelta(days=today.weekday())  # Monday
    week_days = [week_start + timedelta(days=i) for i in range(7)]
    per_day_checkins = {d: 0 for d in week_days}

    for h in habits:
        rows = db.execute(
            "SELECT checkin_date FROM checkins WHERE habit_id = ?", (h["id"],)
        ).fetchall()
        dates_set = {datetime.strptime(r["checkin_date"], "%Y-%m-%d").date() for r in rows}

        if today in dates_set:
            done_today += 1

        _, longest = calculate_streaks(dates_set)
        best_streak = max(best_streak, longest)

        for d in week_days:
            if d in dates_set:
                per_day_checkins[d] += 1

    # "This Week" = % of (habit x day) slots completed, for days that have already happened
    days_elapsed = sum(1 for d in week_days if d <= today)
    possible = max(total_habits * days_elapsed, 1)
    done_this_week = sum(per_day_checkins.values())
    week_completion_rate = round(min(done_this_week / possible, 1.0) * 100)

    day_labels = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
    heatmap = []
    for label, d in zip(day_labels, week_days):
        heatmap.append(
            {
                "day": label,
                "date": d.isoformat(),
                "done": per_day_checkins[d] > 0,
                "is_future": d > today,
            }
        )

    return jsonify(
        {
            "total_habits": total_habits,
            "done_today": done_today,
            "best_streak": best_streak,
            "week_completion_rate": week_completion_rate,
            "heatmap": heatmap,
        }
    )


@app.route("/api/habits/<int:habit_id>/suggestions", methods=["GET"])
def suggestions(habit_id):
    db = get_db()
    habit = db.execute("SELECT * FROM habits WHERE id = ?", (habit_id,)).fetchone()
    if not habit:
        return jsonify({"error": "not found"}), 404
    rows = db.execute(
        "SELECT checkin_date FROM checkins WHERE habit_id = ?", (habit_id,)
    ).fetchall()
    dates_set = {datetime.strptime(r["checkin_date"], "%Y-%m-%d").date() for r in rows}
    current, _ = calculate_streaks(dates_set)
    today = date.today()
    days_since_created = max(
        (today - datetime.fromisoformat(habit["created_at"]).date()).days + 1, 1, len(dates_set)
    )
    completion_rate = min(len(dates_set) / days_since_created, 1.0)
    tip = rule_based_suggestion(habit["name"], current, completion_rate)
    return jsonify({"habit": habit["name"], "suggestion": tip})


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5050, debug=True)
