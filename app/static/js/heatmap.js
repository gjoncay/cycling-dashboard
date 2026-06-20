// Heatmap: dark CARTO canvas + glowing decoded Strava polylines.
// Road/paved => pine green, off-road/trail => desert tan (matches dashboard).
const PINE = "#58855f", TAN = "#e0882f";

const map = L.map("map", { zoomControl: true, attributionControl: true, preferCanvas: true })
  .setView([39.8, -98.6], 4);

// OpenTopoMap: open-source terrain with contour lines + SRTM hillshading,
// so elevation changes are visible behind the routes.
L.tileLayer(
  "https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png",
  {
    attribution: 'Map data &copy; OpenStreetMap contributors, SRTM · style &copy; OpenTopoMap (CC-BY-SA) · routes &copy; Strava',
    subdomains: "abc", maxZoom: 17,
  }
).addTo(map);

let state = { sport: "all" };
const layer = L.layerGroup().addTo(map);
let activities = [];

function fmtDate(s) {
  if (!s) return "";
  return new Date(s).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

function passesFilter(a) {
  if (state.sport === "all") return true;
  if (state.sport === "Ride") return a.sport_type === "Ride";
  return a.is_offroad; // Mountain toggle => any off-road type
}

function render() {
  layer.clearLayers();
  const bounds = [];

  activities.filter(passesFilter).forEach((a) => {
    const pts = window.decodePolyline(a.summary_polyline);
    if (pts.length < 2) return;
    const color = a.is_offroad ? TAN : PINE;

    // dark casing for contrast on the light terrain map, then bright color core
    L.polyline(pts, { color: "#1c1e1c", weight: 5.5, opacity: 0.55, lineCap: "round", lineJoin: "round" }).addTo(layer);
    const line = L.polyline(pts, { color, weight: 3, opacity: 1, lineCap: "round", lineJoin: "round" }).addTo(layer);

    line.bindPopup(`
      <div class="route-popup">
        <h4>${a.name.replace(/</g, "&lt;")}</h4>
        <div class="pstat">${a.miles.toFixed(1)} mi · ${Math.round(a.feet).toLocaleString()} ft · ${a.hours.toFixed(1)} hrs</div>
        <div class="pstat">${fmtDate(a.start_date)} · ${a.is_offroad ? "Trail" : "Paved"}</div>
        <a href="/journal?ride=${a.activity_id}">Open journal entry →</a>
      </div>`);
    pts.forEach((p) => bounds.push(p));
  });

  if (bounds.length) map.fitBounds(bounds, { padding: [40, 40], maxZoom: 13 });
}

const legend = L.control({ position: "bottomright" });
legend.onAdd = function () {
  const div = L.DomUtil.create("div", "map-legend");
  div.innerHTML = `
    <div class="row"><i class="glow-road"></i> Paved · Road</div>
    <div class="row"><i class="glow-mtb"></i> Trail · Mountain</div>`;
  return div;
};
legend.addTo(map);

document.querySelectorAll("#sport-toggle button").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#sport-toggle button").forEach((b) => b.classList.remove("is-active"));
    btn.classList.add("is-active");
    state.sport = btn.dataset.sport;
    render();
  });
});

(async function init() {
  const r = await fetch("/api/activities");
  activities = await r.json();
  render();
})();
