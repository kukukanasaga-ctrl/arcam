const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

export function createApiClient({ getKey, getEmail, onUnauthorized }) {
  async function request(path, opts = {}) {
    const key = getKey();
    const email = getEmail();
    const res = await fetch(`${API_BASE}${path}`, {
      ...opts,
      headers: {
        ...(opts.body ? { 'Content-Type': 'application/json' } : {}),
        ...(key ? { 'X-Admin-Key': key } : {}),
        ...(email ? { 'X-Admin-Email': email } : {}),
        ...(opts.headers || {}),
      },
    });
    if (res.status === 401) {
      const data = await res.json().catch(() => ({}));
      onUnauthorized();
      throw new Error(data.error || 'Wrong email or password.');
    }
    return res;
  }

  async function api(path, opts = {}) {
    const res = await request(path, opts);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const fallback =
        res.status >= 500
          ? API_BASE
            ? 'Cannot reach the admin server. Check VITE_API_BASE_URL and the server status.'
            : 'Cannot reach the admin server. Start admin_server.py (port 8080) and open http://localhost:8080.'
          : 'Request failed.';
      throw new Error(data.error || fallback);
    }
    return data;
  }

  async function download(path, filename) {
    const res = await request(path);
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      throw new Error(data.error || 'Download failed.');
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  return { api, download };
}
