import axios from "axios";

const client = axios.create({
  baseURL: "/api",
  timeout: 60000,
});

export async function getHealth() {
  const { data } = await client.get("/health");
  return data;
}

export async function runIngest(force = false) {
  const { data } = await client.post(`/ingest?force=${force}`, null, {
    timeout: 10 * 60 * 1000, // ingestion embeds 100 records with a sleep between calls
  });
  return data;
}

export async function searchText(query, topK = 5) {
  const { data } = await client.post("/search/text", { query, top_k: topK });
  return data;
}

export async function sendChat(message, history, topK = 5) {
  const { data } = await client.post("/chat", { message, history, top_k: topK });
  return data;
}

export async function searchGeometry(file) {
  const form = new FormData();
  form.append("file", file);
  const { data } = await client.post("/search/geometry", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export async function getPart(partId) {
  const { data } = await client.get(`/parts/${encodeURIComponent(partId)}`);
  return data;
}

export function downloadPartUrl(partId) {
  return `/api/parts/${encodeURIComponent(partId)}/download`;
}

export function partThumbnailUrl(partId) {
  return `/api/parts/${encodeURIComponent(partId)}/thumbnail`;
}

export function extractErrorMessage(err) {
  return err?.response?.data?.detail || err?.message || "Something went wrong.";
}
