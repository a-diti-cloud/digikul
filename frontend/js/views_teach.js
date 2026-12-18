(() => {
const esc = DK.esc;
const catOptions = (cats, sel) => `<option value="">— none —</option>${cats.map(c => `<option value="${c.id}" ${c.id === sel ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}`;

DK.views.teachList = async (ctx) => {
  const mine = await DK.get('/courses/mine');
  ctx.render(`<div class="row between"><h1>Teach</h1><a class="btn btn-primary" href="#/teach/new">+ New course</a></div>
    ${mine.length ? `<div class="grid">${mine.map(c => `<a class="card course-card" href="#/teach/${c.id}"><div class="row">${DK.statusBadge(c.status)}${DK.badge(DK.modeLabel(c.delivery_mode), 'gray')}</div><h3>${esc(c.title)}</h3><div class="small muted">${c.enrollment_count} learners · ${c.lesson_count} published lessons</div></a>`).join('')}</div>`
      : DK.empty('Let’s create your first course', 'Add modules and lessons, then publish when you’re ready.', '<a class="btn btn-primary" href="#/teach/new">Create a course</a>')}`);
};

DK.views.teachNew = async (ctx) => {
  const cats = await DK.get('/categories');
  ctx.render(`<a href="#/teach">← Back</a><h1>New course</h1>
    <form class="card stack" data-submit="create-course" style="max-width:640px">
      <div class="field"><label for="t">Title</label><input id="t" name="title" required minlength="3" maxlength="200"></div>
      <div class="field"><label for="d">Description</label><textarea id="d" name="description"></textarea></div>
      <div class="field"><label for="p">Prerequisites</label><textarea id="p" name="prerequisites"></textarea></div>
      <div class="row"><div class="field" style="flex:1"><label>Category</label><select name="category_id">${catOptions(cats)}</select></div>
      <div class="field" style="flex:1"><label>Delivery mode</label><select name="delivery_mode"><option value="SELF_PACED">Self-paced</option><option value="INSTRUCTOR_LED">Instructor-led (scheduled sessions)</option></select></div></div>
      <button class="btn btn-primary" type="submit">Create draft</button></form>`);
};
DK.submits['create-course'] = async (f, fd) => {
  const d = DK.formObj(fd);
  const c = await DK.post('/courses', { title: d.title, description: d.description, prerequisites: d.prerequisites || null, category_id: d.category_id ? +d.category_id : null, delivery_mode: d.delivery_mode });
  DK.toast('Draft created', 'ok'); location.hash = `#/teach/${c.id}`;
};

const TABS = [['details', 'Details'], ['content', 'Content'], ['quizzes', 'Quizzes'], ['assignments', 'Assignments'], ['sessions', 'Sessions'], ['announcements', 'Announcements'], ['students', 'Students'], ['grading', 'Grading']];

DK.views.teachCourse = async (ctx) => {
  const id = ctx.params[0], tab = ctx.query.tab || 'details';
  const course = await DK.get(`/courses/${id}`);
  if (course.owner.id !== DK.state.user.id && !DK.hasRole('ADMIN')) throw new DK.ApiError('Only the course owner can manage this course.', 403);
  const body = await TAB[tab](id, course);
  ctx.render(`<a href="#/teach">← All my courses</a>
    <div class="row between"><div><div class="row">${DK.statusBadge(course.status)}${DK.badge(DK.modeLabel(course.delivery_mode), 'gray')}</div><h1>${esc(course.title)}</h1></div>
    <a class="btn" href="#/course/${id}">View public page</a></div>${DK.tabs(`/teach/${id}`, tab, TABS)}${body}`);
};

const TAB = {};

TAB.details = async (id, c) => {
  const cats = await DK.get('/categories');
  return `<form class="card stack" data-submit="update-course" style="max-width:680px"><input type="hidden" name="id" value="${id}">
    <div class="field"><label>Title</label><input name="title" value="${esc(c.title)}" required minlength="3"></div>
    <div class="field"><label>Description</label><textarea name="description">${esc(c.description)}</textarea></div>
    <div class="field"><label>Prerequisites</label><textarea name="prerequisites">${esc(c.prerequisites || '')}</textarea></div>
    <div class="row"><div class="field" style="flex:1"><label>Category</label><select name="category_id">${catOptions(cats, c.category && c.category.id)}</select></div>
    <div class="field" style="flex:1"><label>Delivery mode</label><select name="delivery_mode"><option value="SELF_PACED" ${c.delivery_mode === 'SELF_PACED' ? 'selected' : ''}>Self-paced</option><option value="INSTRUCTOR_LED" ${c.delivery_mode === 'INSTRUCTOR_LED' ? 'selected' : ''}>Instructor-led</option></select></div></div>
    <div class="row"><button class="btn btn-primary" type="submit">Save changes</button>
    ${c.status === 'DRAFT' ? `<button type="button" class="btn" data-action="publish-course" data-id="${id}">🚀 Publish course</button>` : ''}
    ${c.status === 'PUBLISHED' ? `<button type="button" class="btn btn-danger" data-action="archive-course" data-id="${id}">Archive course</button>` : ''}</div>
    <p class="muted small">Status flow: Draft → Published → Archived. Publishing needs no approval. Students need at least one published lesson to learn anything, so add content first.</p></form>`;
};
DK.submits['update-course'] = async (f, fd) => {
  const d = DK.formObj(fd);
  await DK.patch(`/courses/${d.id}`, { title: d.title, description: d.description, prerequisites: d.prerequisites || null, category_id: d.category_id ? +d.category_id : null, delivery_mode: d.delivery_mode });
  DK.toast('Saved', 'ok'); DK.reload();
};
DK.actions['publish-course'] = async (el) => { await DK.post(`/courses/${el.dataset.id}/publish`); DK.toast('Published! 🎉', 'ok'); DK.reload(); };
DK.actions['archive-course'] = async (el) => { if (!confirm('Archive this course? New students will no longer find it; current students keep access.')) return; await DK.post(`/courses/${el.dataset.id}/archive`); DK.reload(); };

// ---- Content ----
TAB.content = async (id) => {
  const outline = await DK.get(`/courses/${id}/outline`);
  const lessons = await Promise.all(outline.flatMap(m => m.lessons).map(l => DK.get(`/lessons/${l.id}`)));
  const by = Object.fromEntries(lessons.map(l => [l.id, l]));
  const flag = (l, field, label, on) => `<button class="btn btn-sm ${on ? 'btn-primary' : ''}" data-action="toggle-lesson" data-id="${l.id}" data-field="${field}" data-value="${on ? 0 : 1}">${label}</button>`;
  return `<div id="content-root" data-course="${id}">${outline.map(m => `<div class="card" data-module="${m.id}" style="margin-bottom:14px">
    <div class="row between"><strong>${esc(m.title)}</strong><span class="row"><button class="btn btn-sm" data-action="move-module" data-id="${m.id}" data-dir="-1" aria-label="Move up">↑</button><button class="btn btn-sm" data-action="move-module" data-id="${m.id}" data-dir="1" aria-label="Move down">↓</button>
      <button class="btn btn-sm" data-action="rename-module" data-id="${m.id}" data-title="${esc(m.title)}">Rename</button><button class="btn btn-sm btn-danger" data-action="del-module" data-id="${m.id}">Delete</button></span></div>
    ${m.lessons.map(l => { const d = by[l.id]; return `<div class="q" data-lesson="${l.id}" data-mod="${m.id}"><div class="row between"><span><strong>${esc(l.title)}</strong> ${l.is_preview ? DK.badge('Preview', 'ok') : ''} ${l.is_published ? '' : DK.badge('Draft', 'gray')} ${l.is_required ? '' : DK.badge('Optional', 'gray')}</span>
      <span class="row"><button class="btn btn-sm" data-action="move-lesson" data-id="${l.id}" data-mod="${m.id}" data-dir="-1" aria-label="Move up">↑</button><button class="btn btn-sm" data-action="move-lesson" data-id="${l.id}" data-mod="${m.id}" data-dir="1" aria-label="Move down">↓</button>
      ${flag(l, 'is_published', l.is_published ? 'Published' : 'Publish', l.is_published)}${flag(l, 'is_preview', 'Preview', l.is_preview)}${flag(l, 'is_required', 'Required', l.is_required)}</span></div>
      ${d.materials.map(mt => `<div class="row small" style="margin-top:6px"><span>${{ TEXT: '📝', VIDEO: '🎬', DOCUMENT: '📄' }[mt.kind]} ${esc(mt.title)}</span><button class="btn btn-sm btn-danger" data-action="del-material" data-id="${mt.id}">Remove</button></div>`).join('')}
      <details class="box"><summary>Add material</summary>
        <form data-submit="add-text" class="stack"><input type="hidden" name="lesson" value="${l.id}"><input name="title" placeholder="Text title" required><textarea name="text_content" placeholder="Lesson text…" required></textarea><button class="btn btn-sm" type="submit">Add text</button></form><hr>
        <form data-submit="add-video" class="stack"><input type="hidden" name="lesson" value="${l.id}"><input name="title" placeholder="Video title" required><input name="url" type="url" placeholder="https://…" required><button class="btn btn-sm" type="submit">Add video link</button></form><hr>
        <form data-submit="add-file" class="stack"><input type="hidden" name="lesson" value="${l.id}"><input name="title" placeholder="Document title" required><input type="file" name="file" required><button class="btn btn-sm" type="submit">Upload document</button></form></details></div>`; }).join('')}
    <form data-submit="add-lesson" class="row" style="margin-top:8px"><input type="hidden" name="module" value="${m.id}"><input name="title" placeholder="New lesson title" required style="flex:1;min-width:160px">
      <label class="check" style="margin:0"><input type="checkbox" name="is_preview"> Preview</label><label class="check" style="margin:0"><input type="checkbox" name="is_published" checked> Published</label><button class="btn btn-sm" type="submit">+ Lesson</button></form></div>`).join('')}
    <form data-submit="add-module" class="card row"><input type="hidden" name="course" value="${id}"><input name="title" placeholder="New module title" required style="flex:1"><button class="btn btn-primary" type="submit">+ Add module</button></form></div>`;
};
DK.submits['add-module'] = async (f, fd) => { await DK.post(`/courses/${fd.get('course')}/modules`, { title: fd.get('title') }); DK.reload(); };
DK.submits['add-lesson'] = async (f, fd) => { await DK.post(`/modules/${fd.get('module')}/lessons`, { title: fd.get('title'), is_preview: !!fd.get('is_preview'), is_published: !!fd.get('is_published') }); DK.reload(); };
DK.submits['add-text'] = async (f, fd) => { await DK.post(`/lessons/${fd.get('lesson')}/materials`, { kind: 'TEXT', title: fd.get('title'), text_content: fd.get('text_content') }); DK.reload(); };
DK.submits['add-video'] = async (f, fd) => { await DK.post(`/lessons/${fd.get('lesson')}/materials`, { kind: 'VIDEO', title: fd.get('title'), url: fd.get('url') }); DK.reload(); };
DK.submits['add-file'] = async (f, fd) => { const b = new FormData(); b.set('title', fd.get('title')); b.set('file', fd.get('file')); await DK.api('POST', `/lessons/${fd.get('lesson')}/materials/upload`, b); DK.toast('Uploaded', 'ok'); DK.reload(); };
DK.actions['toggle-lesson'] = async (el) => { await DK.patch(`/lessons/${el.dataset.id}`, { [el.dataset.field]: el.dataset.value === '1' }); DK.reload(); };
DK.actions['del-material'] = async (el) => { if (confirm('Remove this material?')) { await DK.del(`/materials/${el.dataset.id}`); DK.reload(); } };
DK.actions['del-module'] = async (el) => { if (confirm('Delete this module and its lessons?')) { await DK.del(`/modules/${el.dataset.id}`); DK.reload(); } };
DK.actions['rename-module'] = async (el) => { const t = prompt('Module title', el.dataset.title); if (t && t.trim()) { await DK.patch(`/modules/${el.dataset.id}`, { title: t.trim() }); DK.reload(); } };
const reorder = async (selector, id, dir, url) => {
  const ids = [...document.querySelectorAll(selector)].map(e => +(e.dataset.module || e.dataset.lesson));
  const i = ids.indexOf(+id), j = i + (+dir);
  if (j < 0 || j >= ids.length) return;
  [ids[i], ids[j]] = [ids[j], ids[i]];
  await DK.put(url, { ids }); DK.reload();
};
DK.actions['move-module'] = (el) => reorder('[data-module]', el.dataset.id, el.dataset.dir, `/courses/${document.getElementById('content-root').dataset.course}/modules/order`);
DK.actions['move-lesson'] = (el) => reorder(`[data-lesson][data-mod="${el.dataset.mod}"]`, el.dataset.id, el.dataset.dir, `/modules/${el.dataset.mod}/lessons/order`);

// ---- Quizzes ----
TAB.quizzes = async (id) => {
  const qs = await DK.get(`/courses/${id}/quizzes`);
  return `<div class="stack"><h2>Quizzes</h2>${qs.length ? qs.map(q => `<div class="card row between"><span><a href="#/quiz/${q.id}"><strong>${esc(q.title)}</strong></a> ${q.is_published ? DK.badge('Published', 'ok') : DK.badge('Draft', 'gray')}
      <span class="muted small"> ${q.question_count} questions · ${q.max_attempts} attempt(s) · ${q.time_limit_minutes ? q.time_limit_minutes + ' min' : 'untimed'}</span></span>
      ${q.is_published ? '' : `<button class="btn btn-sm btn-primary" data-action="publish-quiz" data-id="${q.id}">Publish</button>`}</div>`).join('') : '<p class="muted">No quizzes yet.</p>'}
    <h2>Create a quiz</h2>
    <form class="card stack" data-submit="create-quiz" id="quizbuilder"><input type="hidden" name="course" value="${id}">
      <div class="field"><label>Title</label><input name="title" required></div><div class="field"><label>Description</label><textarea name="description"></textarea></div>
      <div class="row"><div class="field"><label>Time limit (minutes, optional)</label><input type="number" name="time_limit_minutes" min="1" max="600"></div><div class="field"><label>Max attempts</label><input type="number" name="max_attempts" min="1" max="20" value="1" required></div></div>
      <label class="check"><input type="checkbox" name="is_published"> Publish immediately (students get notified)</label>
      <div id="qb"></div>
      <div class="row"><button type="button" class="btn btn-sm" data-action="qb-add" data-kind="MCQ">+ Multiple choice</button><button type="button" class="btn btn-sm" data-action="qb-add" data-kind="TRUE_FALSE">+ True / False</button><button type="button" class="btn btn-sm" data-action="qb-add" data-kind="DESCRIPTIVE">+ Descriptive</button></div>
      <p class="muted small">Multiple-choice and true/false questions are graded automatically; descriptive answers are graded by you. Questions can’t be edited after creation, so double-check them.</p>
      <button class="btn btn-primary" type="submit">Create quiz</button></form></div>`;
};
let uid = 0;
DK.actions['qb-add'] = (el) => {
  const kind = el.dataset.kind, n = ++uid;
  const head = `<div class="row between"><strong>${{ MCQ: 'Multiple choice', TRUE_FALSE: 'True / False', DESCRIPTIVE: 'Descriptive' }[kind]}</strong><button type="button" class="btn btn-sm btn-danger" data-action="qb-del">✕</button></div>
    <div class="field"><input class="qt" placeholder="Question text" required></div><div class="row small">Points <input class="qp" type="number" min="0.5" step="0.5" value="1" style="max-width:90px"></div>`;
  const tail = kind === 'MCQ' ? [0, 1, 2, 3].map(i => `<label class="check"><input type="radio" name="c${n}" value="${i}" ${i === 0 ? 'checked' : ''}><input class="ot" placeholder="Option ${i + 1}${i < 2 ? '' : ' (optional)'}"></label>`).join('')
    : kind === 'TRUE_FALSE' ? '<div class="field"><label>Correct answer</label><select class="tf"><option value="true">True</option><option value="false">False</option></select></div>' : '';
  const div = document.createElement('div'); div.className = 'q'; div.dataset.kind = kind; div.innerHTML = head + tail;
  document.getElementById('qb').appendChild(div);
};
DK.actions['qb-del'] = (el) => el.closest('.q').remove();
DK.submits['create-quiz'] = async (f, fd) => {
  const questions = [];
  for (const b of f.querySelectorAll('#qb .q')) {
    const kind = b.dataset.kind, q = { kind, text: b.querySelector('.qt').value.trim(), points: +b.querySelector('.qp').value || 1 };
    if (kind === 'MCQ') {
      const correct = +b.querySelector('input[type=radio]:checked').value;
      q.options = [...b.querySelectorAll('.ot')].map((o, i) => ({ text: o.value.trim(), is_correct: i === correct })).filter(o => o.text);
      if (q.options.length < 2 || !q.options.some(o => o.is_correct)) throw new Error('Each multiple-choice question needs at least 2 options, with the correct one filled in.');
    } else if (kind === 'TRUE_FALSE') q.correct_bool = b.querySelector('.tf').value === 'true';
    questions.push(q);
  }
  if (!questions.length) throw new Error('Add at least one question.');
  await DK.post(`/courses/${fd.get('course')}/quizzes`, { title: fd.get('title'), description: fd.get('description') || null, time_limit_minutes: fd.get('time_limit_minutes') ? +fd.get('time_limit_minutes') : null, max_attempts: +fd.get('max_attempts'), is_published: !!fd.get('is_published'), questions });
  DK.toast('Quiz created', 'ok'); DK.reload();
};
DK.actions['publish-quiz'] = async (el) => { await DK.patch(`/quizzes/${el.dataset.id}`, { is_published: true }); DK.toast('Quiz published', 'ok'); DK.reload(); };

// ---- Assignments ----
TAB.assignments = async (id) => {
  const as = await DK.get(`/courses/${id}/assignments`);
  return `<div class="stack"><h2>Assignments</h2>${as.length ? as.map(a => `<div class="card row between"><span><a href="#/assignment/${a.id}"><strong>${esc(a.title)}</strong></a> <span class="muted small">due ${a.due_at ? DK.fmt(a.due_at) : 'any time'} · ${DK.num(a.max_points)} pts</span></span>${a.is_published ? '' : DK.badge('Draft', 'gray')}</div>`).join('') : '<p class="muted">No assignments yet.</p>'}
    <h2>Create an assignment</h2><form class="card stack" data-submit="create-assignment"><input type="hidden" name="course" value="${id}">
      <div class="field"><label>Title</label><input name="title" required></div><div class="field"><label>Instructions</label><textarea name="instructions"></textarea></div>
      <div class="row"><div class="field"><label>Deadline (your local time)</label><input type="datetime-local" name="due_at"></div><div class="field"><label>Max points</label><input type="number" name="max_points" value="100" min="1" step="0.5"></div><div class="field"><label>Max submissions</label><input type="number" name="max_submissions" value="1" min="1" max="20"></div></div>
      <div class="row"><label class="check"><input type="checkbox" name="accepts_text" checked> Accept text</label><label class="check"><input type="checkbox" name="accepts_file"> Accept file</label><label class="check"><input type="checkbox" name="allow_late"> Allow late submissions</label></div>
      <p class="muted small">Max submissions = 1 means students cannot resubmit.</p><button class="btn btn-primary" type="submit">Create assignment</button></form></div>`;
};
DK.submits['create-assignment'] = async (f, fd) => {
  if (!fd.get('accepts_text') && !fd.get('accepts_file')) throw new Error('Choose text, file, or both.');
  await DK.post(`/courses/${fd.get('course')}/assignments`, { title: fd.get('title'), instructions: fd.get('instructions') || '', due_at: DK.iso(fd.get('due_at')), max_points: +fd.get('max_points'), max_submissions: +fd.get('max_submissions'), accepts_text: !!fd.get('accepts_text'), accepts_file: !!fd.get('accepts_file'), allow_late: !!fd.get('allow_late'), is_published: true });
  DK.toast('Assignment created — students were notified', 'ok'); DK.reload();
};

// ---- Sessions ----
TAB.sessions = async (id, c) => {
  if (c.delivery_mode !== 'INSTRUCTOR_LED') return DK.empty('This is a self-paced course', 'Switch the delivery mode to “Instructor-led” in Details to schedule live sessions.', '', false);
  const ss = await DK.get(`/courses/${id}/sessions`);
  return `<div class="stack"><h2>Scheduled sessions</h2>${ss.length ? ss.map(s => `<div class="card row between"><span><strong>${esc(s.title)}</strong><div class="muted small">${DK.fmt(s.starts_at)} – ${DK.fmt(s.ends_at)} ${s.location ? '· 📍 ' + esc(s.location) : ''} ${s.meeting_url ? `· <a href="${esc(s.meeting_url)}" target="_blank" rel="noopener noreferrer">meeting link</a>` : ''}</div></span><button class="btn btn-sm btn-danger" data-action="del-session" data-course="${id}" data-id="${s.id}">Delete</button></div>`).join('') : '<p class="muted">No sessions yet.</p>'}
    <h2>Add a session</h2><form class="card stack" data-submit="add-session"><input type="hidden" name="course" value="${id}"><div class="field"><label>Title</label><input name="title" required></div>
      <div class="row"><div class="field"><label>Starts</label><input type="datetime-local" name="starts_at" required></div><div class="field"><label>Ends</label><input type="datetime-local" name="ends_at" required></div></div>
      <div class="field"><label>Meeting link (Zoom, Meet, …)</label><input type="url" name="meeting_url" placeholder="https://…"></div><div class="field"><label>Location (optional)</label><input name="location"></div><div class="field"><label>Notes</label><textarea name="notes"></textarea></div>
      <button class="btn btn-primary" type="submit">Schedule session</button></form></div>`;
};
DK.submits['add-session'] = async (f, fd) => { await DK.post(`/courses/${fd.get('course')}/sessions`, { title: fd.get('title'), starts_at: DK.iso(fd.get('starts_at')), ends_at: DK.iso(fd.get('ends_at')), meeting_url: fd.get('meeting_url') || null, location: fd.get('location') || null, notes: fd.get('notes') || null }); DK.toast('Session scheduled', 'ok'); DK.reload(); };
DK.actions['del-session'] = async (el) => { if (confirm('Delete this session?')) { await DK.del(`/courses/${el.dataset.course}/sessions/${el.dataset.id}`); DK.reload(); } };

// ---- Announcements ----
TAB.announcements = async (id) => {
  const an = await DK.get(`/courses/${id}/announcements`);
  return `<div class="stack"><h2>Announcements</h2><form class="card stack" data-submit="post-announcement"><input type="hidden" name="course" value="${id}"><div class="field"><label>Title</label><input name="title" required></div><div class="field"><label>Message</label><textarea name="body" required></textarea></div><button class="btn btn-primary" type="submit">Post & notify students</button></form>
    ${an.map(a => `<div class="card"><strong>${esc(a.title)}</strong> <span class="muted small">${DK.fmt(a.created_at)}</span><p style="white-space:pre-wrap">${esc(a.body)}</p></div>`).join('')}</div>`;
};
DK.submits['post-announcement'] = async (f, fd) => { await DK.post(`/courses/${fd.get('course')}/announcements`, { title: fd.get('title'), body: fd.get('body') }); DK.toast('Posted', 'ok'); DK.reload(); };

// ---- Students & grades ----
TAB.students = async (id) => {
  const [roster, grades] = await Promise.all([DK.get(`/courses/${id}/students`), DK.get(`/courses/${id}/grades`)]);
  const g = Object.fromEntries(grades.map(x => [x.student_id, x]));
  return roster.length ? `<div class="table-wrap"><table class="t"><tr><th>Student</th><th>Status</th><th>Enrolled</th><th>Progress</th><th>Quizzes</th><th>Assignments</th><th>Overall</th></tr>
    ${roster.map(r => { const x = g[r.student_id] || {}; return `<tr><td>${esc(r.student_name)}<div class="small muted">${esc(r.student_email)}</div></td><td>${DK.statusBadge(r.status)}</td><td>${DK.fmtDate(r.enrolled_at)}</td><td>${r.progress_percent}%</td><td>${DK.pct(x.quiz_percent)}</td><td>${DK.pct(x.assignment_percent)}</td><td><strong>${DK.pct(x.overall_percent)}</strong></td></tr>`; }).join('')}</table></div>`
    : DK.empty('No students yet', 'Once learners enroll they will appear here.');
};

// ---- Grading ----
TAB.grading = async (id) => {
  const [pending, as] = await Promise.all([DK.get(`/courses/${id}/quiz-attempts/pending`), DK.get(`/courses/${id}/assignments`)]);
  const subs = await Promise.all(as.map(a => DK.get(`/assignments/${a.id}/submissions`)));
  return `<h2>Quiz attempts awaiting review</h2>${pending.length ? pending.map(a => `<div class="card row between" style="margin-bottom:8px"><span>${esc(a.student_name)} — ${esc(a.quiz_title)} (attempt ${a.attempt_no})</span><a class="btn btn-sm btn-primary" href="#/attempt/${a.id}">Grade</a></div>`).join('') : '<p class="muted">Nothing waiting. 🎉</p>'}
    <h2 style="margin-top:24px">Assignment submissions</h2>
    ${as.map((a, i) => `<h3>${esc(a.title)} <span class="muted small">(max ${DK.num(a.max_points)})</span></h3>${subs[i].length ? subs[i].map(s => `<div class="card stack" style="margin-bottom:10px"><div class="row between"><strong>${esc(s.student_name)} — #${s.attempt_no}</strong><span class="small muted">${DK.fmt(s.submitted_at)} ${s.is_late ? DK.badge('Late', 'bad') : ''}</span></div>
      ${s.text_content ? `<p class="lesson-text">${esc(s.text_content)}</p>` : ''}${s.has_file ? `<div><button class="btn btn-sm" data-action="dl-sub" data-id="${s.id}" data-name="${esc(s.original_filename)}">📎 ${esc(s.original_filename)}</button></div>` : ''}
      <form class="row" data-submit="grade-sub"><input type="hidden" name="id" value="${s.id}"><input type="number" name="points" min="0" max="${a.max_points}" step="0.5" required placeholder="Points" value="${s.points ?? ''}" style="max-width:130px"><input name="feedback" placeholder="Feedback" value="${esc(s.feedback || '')}" style="flex:1;min-width:160px"><button class="btn btn-sm btn-primary" type="submit">${s.points != null ? 'Update grade' : 'Save grade'}</button></form></div>`).join('') : '<p class="muted small">No submissions yet.</p>'}`).join('') || '<p class="muted">No assignments.</p>'}`;
};
DK.submits['grade-sub'] = async (f, fd) => { await DK.put(`/submissions/${fd.get('id')}/grade`, { points: +fd.get('points'), feedback: fd.get('feedback') || null }); DK.toast('Grade saved — student notified', 'ok'); };
})();
