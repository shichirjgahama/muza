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
      /* тело не JSON, оставляем статус */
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
    chip.className = "chip" + (provider.configured ? "" : " off");

    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.value = provider.name;
    checkbox.checked = provider.configured;
    checkbox.disabled = !provider.configured;

    const text = document.createElement("span");
    text.textContent = provider.title;

    chip.append(checkbox, text);
    chip.title = provider.configured
      ? "Источник настроен. Доступность сети проверяется при поиске."
      : provider.reason;
    box.append(chip);
  }

  $("token").placeholder = data.has_token
    ? "VK_TOKEN задан, можно заменить"
    : "VK_TOKEN (только на эту сессию)";
  $("yandexToken").placeholder = data.has_yandex_token
    ? "YANDEX_TOKEN задан, можно заменить"
    : "YANDEX_TOKEN (только на эту сессию)";
}

async function loadSettings() {
  const settings = await api("/api/settings");
  $("musicDir").textContent = settings.music_dir;
  $("serverStarted").textContent = `сервер запущен ${settings.started_at.replace("T", " ")}`;
}

// ------------------------------------------------------------ ссылки VK

let linkSource = null; // { url: null для «Моей музыки», kind, title, total }
let loadingAll = false;

function showLinkInfo(message) {
  $("linkInfo").textContent = message;
}

function updateExpandButtons() {
  const more = Boolean(
    linkSource && linkSource.nextOffset < linkSource.total
  );
  $("loadMore").classList.toggle("hidden", !more || loadingAll);
  $("loadAll").classList.toggle("hidden", !more || loadingAll);
  $("stopLoad").classList.toggle("hidden", !loadingAll);
  if (more) {
    $("loadMore").textContent = `Показать ещё (до ${linkSource.total})`;
    $("loadAll").textContent = `Развернуть все (${linkSource.total})`;
  }
}

function describeSource() {
  const label = { track: "трек", album: "альбом", playlist: "плейлист", my: "моя музыка" };
  const kind = label[linkSource.kind] || linkSource.kind || "";
  const left = linkSource.total - linkSource.nextOffset;
  const shown = tracks.length === linkSource.total
    ? "Список полный."
    : `Показано ${tracks.length} из ${linkSource.total}${left <= 0 ? " (дубли убраны)" : ""}.`;
  const tail = left > 0
    ? `Осталось ${left}. «Показать ещё» или «Развернуть все».`
    : "Отметьте треки и нажмите «Скачать выбранные».";
  return `${kind}: ${linkSource.title || "-"} · ${shown} ${tail}`;
}

function applyResolved(data, source) {
  tracks = data.tracks;
  selected = new Set();
  linkSource = {
    url: source.url || null,
    kind: data.kind,
    title: data.title,
    total: data.total || data.tracks.length,
    nextOffset: data.next_offset ?? data.tracks.length,
  };
  renderResults();
  for (const message of data.errors || []) showError($("searchErrors"), message);
  showLinkInfo(describeSource());
  updateExpandButtons();
}

function pageUrl(source, offset, limit) {
  if (source.url) {
    return `/api/resolve?url=${encodeURIComponent(source.url)}&limit=${limit}&offset=${offset}`;
  }
  return `/api/my-music?limit=${limit}&offset=${offset}`;
}

function appendTracks(data) {
  const known = new Set(tracks.map((track) => track.key));
  let added = 0;
  for (const track of data.tracks) {
    if (known.has(track.key)) continue;
    tracks.push(track);
    known.add(track.key);
    added += 1;
  }
  if (added) renderResults();
  if (data.total) linkSource.total = Math.max(linkSource.total, data.total);
  // Смещение приходит от сервера: часть треков может быть без stream_url.
  if (typeof data.next_offset === "number") {
    linkSource.nextOffset = data.next_offset;
  } else {
    linkSource.nextOffset += data.tracks.length;
  }
  showLinkInfo(describeSource());
  updateExpandButtons();
  return added;
}

async function loadMore() {
  if (!linkSource || loadingAll) return;
  const limit = Number($("linkLimit").value) || 150;
  $("loadMore").disabled = true;
  try {
    const data = await api(pageUrl(linkSource, linkSource.nextOffset, limit));
    appendTracks(data);
  } catch (error) {
    showLinkInfo(error.message);
  } finally {
    $("loadMore").disabled = false;
  }
}

