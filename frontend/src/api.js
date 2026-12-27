// Tất cả lời gọi backend đi qua hàm này.
// Khi chạy dev, Vite chuyển tiếp /api sang backend :8000 (xem vite.config.js).

export async function api(path, { method = "GET", json, body, headers } = {}) {
  if (json !== undefined) {
    body = JSON.stringify(json);
    headers = { "content-type": "application/json" };
  }
  const response = await fetch(path, { method, body, headers });
  const data = response.status === 204 ? null : await response.json();

  if (!response.ok) {
    // FastAPI trả lỗi dạng {"detail": "..."}; lỗi validate (422) thì detail là một mảng
    const detail = data?.detail;
    throw new Error(Array.isArray(detail) ? detail[0].msg : detail || `Lỗi ${response.status}`);
  }
  return data;
}
