const $ = (id) => document.getElementById(id);

const el = {
  status: $("status"), statusText: $("status-text"),
  preview: $("preview"), dzText: $("dz-text"), btn: $("btn"),
  empty: $("empty"), out: $("out"), err: $("err"),
  letter: $("letter"), conf: $("conf"), warn: $("warn"), bars: $("bars"), seen: $("seen"),
  maxMb: $("max-mb"), labelsList: $("labels-list"),
  tabUpload: $("tab-upload"), tabWebcam: $("tab-webcam"),
  panelUpload: $("panel-upload"), panelWebcam: $("panel-webcam"),
  dbSummary: $("db-summary"), historyList: $("history-list"),
  filterLetter: $("filter-letter"), filterSource: $("filter-source"),
  btnRefreshDb: $("btn-refresh-db"), btnClearHistory: $("btn-clear-history"),
};

export const elements = el;

export function switchTab(tab) {
  const isUpload = tab === "upload";
  el.tabUpload.classList.toggle("active", isUpload);
  el.tabUpload.setAttribute("aria-selected", isUpload ? "true" : "false");
  el.panelUpload.hidden = !isUpload;

  el.tabWebcam.classList.toggle("active", !isUpload);
  el.tabWebcam.setAttribute("aria-selected", !isUpload ? "true" : "false");
  el.panelWebcam.hidden = isUpload;
}

export function setServerStatus(state, text) {
  el.status.dataset.state = state;
  el.statusText.textContent = text;
}

export function renderInfo(info) {
  el.maxMb.textContent = info.max_upload_mb;
  el.labelsList.textContent = info.labels.join(" ");
  if (el.filterLetter && el.filterLetter.options.length <= 1) {
    for (const label of info.labels) {
      const opt = document.createElement("option");
      opt.value = label;
      opt.textContent = `Chữ ${label}`;
      el.filterLetter.appendChild(opt);
    }
  }
}

export function showPreview(file) {
  if (el.preview.src.startsWith("blob:")) URL.revokeObjectURL(el.preview.src);
  el.preview.src = URL.createObjectURL(file);
  el.preview.hidden = false;
  el.dzText.hidden = true;
  el.btn.disabled = false;
  el.err.hidden = true;
}

export function setBusy(busy) {
  el.btn.disabled = busy;
  el.btn.textContent = busy ? "Đang dự đoán..." : "Dự đoán";
}

export function showError(message) {
  el.empty.hidden = true;
  el.out.hidden = true;
  el.err.textContent = message;
  el.err.hidden = false;
}

export function showResult(d) {
  el.empty.hidden = true;
  el.err.hidden = true;
  el.out.hidden = false;

  el.letter.textContent = d.letter;
  el.conf.textContent = (d.confidence * 100).toFixed(1);
  el.warn.hidden = !d.low_confidence;
  el.seen.src = d.processed_image;

  el.bars.replaceChildren(...d.top3.map((t) => {
    const pct = (t.confidence * 100).toFixed(1);
    const row = document.createElement("div");
    row.className = "bar-row";

    const letter = document.createElement("b");
    letter.textContent = t.letter;
    const track = document.createElement("div");
    track.className = "track";
    const fill = document.createElement("div");
    fill.className = "fill";
    track.appendChild(fill);
    const value = document.createElement("span");
    value.textContent = pct + "%";

    row.append(letter, track, value);
    requestAnimationFrame(() => requestAnimationFrame(() => (fill.style.width = pct + "%")));
    return row;
  }));
}

export function renderDbStats(stats) {
  if (!stats || !stats.connected) {
    el.dbSummary.textContent = "Chưa kết nối Cloud Firestore (ứng dụng vẫn nhận diện bình thường).";
    return;
  }
  const ds = stats.dataset || { train: 0, test: 0, total: 0 };
  el.dbSummary.textContent =
    `DB: ${stats.db_name} · Lịch sử: ${stats.predictions_total} lượt · ` +
    `Mẫu sign_mnist: ${ds.total.toLocaleString("vi-VN")} (train ${ds.train.toLocaleString("vi-VN")} / test ${ds.test.toLocaleString("vi-VN")})`;
}

export function renderHistory(items, onDelete) {
  if (!items || items.length === 0) {
    const empty = document.createElement("div");
    empty.className = "history-empty";
    empty.textContent = "Chưa có lịch sử dự đoán nào.";
    el.historyList.replaceChildren(empty);
    return;
  }

  el.historyList.replaceChildren(...items.map((item) => {
    const row = document.createElement("div");
    row.className = "history-item";

    const badge = document.createElement("span");
    badge.className = "history-letter";
    badge.textContent = item.letter;

    const meta = document.createElement("div");
    meta.className = "history-meta";
    const pct = ((item.confidence || 0) * 100).toFixed(1);
    const sourceLabels = {
      upload: "Ảnh tải lên",
      webcam_capture: "Webcam (chụp)",
      webcam_live: "Webcam (liên tục)",
    };
    const srcLabel = sourceLabels[item.source] || "Ảnh tải lên";
    const timeText = item.created_at ? new Date(item.created_at).toLocaleString("vi-VN") : "";
    const title = document.createElement("strong");
    title.textContent = `${pct}% tin cậy · ${srcLabel}`;
    const sub = document.createElement("small");
    sub.textContent = item.filename ? `${item.filename} · ${timeText}` : timeText;
    meta.append(title, sub);

    const del = document.createElement("button");
    del.className = "btn-del";
    del.type = "button";
    del.textContent = "Xóa";
    del.addEventListener("click", () => onDelete(item.id));

    row.append(badge, meta, del);
    return row;
  }));
}
