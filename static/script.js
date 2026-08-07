let chart;
let activeHabitId = null;

async function fetchHabits() {
  const res = await fetch("/api/habits");
  const habits = await res.json();
  renderHabits(habits);
  fetchDashboard();
}

async function fetchDashboard() {
  const res = await fetch("/api/dashboard");
  const d = await res.json();

  document.getElementById("statTotal").textContent = d.total_habits;
  document.getElementById("statDoneToday").textContent = d.done_today;
  document.getElementById("statBestStreak").textContent = d.best_streak;
  document.getElementById("statWeek").textContent = d.week_completion_rate + "%";

  const heatmap = document.getElementById("heatmap");
  heatmap.innerHTML = "";
  d.heatmap.forEach((day) => {
    const col = document.createElement("div");
    col.className = "heatmap-col";

    const label = document.createElement("div");
    label.className = "heatmap-day-label";
    label.textContent = day.day;

    const cell = document.createElement("div");
    let cls = "missed";
    let letter = day.day[0];
    if (day.is_future) cls = "future";
    else if (day.done) cls = "done";
    cell.className = "heatmap-cell " + cls;
    cell.textContent = letter;

    col.appendChild(label);
    col.appendChild(cell);
    heatmap.appendChild(col);
  });
}

function renderHabits(habits) {
  const list = document.getElementById("habitList");
  list.innerHTML = "";
  habits.forEach((h) => {
    const card = document.createElement("div");
    card.className = "habit-card";
    card.onclick = (e) => {
      if (e.target.tagName !== "BUTTON") openDetail(h.id, h.name);
    };
    card.innerHTML = `
      <div>
        <div class="name">${h.name}</div>
        <div class="meta">${h.frequency} · streak ${h.current_streak} 🔥 · longest ${h.longest_streak}</div>
      </div>
      <div class="actions">
        <button class="btn-checkin ${h.checked_in_today ? "done" : ""}" onclick="checkin(${h.id})">
          ${h.checked_in_today ? "✓ Done" : "Check in"}
        </button>
        <button class="btn-delete" onclick="deleteHabit(${h.id})">Delete</button>
      </div>`;
    list.appendChild(card);
  });
}

async function createHabit() {
  const name = document.getElementById("habitName").value.trim();
  const frequency = document.getElementById("habitFreq").value;
  if (!name) return;
  await fetch("/api/habits", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, frequency }),
  });
  document.getElementById("habitName").value = "";
  fetchHabits();
}

async function checkin(id) {
  await fetch(`/api/habits/${id}/checkin`, { method: "POST" });
  fetchHabits();
  if (activeHabitId === id) openDetail(id);
}

async function deleteHabit(id) {
  await fetch(`/api/habits/${id}`, { method: "DELETE" });
  if (activeHabitId === id) closeDetail();
  fetchHabits();
}

async function openDetail(id, name) {
  activeHabitId = id;
  document.getElementById("detail").classList.remove("hidden");
  document.getElementById("detailName").textContent = name || "";

  const statsRes = await fetch(`/api/habits/${id}/stats`);
  const stats = await statsRes.json();
  document.getElementById("detailName").textContent = stats.habit.name;
  document.getElementById("currentStreak").textContent = stats.current_streak;
  document.getElementById("longestStreak").textContent = stats.longest_streak;
  document.getElementById("completionRate").textContent = Math.round(stats.completion_rate * 100) + "%";

  const labels = stats.history.map((d) => d.date.slice(5));
  const data = stats.history.map((d) => d.done);

  if (chart) chart.destroy();
  chart = new Chart(document.getElementById("progressChart"), {
    type: "bar",
    data: {
      labels,
      datasets: [{ label: "Completed", data, backgroundColor: "#6c5ce7" }],
    },
    options: {
      scales: {
        y: { min: 0, max: 1, ticks: { stepSize: 1 }, grid: { color: "#2b2d36" } },
        x: { grid: { display: false } },
      },
      plugins: { legend: { display: false } },
    },
  });

  const sugRes = await fetch(`/api/habits/${id}/suggestions`);
  const sug = await sugRes.json();
  document.getElementById("suggestionBox").textContent = "💡 " + sug.suggestion;
}

function closeDetail() {
  activeHabitId = null;
  document.getElementById("detail").classList.add("hidden");
}

fetchHabits();
