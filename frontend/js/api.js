import { API_BASE_URL } from "./config.js";

export class ApiError extends Error {
  constructor(message, { status = 0, network = false } = {}) {
    super(message);
    this.status = status;
    this.network = network;
  }
}

async function request(path, options = {}) {
  let res;
  try {
    res = await fetch(API_BASE_URL + path, options);
  } catch {
    throw new ApiError("Không kết nối được tới máy chủ. Hãy kiểm tra backend đã chạy chưa.", { network: true });
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(data.error || `Lỗi máy chủ (${res.status})`, { status: res.status });
  return data;
}

export const getInfo = () => request("/api/info");

export function predict(file, { source = "upload", save = true } = {}) {
  const form = new FormData();
  form.append("image", file, file.name || "image.png");
  form.append("source", source);
  form.append("save", save ? "true" : "false");
  return request("/api/predict", { method: "POST", body: form });
}

export function getHistory({ limit = 15, letter = "", source = "" } = {}) {
  const params = new URLSearchParams({ limit: String(limit) });
  if (letter) params.set("letter", letter);
  if (source) params.set("source", source);
  return request(`/api/history?${params.toString()}`);
}

export const clearHistory = () => request("/api/history", { method: "DELETE" });

export const deleteHistoryItem = (id) => request(`/api/history/${encodeURIComponent(id)}`, { method: "DELETE" });

export const getStats = () => request("/api/stats");
