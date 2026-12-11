// API client for the CollabIQ backend. In development Vite proxies /api to FastAPI,
// so phones/laptops on the same WiFi only need the frontend address.
const env = (typeof import.meta !== 'undefined' && import.meta.env) || {};
export const API_URL = env.VITE_API_URL || '';

let token = null;
try { token = localStorage.getItem('tv-token'); } catch { /* storage blocked */ }

export function setToken(t) { token = t; try { t ? localStorage.setItem('tv-token', t) : localStorage.removeItem('tv-token'); } catch { /* ignore */ } }
export const getToken = () => token;

export async function request(method, path, body) {
  let res;
  try {
    res = await fetch(`${API_URL}${path}`, {
      method, headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw { status: 0, message: 'Cannot reach the CollabIQ server. Is the backend window still open?' };
  }
  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    if (res.status === 401 && token && !path.startsWith('/api/auth/login')) { setToken(null); window.dispatchEvent(new Event('tv-logout')); }
    throw normalize({ status: res.status, detail: data?.detail });
  }
  return data;
}

function normalize(e) {
  let msg = e.detail ?? e.message ?? 'Something went wrong';
  if (Array.isArray(msg)) msg = msg.map((d) => `${d.loc?.slice(-1)[0] ?? ''}: ${d.msg}`).join('; ');
  return { status: e.status ?? 500, message: String(msg) };
}

export const api = {
  get: (p) => request('GET', p),
  post: (p, b = {}) => request('POST', p, b),
  put: (p, b = {}) => request('PUT', p, b),
  patch: (p, b = {}) => request('PATCH', p, b),
  del: (p) => request('DELETE', p),
};

export function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).split(',', 2)[1] || '');
    r.onerror = () => reject({ message: 'Could not read the file' });
    r.readAsDataURL(file);
  });
}

export async function downloadFile(path, filename) {
  const r = await fetch(`${API_URL}${path}`, { headers: { Authorization: `Bearer ${token}` } });
  if (!r.ok) throw { message: 'Download failed' };
  const blob = await r.blob();
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}

export async function fetchBlob(path) {
  const r = await fetch(`${API_URL}${path}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (!r.ok) throw { message: 'Could not load the file' };
  return r.blob();
}
