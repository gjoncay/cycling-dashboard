// Settings: sync buttons + live activity count.
async function refreshCount() {
  const el = document.getElementById("act-count");
  if (!el) return;
  const d = await (await fetch("/api/status")).json();
  el.textContent = d.activity_count.toLocaleString();
}

async function sync(full) {
  const status = document.getElementById("sync-status");
  const btns = document.querySelectorAll("#sync-btn, #resync-btn");
  btns.forEach((b) => (b.disabled = true));
  if (status) status.textContent = full ? "Full re-sync running… this can take a moment." : "Syncing new rides…";
  try {
    const r = await fetch(`/api/sync?full=${full ? "true" : "false"}`, { method: "POST" });
    const d = await r.json();
    if (r.ok) {
      let msg = `Synced <strong>${d.synced}</strong> rides. <span id="act-count">${d.total.toLocaleString()}</span> activities stored.`;
      if (d.rate_limited) msg += ` <em>Hit Strava's rate limit — wait ~15 min and sync again to finish.</em>`;
      if (status) status.innerHTML = msg;
    } else {
      if (status) status.textContent = d.detail || "Sync failed. Check your connection and try again.";
    }
  } catch (e) {
    if (status) status.textContent = "Sync failed — network error.";
  } finally {
    btns.forEach((b) => (b.disabled = false));
  }
}

document.getElementById("sync-btn")?.addEventListener("click", () => sync(false));
document.getElementById("resync-btn")?.addEventListener("click", () => sync(true));
refreshCount();
