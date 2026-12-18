(() => {
const esc = DK.esc;
const TABS = [['stats', 'Overview'], ['users', 'Users'], ['categories', 'Categories'], ['courses', 'Courses'], ['audit', 'Audit log']];

DK.views.admin = async (ctx) => {
  const tab = ctx.query.tab || 'stats', q = ctx.query;
  let body = '';
  if (tab === 'stats') {
    const s = await DK.get('/admin/stats');
    const card = (n, l) => `<div class="card"><div class="stat">${n}</div>${l}</div>`;
    body = `<div class="grid">${card(s.users_total, 'users')}${card(s.users_suspended, 'suspended')}${card(s.users_by_role.STUDENT || 0, 'students')}${card(s.users_by_role.INSTRUCTOR || 0, 'instructors')}${card(s.courses_by_status.PUBLISHED || 0, 'published courses')}${card(s.courses_by_status.DRAFT || 0, 'draft courses')}${card(s.courses_by_status.ARCHIVED || 0, 'archived courses')}${card(s.active_enrollments, 'active enrollments')}${card(s.quiz_attempts, 'quiz attempts')}${card(s.assignment_submissions, 'submissions')}</div>`;
  } else if (tab === 'users') {
    const p = new URLSearchParams({ page: q.page || 1, page_size: 15 }); if (q.q) p.set('q', q.q);
    const res = await DK.get('/admin/users?' + p);
    body = `<form class="row" data-submit="admin-user-search" style="margin-bottom:12px"><input name="q" value="${esc(q.q || '')}" placeholder="Search name or email" style="max-width:320px"><button class="btn" type="submit">Search</button></form>
      <div class="table-wrap"><table class="t"><tr><th>User</th><th>Roles</th><th>Status</th><th>Joined</th><th></th></tr>${res.items.map(u => `<tr><td>${esc(u.full_name)}<div class="small muted">${esc(u.email)}</div></td>
      <td><form class="row" data-submit="admin-roles"><input type="hidden" name="id" value="${u.id}">${['STUDENT', 'INSTRUCTOR', 'ADMIN'].map(r => `<label class="check" style="margin:0"><input type="checkbox" name="${r}" ${u.roles.includes(r) ? 'checked' : ''}> ${r.slice(0, 4)}</label>`).join('')}<button class="btn btn-sm" type="submit">Save</button></form></td>
      <td>${u.is_active ? DK.badge('Active', 'ok') : DK.badge('Suspended', 'bad')}</td><td>${DK.fmtDate(u.created_at)}</td>
      <td>${u.id === DK.state.user.id ? '' : u.is_active ? `<button class="btn btn-sm btn-danger" data-action="suspend" data-id="${u.id}">Suspend</button>` : `<button class="btn btn-sm" data-action="reactivate" data-id="${u.id}">Reactivate</button>`}</td></tr>`).join('')}</table></div>
      ${DK.pager(res, '/admin?tab=users' + (q.q ? '&q=' + encodeURIComponent(q.q) : ''))}`;
  } else if (tab === 'categories') {
    const cats = await DK.get('/categories');
    body = `<form class="row" data-submit="admin-add-cat" style="margin-bottom:14px"><input name="name" placeholder="New category" required style="max-width:300px"><button class="btn btn-primary" type="submit">Add</button></form>
      ${cats.map(c => `<div class="card row between" style="margin-bottom:8px"><span>${esc(c.name)}</span><span class="row"><button class="btn btn-sm" data-action="rename-cat" data-id="${c.id}" data-name="${esc(c.name)}">Rename</button><button class="btn btn-sm btn-danger" data-action="del-cat" data-id="${c.id}">Delete</button></span></div>`).join('') || '<p class="muted">No categories yet.</p>'}`;
  } else if (tab === 'courses') {
    const p = new URLSearchParams({ page: q.page || 1, page_size: 15 }); if (q.status) p.set('status', q.status);
    const res = await DK.get('/admin/courses?' + p);
    body = `<div class="row" style="margin-bottom:12px">${['', 'DRAFT', 'PUBLISHED', 'ARCHIVED'].map(s => `<a class="btn btn-sm ${(q.status || '') === s ? 'btn-primary' : ''}" href="#/admin?tab=courses${s ? '&status=' + s : ''}">${s || 'All'}</a>`).join('')}</div>
      <div class="table-wrap"><table class="t"><tr><th>Course</th><th>Instructor</th><th>Status</th><th>Learners</th><th>Moderate</th></tr>${res.items.map(c => `<tr><td><a href="#/course/${c.id}">${esc(c.title)}</a></td><td>${esc(c.owner.full_name)}</td><td>${DK.statusBadge(c.status)}</td><td>${c.enrollment_count}</td>
      <td>${c.status === 'PUBLISHED' ? `<button class="btn btn-sm btn-danger" data-action="moderate" data-id="${c.id}" data-do="UNPUBLISH">Unpublish</button> <button class="btn btn-sm btn-danger" data-action="moderate" data-id="${c.id}" data-do="ARCHIVE">Archive</button>` : ''}</td></tr>`).join('')}</table></div>${DK.pager(res, '/admin?tab=courses' + (q.status ? '&status=' + q.status : ''))}`;
  } else {
    const res = await DK.get(`/admin/audit-logs?page=${q.page || 1}&page_size=25`);
    body = `<div class="table-wrap"><table class="t"><tr><th>When</th><th>Actor</th><th>Action</th><th>Entity</th><th>Detail</th></tr>${res.items.map(l => `<tr><td>${DK.fmt(l.created_at)}</td><td>${l.actor_id ?? '—'}</td><td><code>${esc(l.action)}</code></td><td>${esc(l.entity_type)} ${l.entity_id ?? ''}</td><td>${esc(l.detail || '')}</td></tr>`).join('')}</table></div>${DK.pager(res, '/admin?tab=audit')}`;
  }
  ctx.render(`<h1>Administration</h1>${DK.tabs('/admin', tab, TABS)}${body}`);
};
DK.submits['admin-user-search'] = (f, fd) => { location.hash = '#/admin?tab=users' + (fd.get('q') ? '&q=' + encodeURIComponent(fd.get('q')) : ''); };
DK.submits['admin-roles'] = async (f, fd) => {
  const roles = ['STUDENT', 'INSTRUCTOR', 'ADMIN'].filter(r => fd.get(r));
  await DK.put(`/admin/users/${fd.get('id')}/roles`, { roles }); DK.toast('Roles updated', 'ok'); DK.reload();
};
DK.actions.suspend = async (el) => { if (confirm('Suspend this account? They will be logged out immediately.')) { await DK.post(`/admin/users/${el.dataset.id}/suspend`); DK.reload(); } };
DK.actions.reactivate = async (el) => { await DK.post(`/admin/users/${el.dataset.id}/reactivate`); DK.reload(); };
DK.submits['admin-add-cat'] = async (f, fd) => { await DK.post('/admin/categories', { name: fd.get('name') }); DK.reload(); };
DK.actions['rename-cat'] = async (el) => { const n = prompt('Category name', el.dataset.name); if (n && n.trim()) { await DK.patch(`/admin/categories/${el.dataset.id}`, { name: n.trim() }); DK.reload(); } };
DK.actions['del-cat'] = async (el) => { if (confirm('Delete this category?')) { await DK.del(`/admin/categories/${el.dataset.id}`); DK.reload(); } };
DK.actions.moderate = async (el) => {
  const reason = prompt(`Reason for ${el.dataset.do.toLowerCase()} (the instructor will see this):`);
  if (!reason || reason.trim().length < 3) return;
  await DK.post(`/admin/courses/${el.dataset.id}/moderate`, { action: el.dataset.do, reason: reason.trim() }); DK.toast('Course moderated', 'ok'); DK.reload();
};
})();