async function loadAll() {
  if (!linkSource || loadingAll) return;
  loadingAll = true;
  updateExpandButtons();

  try {
    while (loadingAll && linkSource.nextOffset < linkSource.total) {
      showLinkInfo(`Загружаю… ${tracks.length} из ${linkSource.total}`);
      const data = await api(pageUrl(linkSource, linkSource.nextOffset, 150));
      if (!appendTracks(data)) break;
      // Дать браузеру перерисовать таблицу между страницами.
      await new Promise((resolve) => setTimeout(resolve, 0));
    }
    showLinkInfo(describeSource());
  } catch (error) {
    showLinkInfo(error.message);
  } finally {
    loadingAll = false;
    updateExpandButtons();
  }
}

function stopLoad() {
  loadingAll = false;
  showLinkInfo(`Остановлено на ${tracks.length} из ${linkSource.total}`);
  updateExpandButtons();
}

async function openLink() {
  const url = $("link").value.trim();
  if (!url) return;

  $("openLink").disabled = true;
  showLinkInfo("Открываю ссылку…");
  try {
    const limit = Number($("linkLimit").value) || 150;
    const data = await api(
      `/api/resolve?url=${encodeURIComponent(url)}&limit=${limit}`
    );
    applyResolved(data, { url });
  } catch (error) {
    showLinkInfo(error.message);
  } finally {
    $("openLink").disabled = false;
  }
}

async function loadMyMusic() {
  $("myMusic").disabled = true;
  showLinkInfo("Читаю вашу библиотеку…");
  try {
    const limit = Number($("linkLimit").value) || 150;
    const data = await api(`/api/my-music?limit=${limit}`);
    applyResolved(data, { url: null });
  } catch (error) {
    showLinkInfo(error.message);
  } finally {
    $("myMusic").disabled = false;
  }
}

// ------------------------------------------------------------ поиск

async function doSearch() {
  const query = $("query").value.trim();
  if (!query) {
    $("searchErrors").replaceChildren();
    showError($("searchErrors"), "Введите запрос: исполнителя или название трека");
    $("query").focus();
    return;
  }

  if (/vk\.(?:ru|com)\/(?:audio|music)/.test(query)) {
    $("link").value = query;
    await openLink();
    return;
  }

  const names = [...document.querySelectorAll("#providers input:checked")].map(
    (checkbox) => checkbox.value
  );
  if (names.length === 0) {
    $("searchErrors").replaceChildren();
    showError($("searchErrors"), "Выберите хотя бы один настроенный источник");
    return;
  }
  const limit = $("limit").value || 5;

  $("search").disabled = true;
  $("searchErrors").replaceChildren();

  try {
    const data = await api(
      `/api/search?q=${encodeURIComponent(query)}&providers=${names.join(",")}&limit=${limit}`
    );
    tracks = data.tracks;
    selected = new Set();
    linkSource = null;
    renderResults();
    updateExpandButtons();
    showLinkInfo("");
    for (const message of data.errors) showError($("searchErrors"), message);
    if (data.tracks.length === 0 && data.errors.length === 0) {
      showError($("searchErrors"), "Ничего не найдено, попробуйте другой запрос");
    }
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
    checkbox.checked = selected.has(track.key);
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
    status.textContent = "-";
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
      row.textContent = `${result.method}, ${result.detail}`;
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
      $("jobStatus").textContent =
        `токен сохранён (${owner}${data.lifetime}); доступ не проверялся, ` +
        "нажмите «Проверить методы VK»";
    } else {
      $("jobStatus").textContent = "токен очищен";
    }
  } catch (error) {
    $("jobStatus").textContent = error.message;
  }
}

async function saveYandexToken() {
  const token = $("yandexToken").value.trim();
  try {
    const data = await api("/api/yandex-token", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token }),
    });
    $("yandexToken").value = "";
    await loadProviders();
    $("jobStatus").textContent = data.has_token
      ? `токен Яндекс Музыки сохранён (${data.lifetime}); доступ не проверялся`
      : "токен Яндекс Музыки очищен";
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
  $("loadMore").addEventListener("click", loadMore);
  $("loadAll").addEventListener("click", loadAll);
  $("stopLoad").addEventListener("click", stopLoad);
  $("link").addEventListener("keydown", (event) => {
    if (event.key === "Enter") openLink();
  });
  $("refreshHistory").addEventListener("click", loadHistory);
  $("probe").addEventListener("click", doProbe);
  $("saveToken").addEventListener("click", saveToken);
  $("saveYandexToken").addEventListener("click", saveYandexToken);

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
