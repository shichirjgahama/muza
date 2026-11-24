const STATUS_LABEL = {
  pending: "ожидает",
  running: "качается",
  saved: "скачан",
  exists: "уже есть",
  failed: "ошибка",
};

const $ = (id) => document.getElementById(id);

let tracks = [];
let selected = new Set();
let statusCells = new Map();

async function api(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      if (body && body.detail) detail = body.detail;
    } catch (_) {
      /* тело не JSON — оставляем статус */
    }
    throw new Error(detail);
  }
  return response.json();
}

function showError(container, message) {
  const div = document.createElement("div");
  div.textContent = message;
  container.append(div);
}

// ------------------------------------------------------------ источники

async function loadProviders() {
  const data = await api("/api/providers");
  const box = $("providers");
  box.replaceChildren();

  for (const provider of data.providers) {
    const chip = document.createElement("label");
    chip.className = "chip" + (provider.available ? "" : " off");

    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.value = provider.name;
    checkbox.checked = provider.available;
    checkbox.disabled = !provider.available;

    const text = document.createElement("span");
    text.textContent = provider.title;

    chip.append(checkbox, text);
    if (!provider.available) chip.title = provider.reason;
    box.append(chip);
  }

  $("token").placeholder = data.has_token
    ? "VK_TOKEN задан — можно заменить"
    : "VK_TOKEN (только на эту сессию)";
}

async function loadSettings() {
  const settings = await api("/api/settings");
  $("musicDir").textContent = settings.music_dir;
  $("serverStarted").textContent = `сервер запущен ${settings.started_at.replace("T", " ")}`;
}

// ------------------------------------------------------------ ссылки VK

function applyResolved(data) {
  tracks = data.tracks;
  selected = new Set();
  renderResults();
  for (const message of data.errors) showError($("searchErrors"), message);

  const label = { track: "трек", playlist: "плейлист", my: "моя музыка" };
  const kind = label[data.kind] || data.kind || "";
  $("linkInfo").textContent = data.tracks.length
    ? `${kind}: ${data.title || "—"} · показано ${data.tracks.length} из ${data.total}. Отметьте треки и нажмите «Скачать выбранные» (или «выбрать все»).`
    : `${kind}: ничего не найдено`;
}

async function openLink() {
  const url = $("link").value.trim();
  if (!url) return;

  $("openLink").disabled = true;
  $("linkInfo").textContent = "Открываю ссылку…";
  try {
    const limit = $("linkLimit").value || 50;
    const data = await api(
      `/api/resolve?url=${encodeURIComponent(url)}&limit=${limit}`
    );
    applyResolved(data);
  } catch (error) {
    $("linkInfo").textContent = error.message;
  } finally {
    $("openLink").disabled = false;
  }
}

async function loadMyMusic() {
  $("myMusic").disabled = true;
  $("linkInfo").textContent = "Читаю вашу библиотеку…";
  try {
    const limit = $("linkLimit").value || 50;
    const data = await api(`/api/my-music?limit=${limit}`);
    applyResolved(data);
  } catch (error) {
    $("linkInfo").textContent = error.message;
  } finally {
    $("myMusic").disabled = false;
  }
}

// ------------------------------------------------------------ поиск

async function doSearch() {
  const query = $("query").value.trim();
  if (!query) return;

  if (/vk\.(?:ru|com)\/(?:audio|music)/.test(query)) {
    $("link").value = query;
    await openLink();
    return;
  }

  const names = [...document.querySelectorAll("#providers input:checked")].map(
    (checkbox) => checkbox.value
  );
  const limit = $("limit").value || 5;

  $("search").disabled = true;
  $("searchErrors").replaceChildren();

  try {
    const data = await api(
      `/api/search?q=${encodeURIComponent(query)}&providers=${names.join(",")}&limit=${limit}`
    );
    tracks = data.tracks;
    selected = new Set();
    renderResults();
    for (const message of data.errors) showError($("searchErrors"), message);
  } catch (error) {
    showError($("searchErrors"), error.message);
  } finally {
    $("search").disabled = false;
  }
}

function streamKind(track) {
  const url = track.stream_url || "";
  if (!url) return "нет";
  return url.includes(".m3u8") ? "m3u8" : "файл";
}

function renderResults() {
  const tbody = $("results").querySelector("tbody");
  tbody.replaceChildren();
  statusCells = new Map();
  $("resultCount").textContent = tracks.length ? `${tracks.length} шт.` : "";

  for (const track of tracks) {
    const row = document.createElement("tr");

    const checkCell = document.createElement("td");
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) selected.add(track.key);
      else selected.delete(track.key);
      updateDownloadButton();
    });
    checkCell.append(checkbox);

    const values = [
      track.provider,
      track.artist,
      track.title,
      track.duration_str,
      streamKind(track),
    ].map((value) => {
      const cell = document.createElement("td");
      cell.textContent = value ?? "";
      return cell;
    });

    const statusCell = document.createElement("td");
    const status = document.createElement("span");
    status.className = "st pending";
    status.textContent = "—";
    statusCell.append(status);
    statusCells.set(track.key, status);

    row.append(checkCell, ...values, statusCell);
    tbody.append(row);
  }

  updateDownloadButton();
}

