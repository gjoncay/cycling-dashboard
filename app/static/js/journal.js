// Journal: ride list (left) + dual-pane markdown editor (right).
let activities = [];
let currentId = null;

function fmtDate(s) {
  if (!s) return "";
  return new Date(s).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}
function toast(msg) {
  let t = document.getElementById("toast");
  if (!t) { t = document.createElement("div"); t.id = "toast"; t.className = "toast"; document.body.appendChild(t); }
  t.textContent = msg; t.classList.add("show");
  setTimeout(() => t.classList.remove("show"), 1800);
}

function renderList() {
  const wrap = document.getElementById("ride-rows");
  if (!activities.length) {
    wrap.innerHTML = `<div class="empty" style="padding:30px 16px;">No rides yet. Sync from Settings.</div>`;
    return;
  }
  wrap.innerHTML = activities.map((a) => {
    const tag = a.is_offroad
      ? `<span class="sport-tag tag-mtb">MTB</span>`
      : `<span class="sport-tag tag-road">ROAD</span>`;
    const note = a.has_note ? ` <span class="note-dot" title="Has journal entry">●</span>` : "";
    return `<div class="ride-row ${a.activity_id === currentId ? "is-active" : ""}" data-id="${a.activity_id}">
      <div>
        <div class="rr-name">${a.name.replace(/</g, "&lt;")}${note}</div>
        <div class="rr-meta">${fmtDate(a.start_date)} · ${tag}</div>
      </div>
      <div class="rr-dist">${a.miles.toFixed(1)} mi</div>
    </div>`;
  }).join("");

  wrap.querySelectorAll(".ride-row").forEach((row) =>
    row.addEventListener("click", () => openRide(Number(row.dataset.id))));
}

async function openRide(id) {
  currentId = id;
  renderList();
  const a = activities.find((x) => x.activity_id === id);
  const note = await (await fetch(`/api/journal/${id}`)).json();

  const tpl = document.getElementById("editor-tpl").content.cloneNode(true);
  const editor = document.getElementById("editor");
  editor.innerHTML = "";
  editor.appendChild(tpl);

  editor.querySelector('[data-bind="name"]').textContent = a.name;
  editor.querySelector('[data-bind="meta"]').textContent =
    `${fmtDate(a.start_date)}  ·  ${a.miles.toFixed(1)} mi  ·  ${Math.round(a.feet).toLocaleString()} ft  ·  ${a.hours.toFixed(1)} hrs  ·  ${a.is_offroad ? "Mountain" : "Road"}`;

  const fWeather = editor.querySelector("#f-weather");
  const fNotes = editor.querySelector("#f-notes");
  const fFront = editor.querySelector("#f-psi-front");
  const fRear = editor.querySelector("#f-psi-rear");
  const fSusp = editor.querySelector("#f-susp");
  const preview = editor.querySelector("#notes-preview");

  fWeather.value = note.ride_conditions_weather || "";
  fNotes.value = note.notes_markdown || "";
  fFront.value = note.tire_pressure_front ?? "";
  fRear.value = note.tire_pressure_rear ?? "";
  fSusp.value = note.suspension_settings || "";

  const renderPreview = () => {
    preview.innerHTML = fNotes.value.trim()
      ? marked.parse(fNotes.value)
      : "<em>Nothing written yet.</em>";
  };
  fNotes.addEventListener("input", renderPreview);
  renderPreview();

  editor.querySelector("#save-note").addEventListener("click", async () => {
    const body = {
      ride_conditions_weather: fWeather.value || null,
      notes_markdown: fNotes.value || null,
      tire_pressure_front: fFront.value ? Number(fFront.value) : null,
      tire_pressure_rear: fRear.value ? Number(fRear.value) : null,
      suspension_settings: fSusp.value || null,
    };
    const r = await fetch(`/api/journal/${id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (r.ok) {
      toast("Journal saved");
      a.has_note = true;
      renderList();
    } else {
      toast("Save failed");
    }
  });
}

(async function init() {
  activities = await (await fetch("/api/activities")).json();
  renderList();
  // deep-link from heatmap popup: /journal?ride=<id>
  const wanted = Number(new URLSearchParams(location.search).get("ride"));
  if (wanted && activities.some((a) => a.activity_id === wanted)) openRide(wanted);
})();
