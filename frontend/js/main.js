import { ApiError, clearHistory, deleteHistoryItem, getHistory, getInfo, getStats, predict } from "./api.js";
import { initUploader } from "./uploader.js";
import { initWebcam } from "./webcam.js";
import * as ui from "./ui.js";

let selectedFile = null;
let maxBytes = 5 * 1024 * 1024;

async function refreshDbPanel() {
  try {
    const letter = ui.elements.filterLetter?.value || "";
    const source = ui.elements.filterSource?.value || "";
    const [stats, history] = await Promise.all([
      getStats(),
      getHistory({ limit: 15, letter, source }),
    ]);
    ui.renderDbStats(stats);
    ui.renderHistory(history.items, async (id) => {
      await deleteHistoryItem(id);
      await refreshDbPanel();
    });
  } catch {
    ui.renderDbStats({ connected: false });
  }
}

async function connect() {
  ui.setServerStatus("checking", "Đang kết nối máy chủ...");
  try {
    const info = await getInfo();
    maxBytes = info.max_upload_mb * 1024 * 1024;
    ui.renderInfo(info);
    const dbInfo = info.firestore || info.database || info.mongodb;
    const dbLabel = dbInfo?.connected ? " · Firestore OK" : " · Firestore chưa kết nối";
    ui.setServerStatus("online", `Máy chủ sẵn sàng · ${info.model}${dbLabel}`);
    await refreshDbPanel();
  } catch {
    ui.setServerStatus("offline", "Không kết nối được máy chủ (bấm để thử lại)");
  }
}

initUploader({
  getMaxBytes: () => maxBytes,
  onReject: ui.showError,
  onFile(file) {
    selectedFile = file;
    ui.showPreview(file);
  },
});

const webcam = initWebcam({
  async onPredict(blob, opts = { source: "webcam_live", save: false }) {
    try {
      const result = await predict(blob, opts);
      ui.showResult(result);
      if (result.saved_id) refreshDbPanel();
      return result;
    } catch (err) {
      if (err instanceof ApiError && err.network) connect();
      throw err;
    }
  },
  onError(msg) {
    ui.showError(msg);
  },
});

ui.elements.tabUpload.addEventListener("click", () => {
  ui.switchTab("upload");
});

ui.elements.tabWebcam.addEventListener("click", () => {
  ui.switchTab("webcam");
});

ui.elements.btn.addEventListener("click", async () => {
  if (!selectedFile) return;
  ui.setBusy(true);
  try {
    const result = await predict(selectedFile, { source: "upload", save: true });
    ui.showResult(result);
    if (result.saved_id) refreshDbPanel();
  } catch (err) {
    ui.showError(err.message || "Đã xảy ra lỗi không xác định.");
    if (err instanceof ApiError && err.network) connect();
  } finally {
    ui.setBusy(false);
  }
});

ui.elements.filterLetter.addEventListener("change", refreshDbPanel);
ui.elements.filterSource.addEventListener("change", refreshDbPanel);
ui.elements.btnRefreshDb.addEventListener("click", refreshDbPanel);
ui.elements.btnClearHistory.addEventListener("click", async () => {
  await clearHistory();
  await refreshDbPanel();
});

ui.elements.status.addEventListener("click", connect);

connect();