function updateDownloadButton() {
  $("download").disabled = selected.size === 0;
}

// ------------------------------------------------------------ загрузка

async function doDownload() {
  if (!selected.size) return;

  $("download").disabled = true;
  $("jobStatus").textContent = "запуск…";

  try {
    const data = await api("/api/download", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ keys: [...selected], force: $("force").checked }),
    });
    await pollJob(data.job);
  } catch (error) {
    $("jobStatus").textContent = error.message;
  } finally {
    $("download").disabled = selected.size === 0;
    loadHistory();
  }
}

async function pollJob(jobId) {
  for (;;) {
    const job = await api(`/api/job/${jobId}`);
    let done = 0;

    for (const item of job.items) {
      const cell = statusCells.get(item.key);
      if (cell) {
        cell.className = "st " + item.status;
        cell.textContent = STATUS_LABEL[item.status] || item.status;
        cell.title = item.error || item.path || "";
      }
      if (["saved", "exists", "failed"].includes(item.status)) done += 1;
    }

    $("jobStatus").textContent = `${done} / ${job.items.length}`;
    if (job.finished) return;
    await new Promise((resolve) => setTimeout(resolve, 600));
  }
}

// ------------------------------------------------------------ история

async function loadHistory() {
  try {
    const data = await api("/api/history?limit=30");
    const tbody = $("history").querySelector("tbody");
    tbody.replaceChildren();

    for (const row of data.items) {
      const tr = document.createElement("tr");

      const statusCell = document.createElement("td");
      const status = document.createElement("span");
      const isDone = row.status === "done";
      status.className = "st " + (isDone ? "saved" : "failed");
      status.textContent = isDone ? "скачан" : "ошибка";
      statusCell.append(status);

      const provider = document.createElement("td");
      provider.textContent = row.provider;

      const artist = document.createElement("td");
      artist.textContent = row.artist || "";

      const title = document.createElement("td");
      title.textContent = row.title || "";

      const path = document.createElement("td");
      path.className = "path";
      path.textContent = row.path || row.error || "";

      tr.append(statusCell, provider, artist, title, path);
      tbody.append(tr);
    }

    const stats = Object.entries(data.stats || {})
      .map(([key, value]) => `${key}: ${value}`)
      .join(" · ");
    $("historyStats").textContent = stats;
  } catch (error) {
    $("historyStats").textContent = error.message;
  }
}

// ------------------------------------------------------------ VK

async function doProbe() {
  const box = $("probeOut");
  box.classList.remove("hidden");
  box.replaceChildren();

  const loading = document.createElement("div");
  loading.className = "muted";
  loading.textContent = "Проверяю методы VK…";
  box.append(loading);

  try {
    const data = await api("/api/probe");
    box.replaceChildren();
    for (const result of data.results) {
      const row = document.createElement("div");
      row.className = "probe-row " + (result.ok ? "ok" : "bad");
      row.textContent = `${result.method} — ${result.detail}`;
      box.append(row);
    }
  } catch (error) {
    box.replaceChildren();
    const row = document.createElement("div");
    row.className = "probe-row bad";
    row.textContent = error.message;
    box.append(row);
  }
}

async function saveToken() {
  const token = $("token").value.trim();
  try {
    const data = await api("/api/token", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token }),
    });
    $("token").value = "";
    await loadProviders();
    if (data.has_token) {
      const owner = data.user_id ? `id ${data.user_id}, ` : "";
      $("jobStatus").textContent = `токен применён (${owner}${data.lifetime})`;
    } else {
      $("jobStatus").textContent = "токен очищен";
    }
  } catch (error) {
    $("jobStatus").textContent = error.message;
  }
}

// ------------------------------------------------------------ старт

document.addEventListener("DOMContentLoaded", () => {
  $("search").addEventListener("click", doSearch);
  $("query").addEventListener("keydown", (event) => {
    if (event.key === "Enter") doSearch();
  });
  $("download").addEventListener("click", doDownload);
  $("openLink").addEventListener("click", openLink);
  $("myMusic").addEventListener("click", loadMyMusic);
  $("link").addEventListener("keydown", (event) => {
    if (event.key === "Enter") openLink();
  });
  $("refreshHistory").addEventListener("click", loadHistory);
  $("probe").addEventListener("click", doProbe);
  $("saveToken").addEventListener("click", saveToken);

  $("checkAll").addEventListener("change", (event) => {
    const checked = event.target.checked;
    document
      .querySelectorAll("#results tbody input[type=checkbox]")
      .forEach((checkbox) => {
        if (checkbox.checked !== checked) {
          checkbox.checked = checked;
          checkbox.dispatchEvent(new Event("change"));
        }
      });
  });

  loadSettings();
  loadProviders();
  loadHistory();
});
