DK.esc = (s) => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const esc = DK.esc;
DK.fmt = (iso) => iso ? new Date(iso).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : '—';
DK.fmtDate = (iso) => iso ? new Date(iso).toLocaleDateString([], { dateStyle: 'medium' }) : '—';
DK.num = (n) => n == null ? '—' : (Math.round(n * 100) / 100).toString();
DK.pct = (n) => n == null ? '—' : n + '%';
DK.iso = (localValue) => localValue ? new Date(localValue).toISOString() : null; // datetime-local -> UTC ISO
DK.formObj = (fd) => Object.fromEntries(fd.entries());

DK.toast = (msg, kind = '') => {
  const el = document.createElement('div');
  el.className = 'toast ' + kind; el.textContent = msg;
  document.getElementById('toasts').appendChild(el);
  setTimeout(() => el.remove(), kind === 'bad' ? 6000 : 3200);
};
DK.fail = (e) => { console.error(e); DK.toast(e.message || 'Something went wrong', 'bad'); };

DK.md = (text) => esc(text).replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>').replace(/(^|\W)_(.+?)_(?=\W|$)/g, '$1<em>$2</em>').replace(/\*(.+?)\*/g, '<em>$1</em>').replace(/\n/g, '<br>');
DK.mascot = (cls = '', alt = 'Digi, the DigiKul mascot') => `<img class="${cls}" src="assets/digi.png" alt="${alt}">`;
DK.spinner = () => '<div class="spinner" role="status" aria-label="Loading"></div>';
DK.badge = (text, kind = '') => `<span class="badge ${kind}">${esc(text)}</span>`;
DK.statusBadge = (s) => DK.badge(s, { PUBLISHED: 'ok', ACTIVE: 'ok', GRADED: 'ok', DRAFT: 'gray', ARCHIVED: 'bad', UNENROLLED: 'gray', PENDING_REVIEW: 'info', IN_PROGRESS: 'info' }[s] || '');
DK.bar = (p) => `<div class="progress" role="progressbar" aria-valuenow="${p || 0}" aria-valuemin="0" aria-valuemax="100"><i style="width:${Math.min(100, p || 0)}%"></i></div>`;
DK.empty = (title, text = '', action = '', pose = true) => `<div class="empty">${pose ? DK.mascot() : ''}<h3>${esc(title)}</h3><p>${esc(text)}</p>${action}</div>`;
DK.error = (e) => `<div class="empty">${DK.mascot()}<h3>${e.status === 404 ? 'Hmm, we couldn’t find that' : e.status === 403 ? 'You don’t have access to this' : 'Oops, something went wrong'}</h3><p>${esc(e.message)}</p><a class="btn" href="#/">Back home</a></div>`;
DK.tabs = (base, current, items) => `<nav class="tabs" role="tablist">${items.map(([k, label]) => `<a role="tab" class="${k === current ? 'active' : ''}" href="#${base}?tab=${k}">${esc(label)}</a>`).join('')}</nav>`;
DK.modeLabel = (m) => m === 'INSTRUCTOR_LED' ? 'Instructor-led' : 'Self-paced';

DK.courseCard = (c) => `
  <a class="card course-card" href="#/course/${c.id}">
    <div class="row">${DK.badge(DK.modeLabel(c.delivery_mode), c.delivery_mode === 'INSTRUCTOR_LED' ? 'info' : '')}${c.category ? DK.badge(c.category.name, 'gray') : ''}</div>
    <h3>${esc(c.title)}</h3>
    <p>${esc((c.description || '').slice(0, 120))}${(c.description || '').length > 120 ? '…' : ''}</p>
    <div class="small muted">by ${esc(c.owner.full_name)} · ${c.lesson_count} lessons · ${c.enrollment_count} learners</div>
  </a>`;

DK.pager = (res, base) => {
  const pages = Math.max(1, Math.ceil(res.total / res.page_size));
  if (pages <= 1) return '';
  return `<div class="row" style="justify-content:center;margin-top:16px">
    <a class="btn btn-sm ${res.page <= 1 ? 'hidden' : ''}" href="#${base}&page=${res.page - 1}">← Prev</a>
    <span class="muted small">Page ${res.page} of ${pages}</span>
    <a class="btn btn-sm ${res.page >= pages ? 'hidden' : ''}" href="#${base}&page=${res.page + 1}">Next →</a></div>`;
};

// Global delegated handlers: <button data-action="x"> and <form data-submit="x">
document.addEventListener('click', async (e) => {
  const el = e.target.closest('[data-action]');
  if (!el || !DK.actions[el.dataset.action]) return;
  if (el.tagName === 'A' && !el.getAttribute('href')) e.preventDefault();
  if (el.disabled) return;
  try { await DK.actions[el.dataset.action](el, e); } catch (err) { DK.fail(err); }
});
document.addEventListener('submit', async (e) => {
  const f = e.target.closest('form[data-submit]');
  if (!f) return;
  e.preventDefault();
  const handler = DK.submits[f.dataset.submit];
  if (!handler) return;
  const btn = f.querySelector('button[type=submit]');
  if (btn) btn.disabled = true;
  try { await handler(f, new FormData(f)); } catch (err) { DK.fail(err); } finally { if (btn) btn.disabled = false; }
});
DK.reload = () => DK.route();
