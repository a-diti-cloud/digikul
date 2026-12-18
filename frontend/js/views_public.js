(() => {
const esc = DK.esc;

DK.views.landing = async (ctx) => {
  let featured = [];
  try { featured = (await DK.get('/courses?page_size=6')).items; } catch (e) { /* show page anyway */ }
  ctx.render(`
    <section class="hero">
      <div>
        <span class="badge">Digital + Gurukul</span>
        <h1>Learn something new, <em>together</em>.</h1>
        <p class="muted" style="font-size:1.1rem">DigiKul is a friendly place to discover courses, learn at your own pace or in live sessions, and get help from Digi — your study buddy who always has time for your questions.</p>
        <div class="row" style="margin-top:16px">
          <a class="btn btn-primary" href="#/courses">Explore courses</a>
          ${DK.state.user ? '<a class="btn" href="#/dashboard">Go to my dashboard</a>' : '<a class="btn" href="#/register">Create free account</a>'}
        </div>
      </div>
      ${DK.mascot('', 'Digi, the DigiKul mascot, sitting cross-legged with folded hands')}
    </section>
    <h2>Fresh on DigiKul</h2>
    ${featured.length ? `<div class="grid">${featured.map(DK.courseCard).join('')}</div>` : DK.empty('No courses yet', 'Instructors can publish the first one in a few clicks.')}
    <section class="grid" style="margin-top:36px">
      <div class="card"><h3>📚 Learn your way</h3><p class="muted">Self-paced lessons, quizzes, assignments and scheduled instructor-led sessions.</p></div>
      <div class="card"><h3>🧑‍🏫 Teach independently</h3><p class="muted">Create and publish courses without waiting for approval.</p></div>
      <div class="card"><h3>💬 Ask Digi</h3><p class="muted">Find your way around, or get help understanding your course materials.</p></div>
    </section>`);
};

DK.views.courses = async (ctx) => {
  const q = ctx.query;
  const cats = await DK.get('/categories').catch(() => []);
  const qs = new URLSearchParams({ page: q.page || 1, page_size: 12 });
  ['q', 'category_id', 'delivery_mode'].forEach(k => { if (q[k]) qs.set(k, q[k]); });
  const res = await DK.get('/courses?' + qs);
  const base = '/courses?' + ['q', 'category_id', 'delivery_mode'].filter(k => q[k]).map(k => `${k}=${encodeURIComponent(q[k])}`).join('&');
  ctx.render(`
    <h1>Courses</h1>
    <form class="card row" data-submit="course-search" style="margin-bottom:18px">
      <input name="q" placeholder="Search courses…" value="${esc(q.q || '')}" style="flex:2;min-width:180px" aria-label="Search">
      <select name="category_id" style="flex:1;min-width:140px" aria-label="Category"><option value="">All categories</option>${cats.map(c => `<option value="${c.id}" ${String(c.id) === q.category_id ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}</select>
      <select name="delivery_mode" style="flex:1;min-width:140px" aria-label="Delivery mode"><option value="">Any format</option><option value="SELF_PACED" ${q.delivery_mode === 'SELF_PACED' ? 'selected' : ''}>Self-paced</option><option value="INSTRUCTOR_LED" ${q.delivery_mode === 'INSTRUCTOR_LED' ? 'selected' : ''}>Instructor-led</option></select>
      <button class="btn btn-primary" type="submit">Search</button>
    </form>
    ${res.items.length ? `<div class="grid">${res.items.map(DK.courseCard).join('')}</div>${DK.pager(res, base)}` : DK.empty('No courses match', 'Try a different search or clear the filters.')}`);
};
DK.submits['course-search'] = (f, fd) => {
  const p = new URLSearchParams();
  for (const [k, v] of fd.entries()) if (v) p.set(k, v);
  location.hash = '#/courses' + (p.toString() ? '?' + p : '');
};

DK.views.course = async (ctx) => {
  const id = ctx.params[0];
  const [course, outline] = await Promise.all([DK.get(`/courses/${id}`), DK.get(`/courses/${id}/outline`)]);
  const u = DK.state.user;
  const manage = !!u && (course.owner.id === u.id || DK.hasRole('ADMIN'));
  let enrolled = false, sessions = [];
  if (u && !manage) enrolled = (await DK.get(`/courses/${id}/enrollment`).catch(() => ({}))).enrolled;
  if (course.delivery_mode === 'INSTRUCTOR_LED' && (enrolled || manage)) sessions = await DK.get(`/courses/${id}/sessions`).catch(() => []);
  const canEnroll = u && DK.hasRole('STUDENT') && !manage && course.status === 'PUBLISHED';
  const cta = manage ? `<a class="btn btn-primary" href="#/teach/${id}">Manage this course</a>`
    : enrolled ? `<a class="btn btn-primary" href="#/learn/${id}">Continue learning</a> <button class="btn" data-action="unenroll" data-id="${id}">Unenroll</button>`
    : !u ? `<a class="btn btn-primary" href="#/login?next=${encodeURIComponent('/course/' + id)}">Log in to enroll</a>`
    : canEnroll ? `<button class="btn btn-primary" data-action="enroll" data-id="${id}">Enroll for free</button>` : '';
  ctx.render(`
    <div class="row">${DK.statusBadge(course.status)}${DK.badge(DK.modeLabel(course.delivery_mode), course.delivery_mode === 'INSTRUCTOR_LED' ? 'info' : '')}${course.category ? DK.badge(course.category.name, 'gray') : ''}</div>
    <h1>${esc(course.title)}</h1>
    <div class="row">${cta}</div>
    <div class="grid two" style="margin-top:18px">
      <div class="card stack"><h2>About this course</h2><p style="white-space:pre-wrap">${esc(course.description) || '<span class="muted">No description yet.</span>'}</p>
        ${course.prerequisites ? `<h3>Prerequisites</h3><p style="white-space:pre-wrap">${esc(course.prerequisites)}</p>` : ''}</div>
      <div class="card"><h2>Your instructor</h2><strong>${esc(course.owner.full_name)}</strong><p class="muted">${esc(course.owner.bio || 'Instructor at DigiKul')}</p>
        <div class="small muted">${course.lesson_count} lessons · ${course.enrollment_count} learners</div></div>
    </div>
    ${sessions.length ? `<h2 style="margin-top:24px">Live sessions</h2><div class="grid two">${sessions.map(s => `<div class="card"><strong>${esc(s.title)}</strong><div class="muted small">${DK.fmt(s.starts_at)} – ${DK.fmt(s.ends_at)}</div>${s.location ? `<div>📍 ${esc(s.location)}</div>` : ''}${s.meeting_url ? `<a href="${esc(s.meeting_url)}" target="_blank" rel="noopener noreferrer">Join meeting ↗</a>` : ''}${s.notes ? `<p class="small">${esc(s.notes)}</p>` : ''}</div>`).join('')}</div>` : ''}
    <h2 style="margin-top:24px">Course content</h2>
    ${outline.length ? outline.map(m => `<div class="module-title">${esc(m.title)}</div>${m.lessons.map(l => {
      const open = manage || enrolled || l.is_preview;
      return `<${open ? `a href="#/lesson/${l.id}"` : 'div'} class="lesson-row"><span>${open ? '▶️' : '🔒'}</span><span>${esc(l.title)}</span>${l.is_preview ? DK.badge('Preview', 'ok') : ''}${manage && !l.is_published ? DK.badge('Draft', 'gray') : ''}</${open ? 'a' : 'div'}>`;
    }).join('') || '<p class="muted small">No lessons yet.</p>'}`).join('') : '<p class="muted">The instructor hasn’t added content yet.</p>'}`);
};
DK.actions.enroll = async (el) => { await DK.post(`/courses/${el.dataset.id}/enroll`); DK.toast('You’re in! Happy learning 🎉', 'ok'); DK.refreshBell(); location.hash = `#/learn/${el.dataset.id}`; };
DK.actions.unenroll = async (el) => {
  if (!confirm('Unenroll from this course? Your progress, quiz attempts and grades are kept if you come back.')) return;
  await DK.api('DELETE', `/courses/${el.dataset.id}/enroll`); DK.toast('You have been unenrolled.'); DK.reload();
};

DK.views.login = async (ctx) => {
  ctx.render(`<div class="card auth"><div class="mascot">${DK.mascot()}</div><h1 style="text-align:center">Welcome back!</h1>
    <form data-submit="login" class="stack"><input type="hidden" name="next" value="${esc(ctx.query.next || '')}">
      <div class="field"><label for="email">Email</label><input id="email" name="email" type="email" required autocomplete="username"></div>
      <div class="field"><label for="password">Password</label><input id="password" name="password" type="password" required autocomplete="current-password"></div>
      <button class="btn btn-primary" type="submit" style="width:100%;justify-content:center">Log in</button></form>
    <p class="muted small" style="text-align:center">New here? <a href="#/register">Create an account</a></p></div>`);
};
DK.doLogin = async (email, password, next) => {
  const res = await DK.post('/auth/login', { email, password }, { quiet: true });
  localStorage.setItem('digikul_token', res.access_token);
  DK.state.user = res.user;
  await DK.afterAuth();
  location.hash = '#' + (next && next.startsWith('/') ? next : '/dashboard');
  if (location.hash === '#/dashboard') DK.route();
};
DK.submits.login = (f, fd) => { const d = DK.formObj(fd); return DK.doLogin(d.email, d.password, d.next); };

DK.views.register = async (ctx) => {
  ctx.render(`<div class="card auth"><div class="mascot">${DK.mascot()}</div><h1 style="text-align:center">Join DigiKul</h1>
    <form data-submit="register" class="stack">
      <div class="field"><label for="full_name">Full name</label><input id="full_name" name="full_name" required maxlength="150" autocomplete="name"></div>
      <div class="field"><label for="email">Email</label><input id="email" name="email" type="email" required autocomplete="username"></div>
      <div class="field"><label for="password">Password <span class="muted small">(min 8 characters)</span></label><input id="password" name="password" type="password" minlength="8" required autocomplete="new-password"></div>
      <div class="field"><label>I want to…</label>
        <label class="check"><input type="checkbox" name="role_student" checked> Learn (student)</label>
        <label class="check"><input type="checkbox" name="role_instructor"> Teach (instructor)</label></div>
      <button class="btn btn-primary" type="submit" style="width:100%;justify-content:center">Create account</button></form>
    <p class="muted small" style="text-align:center">Already registered? <a href="#/login">Log in</a></p></div>`);
};
DK.submits.register = async (f, fd) => {
  const d = DK.formObj(fd);
  const roles = [d.role_student ? 'STUDENT' : null, d.role_instructor ? 'INSTRUCTOR' : null].filter(Boolean);
  if (!roles.length) { DK.toast('Pick at least one role.', 'bad'); return; }
  await DK.post('/auth/register', { full_name: d.full_name, email: d.email, password: d.password, roles });
  await DK.doLogin(d.email, d.password, '/dashboard');
};
})();
