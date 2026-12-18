(() => {
const esc = DK.esc;

const routes = [
  [/^\/?$/, 'landing'],
  [/^\/courses$/, 'courses'],
  [/^\/course\/(\d+)$/, 'course'],
  [/^\/login$/, 'login'],
  [/^\/register$/, 'register'],
  [/^\/lesson\/(\d+)$/, 'lesson'],
  [/^\/dashboard$/, 'dashboard', 'auth'],
  [/^\/my-learning$/, 'myLearning', 'auth'],
  [/^\/learn\/(\d+)$/, 'learn', 'auth'],
  [/^\/quiz\/(\d+)$/, 'quiz', 'auth'],
  [/^\/take\/(\d+)$/, 'take', 'auth'],
  [/^\/attempt\/(\d+)$/, 'attempt', 'auth'],
  [/^\/assignment\/(\d+)$/, 'assignment', 'auth'],
  [/^\/grades$/, 'grades', 'auth'],
  [/^\/notifications$/, 'notifications', 'auth'],
  [/^\/profile$/, 'profile', 'auth'],
  [/^\/teach$/, 'teachList', 'INSTRUCTOR'],
  [/^\/teach\/new$/, 'teachNew', 'INSTRUCTOR'],
  [/^\/teach\/(\d+)$/, 'teachCourse', 'INSTRUCTOR'],
  [/^\/admin$/, 'admin', 'ADMIN'],
];

DK.route = async () => {
  const id = ++DK.rid;
  if (DK.timer) { clearInterval(DK.timer); DK.timer = null; }
  const raw = location.hash.slice(1) || '/';
  const [path, qs] = raw.split('?');
  const query = Object.fromEntries(new URLSearchParams(qs || ''));
  const app = document.getElementById('app');
  const ctx = { query, path, render(html) { if (id !== DK.rid) return false; app.innerHTML = html; window.scrollTo(0, 0); return true; } };
  DK.renderTopbar(path);
  for (const [re, name, guard] of routes) {
    const m = path.match(re);
    if (!m) continue;
    ctx.params = m.slice(1);
    if (guard === 'auth' && !DK.state.user) { location.hash = `#/login?next=${encodeURIComponent(raw)}`; return; }
    if (guard === 'INSTRUCTOR' && !DK.hasRole('INSTRUCTOR', 'ADMIN')) { ctx.render(DK.error({ status: 403, message: 'This area is for instructors.' })); return; }
    if (guard === 'ADMIN' && !DK.hasRole('ADMIN')) { ctx.render(DK.error({ status: 403, message: 'This area is for administrators.' })); return; }
    app.innerHTML = DK.spinner();
    try { await DK.views[name](ctx); } catch (e) {
      if (id !== DK.rid) return;
      if (e.status === 401 && !DK.state.user) { location.hash = `#/login?next=${encodeURIComponent(raw)}`; return; }
      console.error(e); ctx.render(DK.error(e));
    }
    return;
  }
  ctx.render(DK.error({ status: 404, message: 'That page doesn’t exist.' }));
};

DK.renderTopbar = (path = '') => {
  const u = DK.state.user;
  const link = (href, label, match) => `<a href="#${href}" class="${path.startsWith(match || href) && (match || href) !== '/' ? 'active' : ''}">${label}</a>`;
  document.getElementById('topbar').innerHTML = `
    <a class="brand" href="#/">${DK.mascot('', '')}<span>Digi<b>Kul</b></span></a>
    <button class="btn btn-sm menu-btn right" data-action="toggle-menu" aria-label="Menu">☰</button>
    <nav class="main" id="mainnav">
      ${link('/courses', 'Courses')}
      ${u ? link('/dashboard', 'Dashboard') : ''}
      ${DK.hasRole('STUDENT') ? link('/my-learning', 'My Learning') + link('/grades', 'Grades') : ''}
      ${DK.hasRole('INSTRUCTOR', 'ADMIN') ? link('/teach', 'Teach') : ''}
      ${DK.hasRole('ADMIN') ? link('/admin', 'Admin') : ''}
      <span class="right row">
      ${u ? `<a class="bell" href="#/notifications" aria-label="Notifications">🔔${DK.state.unread ? `<span class="dot">${DK.state.unread}</span>` : ''}</a>
        <a href="#/profile">${esc(u.full_name.split(' ')[0])}</a><button class="btn btn-sm" data-action="logout">Log out</button>`
        : `<a href="#/login">Log in</a><a class="btn btn-primary btn-sm" href="#/register">Sign up</a>`}
      </span>
    </nav>`;
};
DK.actions['toggle-menu'] = () => document.getElementById('mainnav').classList.toggle('open');
document.addEventListener('click', (e) => { if (e.target.closest('nav.main a')) document.getElementById('mainnav')?.classList.remove('open'); });

DK.refreshBell = async () => {
  if (!DK.state.user) return;
  try { DK.state.unread = (await DK.get('/notifications/unread-count')).unread; DK.renderTopbar(location.hash.slice(1).split('?')[0] || '/'); } catch (e) { /* ignore */ }
};

DK.actions.logout = async () => {
  try { await DK.post('/auth/logout', {}, { quiet: true }); } catch (e) { /* token may already be invalid */ }
  DK.clearSession(); DK.chatTeardown(); DK.toast('See you soon! 🙏');
  location.hash = '#/'; DK.route();
};

DK.afterAuth = async () => {
  DK.chatMount();
  await DK.refreshBell();
};

(async function boot() {
  if (DK.token()) {
    try { DK.state.user = await DK.get('/users/me', { quiet: true }); } catch (e) { DK.clearSession(); if (e.status === 403) DK.toast(e.message, 'bad'); }
  }
  if (DK.state.user) await DK.afterAuth();
  window.addEventListener('hashchange', DK.route);
  DK.route();
  setInterval(() => DK.refreshBell(), 60000);
})();
})();
