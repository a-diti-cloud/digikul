window.DK = { actions: {}, submits: {}, views: {}, state: { user: null, unread: 0 }, rid: 0 };

DK.ApiError = class extends Error {
  constructor(message, status, code, details) { super(message); this.status = status; this.code = code; this.details = details; }
};
DK.token = () => localStorage.getItem('digikul_token');

DK.api = async (method, path, body, opts = {}) => {
  const headers = {};
  const t = DK.token();
  if (t) headers.Authorization = 'Bearer ' + t;
  let payload;
  if (body instanceof FormData) payload = body;
  else if (body !== undefined) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body); }
  let res;
  try { res = await fetch(window.DIGIKUL_API_BASE + path, { method, headers, body: payload }); }
  catch (e) { throw new DK.ApiError('Cannot reach the DigiKul server. Is the backend running?', 0, 'network'); }
  if (opts.blob && res.ok) return res.blob();
  const text = await res.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch (e) { /* non-JSON */ }
  if (!res.ok) {
    const err = (data && data.error) || {};
    if (res.status === 401 && t && !opts.quiet) { DK.clearSession(); }
    let msg = err.message || res.statusText || 'Something went wrong';
    if (err.details && err.details.length) msg += ': ' + err.details.map(d => `${d.field} ${d.message}`).join('; ');
    throw new DK.ApiError(msg, res.status, err.code, err.details);
  }
  return data;
};
DK.get = (p, o) => DK.api('GET', p, undefined, o);
DK.post = (p, b, o) => DK.api('POST', p, b === undefined ? {} : b, o);
DK.put = (p, b) => DK.api('PUT', p, b);
DK.patch = (p, b) => DK.api('PATCH', p, b);
DK.del = (p) => DK.api('DELETE', p);

DK.download = async (path, filename) => {
  const blob = await DK.api('GET', path, undefined, { blob: true });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob); a.download = filename || 'download'; document.body.appendChild(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
};

DK.clearSession = () => { localStorage.removeItem('digikul_token'); DK.state.user = null; DK.state.unread = 0; };
DK.hasRole = (...roles) => !!DK.state.user && roles.some(r => DK.state.user.roles.includes(r));
