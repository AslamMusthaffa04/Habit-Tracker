# Habit Tracker

Flask + SQLite backend, vanilla JS + Chart.js frontend.

## Features
- Track daily/weekly habits (create, delete)
- Check in per day
- Progress charts (last 30 days, via Chart.js)
- Streak calculation (current + longest, server-computed)
- Statistics dashboard: total habits, done today, best streak, this week's completion %
- Weekly heatmap: Mon-Sun view of which days at least one habit was completed
- Bonus: rule-based "AI coaching" tip per habit
- Bonus: personalized suggestion text changes based on streak length & completion rate

## Run it
```bash
pip install -r requirements.txt
python3 app.py
# open http://localhost:5050
```

## Architecture
Browser (HTML/JS + Chart.js) → REST/JSON → Flask app.py → SQLite (habit_tracker.db)

- `GET  /api/habits` — list habits + live streaks
- `POST /api/habits` — create habit
- `DELETE /api/habits/<id>` — delete habit
- `POST /api/habits/<id>/checkin` — mark done for a date
- `GET  /api/habits/<id>/stats` — streaks + 30-day history for charting
- `GET  /api/habits/<id>/suggestions` — bonus AI coaching tip
- `GET  /api/dashboard` — total habits, done today, best streak, this-week %, and the Mon-Sun heatmap

`sample_output.txt` contains a captured run of the API (seeded with a 9-day
streak habit and a sparse habit) showing correct streak math, chart data,
and coaching suggestions.
