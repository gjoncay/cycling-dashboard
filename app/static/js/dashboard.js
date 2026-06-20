// Dashboard: metric cards + two trend charts, driven by period/sport toggles.
const PINE = "#58855f", TAN = "#e0882f", GRID = "rgba(0,0,0,.06)", MUT = "#8a8072";
let state = { period: "week", sport: "all" };
let milesChart, elevChart;

async function loadStats() {
  const r = await fetch(`/api/stats?period=${state.period}&sport=${state.sport}`);
  const d = await r.json();
  document.getElementById("m-miles").textContent = d.miles.toFixed(1);
  document.getElementById("m-feet").textContent = Math.round(d.feet).toLocaleString();
  document.getElementById("m-hours").textContent = d.hours.toFixed(1);
  document.getElementById("m-miles-sub").textContent =
    `${d.rides} ride${d.rides === 1 ? "" : "s"} this ${state.period}`;
}

function baseOpts(yLabel) {
  return {
    responsive: true, maintainAspectRatio: false,
    plugins: { legend: { display: false } },
    scales: {
      x: { grid: { display: false }, ticks: { color: MUT, font: { size: 11 } } },
      y: { grid: { color: GRID }, ticks: { color: MUT, font: { size: 11 } },
           title: { display: true, text: yLabel, color: MUT, font: { size: 11 } } },
    },
  };
}

async function loadTrends() {
  const r = await fetch(`/api/trends?sport=${state.sport}`);
  const d = await r.json();

  const mCtx = document.getElementById("chart-miles");
  const grad = mCtx.getContext("2d").createLinearGradient(0, 0, 0, 200);
  grad.addColorStop(0, "rgba(88,133,95,.35)");
  grad.addColorStop(1, "rgba(88,133,95,0)");

  if (milesChart) milesChart.destroy();
  milesChart = new Chart(mCtx, {
    type: "line",
    data: { labels: d.labels, datasets: [{
      data: d.cumulative_miles, borderColor: PINE, backgroundColor: grad,
      fill: true, tension: .35, borderWidth: 2.5, pointRadius: 0, pointHoverRadius: 4,
    }] },
    options: baseOpts("cumulative mi"),
  });

  if (elevChart) elevChart.destroy();
  elevChart = new Chart(document.getElementById("chart-elev"), {
    type: "bar",
    data: { labels: d.labels, datasets: [{
      data: d.elevation_feet, backgroundColor: TAN, borderRadius: 4, maxBarThickness: 26,
    }] },
    options: baseOpts("feet"),
  });
}

// ---- Power & wattage tables -------------------------------------------
const esc = (s) => String(s).replace(/</g, "&lt;");
function fmtDate(s) {
  if (!s) return "";
  return new Date(s).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}
let pwrPeriod = "all";

async function loadPower() {
  const d = await (await fetch(`/api/power?period=${pwrPeriod}`)).json();
  const hint = document.getElementById("pwr-hint");
  if (!d.has_power) {
    hint.style.display = "";
    hint.innerHTML = "No wattage recorded for this period. If your rides used a power meter, run a <strong>Full re-sync</strong> in Settings to backfill power data into older rides.";
  } else {
    hint.style.display = "none";
  }

  const recDefs = [
    ["Max power", d.records.max_watts, "W"],
    ["Weighted avg (NP)", d.records.weighted_average_watts, "W"],
    ["Best avg power", d.records.average_watts, "W"],
    ["Most work", d.records.kilojoules, "kJ"],
  ];
  document.getElementById("pwr-records").innerHTML =
    `<tr><th>Metric</th><th class="num">Best</th><th>Ride</th></tr>` +
    recDefs.map(([label, rec, unit]) => {
      if (!rec) return `<tr><td>${label}</td><td class="num muted">—</td><td class="muted">no data</td></tr>`;
      return `<tr>
        <td>${label}</td>
        <td class="num big">${rec.value.toLocaleString()} <span class="muted">${unit}</span></td>
        <td><span class="ride-name">${esc(rec.name)}</span><div class="muted">${fmtDate(rec.date)}</div></td>
      </tr>`;
    }).join("");

  const top = d.top_rides;
  document.getElementById("pwr-top").innerHTML =
    `<tr><th>Date</th><th>Ride</th><th class="num">Avg</th><th class="num">NP</th><th class="num">Max</th></tr>` +
    (top.length
      ? top.map((r) => {
          const tag = r.is_offroad
            ? `<span class="pwr-tag tag-mtb">MTB</span>`
            : `<span class="pwr-tag tag-road">ROAD</span>`;
          return `<tr>
            <td class="muted">${fmtDate(r.start_date)}</td>
            <td><span class="ride-name">${esc(r.name)}</span>${tag}</td>
            <td class="num">${r.average_watts ?? "—"}</td>
            <td class="num">${r.weighted_average_watts ?? "—"}</td>
            <td class="num">${r.max_watts ?? "—"}</td>
          </tr>`;
        }).join("")
      : `<tr><td colspan="5" class="muted">No power rides in this period.</td></tr>`);
}

function wireToggle(id, key) {
  document.querySelectorAll(`#${id} button`).forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(`#${id} button`).forEach((b) => b.classList.remove("is-active"));
      btn.classList.add("is-active");
      state[key] = btn.dataset[key];
      loadStats();
      if (key === "sport") loadTrends();
    });
  });
}

document.querySelectorAll("#pwr-toggle button").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#pwr-toggle button").forEach((b) => b.classList.remove("is-active"));
    btn.classList.add("is-active");
    pwrPeriod = btn.dataset.pp;
    loadPower();
  });
});

wireToggle("period-toggle", "period");
wireToggle("sport-toggle", "sport");
loadStats();
loadTrends();
loadPower();
