(() => {
const esc = DK.esc;

// ---------- Dashboard ----------
DK.views.dashboard = async (ctx) => {
  const u = DK.state.user;
  let html = '';
  if (DK.hasRole('STUDENT')) {
    const enr = await DK.get('/enrollments/mine?status=ACTIVE');
    html += `<section class="hero" style="grid-template-columns:1fr auto;padding-top:0"><div><h1>Hey ${esc(u.full_name.split(' ')[0])}! 👋</h1>
      <p class="muted">${enr.length ? 'Pick up where you left off.' : 'Ready to learn something new today?'}</p></div></section>
      <h2>Your courses</h2>
      ${enr.length ? `<div class="grid">${enr.map(e => `<a class="card course-card" href="#/learn/${e.course_id}"><h3>${esc(e.course_title)}</h3><div class="small muted">${esc(e.instructor)} · ${DK.modeLabel(e.delivery_mode)}</div>${DK.bar(e.progress_percent)}<div class="small">${e.progress_percent}% complete</div></a>`).join('')}</div>`
        : DK.empty('You haven’t enrolled in anything yet', 'Browse the catalogue and join your first course — Digi will be cheering you on!', '<a class="btn btn-primary" href="#/courses">Find a course</a>')}`;
  }
  if (DK.hasRole('INSTRUCTOR')) {
    const mine = await DK.get('/courses/mine');
    html += `<h2 style="margin-top:28px">${DK.hasRole('STUDENT') ? 'Courses you teach' : `Welcome, ${esc(u.full_name.split(' ')[0])}!`}</h2>
      ${mine.length ? `<div class="grid">${mine.map(c => `<a class="card course-card" href="#/teach/${c.id}"><div class="row">${DK.statusBadge(c.status)}${DK.badge(DK.modeLabel(c.delivery_mode), 'gray')}</div><h3>${esc(c.title)}</h3><div class="small muted">${c.enrollment_count} learners · ${c.lesson_count} lessons</div></a>`).join('')}</div>`
        : DK.empty('No courses yet', 'Create your first course — you can publish it whenever you’re ready, no approval needed.', '<a class="btn btn-primary" href="#/teach/new">Create a course</a>')}`;
  }
  if (DK.hasRole('ADMIN')) {
    const s = await DK.get('/admin/stats');
    html += `<h2 style="margin-top:28px">Platform at a glance</h2><div class="grid">
      <div class="card"><div class="stat">${s.users_total}</div>users</div>
      <div class="card"><div class="stat">${(s.courses_by_status.PUBLISHED || 0)}</div>published courses</div>
      <div class="card"><div class="stat">${s.active_enrollments}</div>active enrollments</div></div>
      <p><a class="btn" href="#/admin">Open admin</a></p>`;
  }
  ctx.render(html || DK.empty('Welcome to DigiKul', ''));
};

// ---------- My learning ----------
DK.views.myLearning = async (ctx) => {
  const all = await DK.get('/enrollments/mine');
  const active = all.filter(e => e.status === 'ACTIVE'), past = all.filter(e => e.status !== 'ACTIVE');
  ctx.render(`<h1>My learning</h1>
    ${active.length ? `<div class="grid">${active.map(e => `<div class="card stack"><h3><a href="#/learn/${e.course_id}">${esc(e.course_title)}</a></h3><div class="small muted">Enrolled ${DK.fmtDate(e.enrolled_at)}</div>${DK.bar(e.progress_percent)}<div class="small">${e.progress_percent}% complete</div>
      <div class="row"><a class="btn btn-primary btn-sm" href="#/learn/${e.course_id}">Continue</a><button class="btn btn-sm" data-action="unenroll" data-id="${e.course_id}">Unenroll</button></div></div>`).join('')}</div>`
      : DK.empty('Nothing here yet', 'Your enrolled courses will show up here.', '<a class="btn btn-primary" href="#/courses">Browse courses</a>')}
    ${past.length ? `<h2 style="margin-top:28px">Enrollment history</h2><div class="table-wrap"><table class="t"><tr><th>Course</th><th>Enrolled</th><th>Left</th><th>Progress kept</th><th></th></tr>
      ${past.map(e => `<tr><td>${esc(e.course_title)}</td><td>${DK.fmtDate(e.enrolled_at)}</td><td>${DK.fmtDate(e.unenrolled_at)}</td><td>${e.progress_percent}%</td><td>${e.course_status === 'PUBLISHED' ? `<button class="btn btn-sm" data-action="enroll" data-id="${e.course_id}">Re-enroll</button>` : ''}</td></tr>`).join('')}</table></div>` : ''}`);
};

// ---------- Course learning page ----------
DK.views.learn = async (ctx) => {
  const id = ctx.params[0], tab = ctx.query.tab || 'lessons';
  const course = await DK.get(`/courses/${id}`);
  const manage = course.owner.id === DK.state.user.id || DK.hasRole('ADMIN');
  const enr = manage ? { enrolled: true } : await DK.get(`/courses/${id}/enrollment`);
  if (!enr.enrolled) { ctx.render(`<h1>${esc(course.title)}</h1>${DK.empty('You’re not enrolled', 'Enroll to unlock lessons, quizzes and assignments.', `<a class="btn btn-primary" href="#/course/${id}">View course</a>`)}`); return; }
  const progress = manage ? null : await DK.get(`/courses/${id}/progress`).catch(() => null);
  let body = '';
  if (tab === 'lessons') {
    const outline = await DK.get(`/courses/${id}/outline`);
    body = (outline.length ? outline.map(m => `<div class="module-title">${esc(m.title)}</div>${m.lessons.map(l => `<a class="lesson-row" href="#/lesson/${l.id}"><span class="tick ${l.completed ? 'done' : ''}">${l.completed ? '✓' : ''}</span><span>${esc(l.title)}</span>${l.is_preview ? DK.badge('Preview', 'ok') : ''}${l.is_required ? '' : DK.badge('Optional', 'gray')}</a>`).join('') || '<p class="muted small">No lessons yet.</p>'}`).join('')
      : DK.empty('No lessons yet', 'Your instructor is still preparing the content.'));
  } else if (tab === 'quizzes') {
    const qs = await DK.get(`/courses/${id}/quizzes`);
    body = qs.length ? `<div class="grid two">${qs.map(q => `<a class="card course-card" href="#/quiz/${q.id}"><h3>${esc(q.title)}</h3><div class="small muted">${q.question_count} questions · ${q.time_limit_minutes ? q.time_limit_minutes + ' min' : 'untimed'} · ${q.attempts_left ?? q.max_attempts} of ${q.max_attempts} attempts left</div>${q.best_score != null ? `<div>Best score: <strong>${DK.num(q.best_score)}/${DK.num(q.max_score)}</strong></div>` : ''}</a>`).join('')}</div>` : DK.empty('No quizzes yet', '');
  } else if (tab === 'assignments') {
    const as = await DK.get(`/courses/${id}/assignments`);
    body = as.length ? `<div class="grid two">${as.map(a => `<a class="card course-card" href="#/assignment/${a.id}"><h3>${esc(a.title)}</h3><div class="small muted">Due ${a.due_at ? DK.fmt(a.due_at) : 'any time'} · ${DK.num(a.max_points)} points</div></a>`).join('')}</div>` : DK.empty('No assignments yet', '');
  } else if (tab === 'sessions') {
    const ss = course.delivery_mode === 'INSTRUCTOR_LED' ? await DK.get(`/courses/${id}/sessions`) : null;
    body = ss === null ? DK.empty('Self-paced course', 'There are no scheduled sessions — learn whenever suits you.', '', false)
      : ss.length ? `<div class="grid two">${ss.map(s => `<div class="card"><strong>${esc(s.title)}</strong><div class="muted small">${DK.fmt(s.starts_at)} – ${DK.fmt(s.ends_at)}</div>${s.location ? `<div>📍 ${esc(s.location)}</div>` : ''}${s.meeting_url ? `<a href="${esc(s.meeting_url)}" target="_blank" rel="noopener noreferrer">Join meeting ↗</a>` : ''}${s.notes ? `<p class="small">${esc(s.notes)}</p>` : ''}</div>`).join('')}</div>` : DK.empty('No sessions scheduled yet', '');
  } else if (tab === 'announcements') {
    const an = await DK.get(`/courses/${id}/announcements`);
    body = an.length ? an.map(a => `<div class="card" style="margin-bottom:10px"><strong>${esc(a.title)}</strong> <span class="muted small">${DK.fmt(a.created_at)}</span><p style="white-space:pre-wrap">${esc(a.body)}</p></div>`).join('') : DK.empty('No announcements', '');
  }
  ctx.render(`<div class="row between"><div><div class="row">${DK.statusBadge(course.status)}${DK.badge(DK.modeLabel(course.delivery_mode), 'gray')}</div><h1>${esc(course.title)}</h1></div>
      ${progress && progress.resume_lesson_id ? `<a class="btn btn-primary" href="#/lesson/${progress.resume_lesson_id}">▶ ${progress.completed_count ? 'Resume learning' : 'Start learning'}</a>` : ''}
      ${progress && progress.is_complete ? DK.badge('🎉 Course completed', 'ok') : ''}</div>
    ${progress ? `<div style="max-width:420px">${DK.bar(progress.percent)}<div class="small muted">${progress.completed_count} of ${progress.required_count} required lessons complete (${progress.percent}%)</div></div>` : ''}
    ${DK.tabs(`/learn/${id}`, tab, [['lessons', 'Lessons'], ['quizzes', 'Quizzes'], ['assignments', 'Assignments'], ['sessions', 'Sessions'], ['announcements', 'Announcements']])}${body}`);
};

// ---------- Lesson ----------
DK.views.lesson = async (ctx) => {
  const lesson = await DK.get(`/lessons/${ctx.params[0]}`);
  const outline = await DK.get(`/courses/${lesson.course_id}/outline`).catch(() => []);
  const flat = outline.flatMap(m => m.lessons);
  const idx = flat.findIndex(l => l.id === lesson.id);
  const done = idx >= 0 && flat[idx].completed;
  const prev = flat[idx - 1], next = flat[idx + 1];
  const mats = lesson.materials.map(m => {
    if (m.kind === 'TEXT') return `<div class="card"><h3>${esc(m.title)}</h3><div class="lesson-text" style="border:0;padding:0">${esc(m.text_content)}</div></div>`;
    if (m.kind === 'VIDEO') return `<div class="card"><h3>🎬 ${esc(m.title)}</h3><a class="btn" href="${esc(m.url)}" target="_blank" rel="noopener noreferrer">Watch video ↗</a></div>`;
    return `<div class="card"><h3>📄 ${esc(m.title)}</h3><button class="btn" data-action="dl-material" data-id="${m.id}" data-name="${esc(m.original_filename || 'document')}">Download ${esc(m.original_filename || 'file')}</button></div>`;
  }).join('');
  ctx.render(`<a href="#/${lesson.access === 'preview' ? 'course' : 'learn'}/${lesson.course_id}">← Back to course</a>
    <div class="row" style="margin-top:8px"><h1 style="margin:0">${esc(lesson.title)}</h1>${lesson.is_preview ? DK.badge('Preview', 'ok') : ''}${!lesson.is_published ? DK.badge('Draft', 'gray') : ''}</div>
    ${lesson.access === 'preview' ? '<div class="alert">You’re viewing a free preview. Enroll to track progress and unlock the rest of the course.</div>' : ''}
    <div class="stack" style="margin-top:14px">${mats || DK.empty('No materials in this lesson yet', '', '', false)}</div>
    <div class="row between" style="margin-top:22px">
      <span>${prev ? `<a class="btn" href="#/lesson/${prev.id}">← ${esc(prev.title)}</a>` : ''}</span>
      ${lesson.access === 'enrolled' ? `<button class="btn ${done ? '' : 'btn-primary'}" data-action="toggle-complete" data-id="${lesson.id}" data-done="${done ? 1 : 0}">${done ? '✓ Completed (undo)' : 'Mark as complete'}</button>` : ''}
      <span>${next ? `<a class="btn" href="#/lesson/${next.id}">${esc(next.title)} →</a>` : ''}</span></div>`);
};
DK.actions['toggle-complete'] = async (el) => {
  if (el.dataset.done === '1') await DK.del(`/lessons/${el.dataset.id}/complete`);
  else { const r = await DK.post(`/lessons/${el.dataset.id}/complete`); DK.toast(r.progress.is_complete ? '🎉 Course complete!' : `Nice! ${r.progress.percent}% done`, 'ok'); }
  DK.reload();
};
DK.actions['dl-material'] = (el) => DK.download(`/materials/${el.dataset.id}/file`, el.dataset.name);

// ---------- Quiz ----------
DK.views.quiz = async (ctx) => {
  const id = ctx.params[0];
  const quiz = await DK.get(`/quizzes/${id}`);
  const attempts = await DK.get(`/quizzes/${id}/attempts`);
  const manager = !!quiz.questions;
  const open = attempts.find(a => a.status === 'IN_PROGRESS');
  ctx.render(`<a href="#/${manager ? 'teach' : 'learn'}/${quiz.course_id}${manager ? '' : '?tab=quizzes'}">← Back</a><h1>${esc(quiz.title)}</h1>
    <p class="muted">${esc(quiz.description || '')}</p>
    <div class="row">${DK.badge(quiz.question_count + ' questions')}${DK.badge(quiz.time_limit_minutes ? quiz.time_limit_minutes + ' min limit' : 'No time limit', 'gray')}${DK.badge('Max ' + quiz.max_attempts + ' attempt(s)', 'gray')}${DK.badge(DK.num(quiz.max_score) + ' points', 'info')}</div>
    ${manager ? `<h2 style="margin-top:18px">Questions</h2>${quiz.questions.map((q, i) => `<div class="q"><strong>${i + 1}. ${esc(q.text)}</strong> <span class="muted small">(${q.kind}, ${q.points} pts)</span>${q.options.map(o => `<div class="small">${o.is_correct ? '✅' : '▫️'} ${esc(o.text)}</div>`).join('')}</div>`).join('')}`
      : `<div class="row" style="margin:18px 0"><a class="btn btn-primary ${(quiz.attempts_left === 0 && !open) ? 'hidden' : ''}" href="#/take/${id}">${open ? 'Resume attempt' : 'Start attempt'}</a>${quiz.attempts_left === 0 && !open ? '<span class="alert bad" style="margin:0">You have used all attempts.</span>' : `<span class="muted">${quiz.attempts_left} attempt(s) left</span>`}</div>`}
    <h2>${manager ? 'All attempts' : 'Your attempts'}</h2>
    ${attempts.length ? `<div class="table-wrap"><table class="t"><tr>${manager ? '<th>Student</th>' : ''}<th>#</th><th>Status</th><th>Score</th><th>Submitted</th><th></th></tr>${attempts.map(a => `<tr>${manager ? `<td>${esc(a.student_name)}</td>` : ''}<td>${a.attempt_no}</td><td>${DK.statusBadge(a.status)}${a.timed_out ? ' ⏱️' : ''}</td><td>${a.total_score != null ? `${DK.num(a.total_score)}/${DK.num(a.max_score)}` : (a.status === 'PENDING_REVIEW' ? `${DK.num(a.auto_score)} + pending` : '—')}</td><td>${DK.fmt(a.submitted_at)}</td><td>${a.status !== 'IN_PROGRESS' || manager ? `<a href="#/attempt/${a.id}">${manager && a.status === 'PENDING_REVIEW' ? 'Grade' : 'View'}</a>` : ''}</td></tr>`).join('')}</table></div>` : '<p class="muted">No attempts yet.</p>'}`);
};

DK.views.take = async (ctx) => {
  const a = await DK.post(`/quizzes/${ctx.params[0]}/attempts`);
  const q = (x, i) => `<div class="q" data-qid="${x.id}" data-kind="${x.kind}"><strong>${i + 1}. ${esc(x.text)}</strong> <span class="muted small">(${x.points} pt${x.points === 1 ? '' : 's'})</span>
    ${x.kind === 'DESCRIPTIVE' ? '<textarea name="t' + x.id + '" placeholder="Write your answer…"></textarea>'
      : x.options.map(o => `<label class="check"><input type="radio" name="q${x.id}" value="${o.id}"> ${esc(o.text)}</label>`).join('')}</div>`;
  ctx.render(`<h1>${esc(a.title)} <span class="muted small">— attempt ${a.attempt_no}</span></h1>
    ${a.deadline ? '<div class="timer" id="timer" role="timer">--:--</div>' : ''}
    <form data-submit="submit-attempt" id="quizform"><input type="hidden" name="attempt_id" value="${a.attempt_id}"><input type="hidden" name="quiz_id" value="${ctx.params[0]}">
      ${a.questions.map(q).join('')}<button class="btn btn-primary" type="submit">Submit answers</button></form>`);
  if (a.deadline) {
    const end = new Date(a.deadline).getTime();
    const tick = () => {
      const left = Math.max(0, Math.floor((end - Date.now()) / 1000));
      const t = document.getElementById('timer');
      if (t) t.textContent = `⏱ ${String(Math.floor(left / 60)).padStart(2, '0')}:${String(left % 60).padStart(2, '0')}`;
      if (left <= 0) { clearInterval(DK.timer); DK.timer = null; DK.toast('Time’s up — submitting your answers.'); document.getElementById('quizform')?.requestSubmit(); }
    };
    tick(); DK.timer = setInterval(tick, 1000);
  }
};
DK.submits['submit-attempt'] = async (f, fd) => {
  const answers = [...f.querySelectorAll('.q')].map(el => {
    const qid = +el.dataset.qid;
    if (el.dataset.kind === 'DESCRIPTIVE') return { question_id: qid, answer_text: el.querySelector('textarea').value };
    const sel = el.querySelector('input:checked');
    return { question_id: qid, selected_option_id: sel ? +sel.value : null };
  });
  try {
    const r = await DK.post(`/attempts/${fd.get('attempt_id')}/submit`, { answers });
    DK.toast(r.status === 'PENDING_REVIEW' ? 'Submitted! Your instructor will grade the written answers.' : `Graded: ${DK.num(r.total_score)}/${DK.num(r.max_score)}`, 'ok');
    location.hash = `#/attempt/${r.id}`;
  } catch (e) {
    if (e.code === 'time_expired') { DK.toast(e.message, 'bad'); location.hash = `#/quiz/${fd.get('quiz_id')}`; } else throw e;
  }
};

DK.views.attempt = async (ctx) => {
  const a = await DK.get(`/attempts/${ctx.params[0]}`);
  const manager = a.student_id !== DK.state.user.id;
  const pending = a.status === 'PENDING_REVIEW';
  ctx.render(`<a href="#/quiz/${a.quiz_id}">← ${esc(a.quiz_title)}</a><h1>Attempt ${a.attempt_no} ${DK.statusBadge(a.status)}</h1>
    ${manager ? `<p class="muted">Student: ${esc(a.student_name)}</p>` : ''}
    <div class="card row" style="margin-bottom:14px"><div><div class="stat">${a.total_score != null ? DK.num(a.total_score) : '—'}<span class="muted" style="font-size:1rem">/${DK.num(a.max_score)}</span></div>total score</div>
      <div class="muted small">Auto-graded: ${DK.num(a.auto_score)} · Manually graded: ${DK.num(a.manual_score)}${a.timed_out ? ' · time limit exceeded' : ''}</div></div>
    ${a.feedback ? `<div class="alert"><strong>Instructor feedback:</strong> ${esc(a.feedback)}</div>` : ''}
    <form data-submit="grade-attempt" class="stack"><input type="hidden" name="id" value="${a.id}">
    ${a.answers.map((x, i) => `<div class="q ${x.kind !== 'DESCRIPTIVE' ? (x.is_correct ? 'correct' : 'wrong') : ''}"><strong>${i + 1}. ${esc(x.question_text)}</strong> <span class="muted small">(${x.kind}, max ${x.max_points})</span>
      ${x.kind === 'DESCRIPTIVE' ? `<p class="lesson-text">${esc(x.answer_text) || '<em class="muted">No answer</em>'}</p>` : `<div class="small">${x.is_correct ? '✅ Correct' : '❌ Incorrect or unanswered'}</div>`}
      <div class="small">Points: <strong>${x.points_awarded != null ? DK.num(x.points_awarded) : 'awaiting grade'}</strong>${x.feedback ? ' — ' + esc(x.feedback) : ''}</div>
      ${manager && x.kind === 'DESCRIPTIVE' && x.answer_text ? `<div class="row"><input type="number" step="0.5" min="0" max="${x.max_points}" name="p${x.id}" placeholder="Points (max ${x.max_points})" value="${x.points_awarded ?? ''}" style="max-width:190px"><input name="f${x.id}" placeholder="Feedback (optional)" value="${esc(x.feedback || '')}" style="flex:1"></div>` : ''}</div>`).join('')}
    ${manager && a.answers.some(x => x.kind === 'DESCRIPTIVE' && x.answer_text) ? '<div class="field"><label>Overall feedback (optional)</label><textarea name="overall"></textarea></div><button class="btn btn-primary" type="submit">Save grades</button>' : ''}</form>`);
};
DK.submits['grade-attempt'] = async (f, fd) => {
  const grades = [];
  for (const [k, v] of fd.entries()) if (k.startsWith('p') && v !== '') grades.push({ answer_id: +k.slice(1), points: +v, feedback: fd.get('f' + k.slice(1)) || null });
  if (!grades.length) { DK.toast('Enter at least one score.', 'bad'); return; }
  await DK.put(`/attempts/${fd.get('id')}/grade`, { grades, feedback: fd.get('overall') || null });
  DK.toast('Grades saved', 'ok'); DK.reload();
};

// ---------- Assignment ----------
DK.views.assignment = async (ctx) => {
  const id = ctx.params[0];
  const a = await DK.get(`/assignments/${id}`);
  const course = await DK.get(`/courses/${a.course_id}`);
  const manager = course.owner.id === DK.state.user.id || DK.hasRole('ADMIN');
  const subs = await DK.get(`/assignments/${id}/submissions`);
  const used = subs.length, left = a.max_submissions - used;
  const overdue = a.due_at && new Date(a.due_at) < new Date();
  ctx.render(`<a href="#/${manager ? 'teach' : 'learn'}/${a.course_id}${manager ? '' : '?tab=assignments'}">← ${esc(course.title)}</a><h1>${esc(a.title)}</h1>
    <div class="row">${DK.badge('Due ' + (a.due_at ? DK.fmt(a.due_at) : 'any time'), overdue ? 'bad' : '')}${DK.badge(DK.num(a.max_points) + ' points', 'info')}${a.accepts_text ? DK.badge('Text', 'gray') : ''}${a.accepts_file ? DK.badge('File', 'gray') : ''}${DK.badge(a.max_submissions === 1 ? 'No resubmission' : `Up to ${a.max_submissions} submissions`, 'gray')}${a.allow_late ? DK.badge('Late allowed', 'gray') : ''}</div>
    <div class="card" style="margin:14px 0"><h3>Instructions</h3><p style="white-space:pre-wrap">${esc(a.instructions) || '<span class="muted">No instructions.</span>'}</p></div>
    ${manager ? `<p><a class="btn" href="#/teach/${a.course_id}?tab=grading">Open grading</a></p>` : `
      <div class="card"><h3>Your submission</h3>
      ${left > 0 && !(overdue && !a.allow_late) ? `<form data-submit="submit-assignment" class="stack"><input type="hidden" name="id" value="${id}">
        ${a.accepts_text ? '<div class="field"><label>Your answer</label><textarea name="text_content" placeholder="Type your answer…"></textarea></div>' : ''}
        ${a.accepts_file ? '<div class="field"><label>Attach a file <span class="muted small">(pdf, docx, txt, images, zip, code…)</span></label><input type="file" name="file"></div>' : ''}
        ${overdue ? '<div class="alert">The deadline has passed — this will be marked as late.</div>' : ''}
        <button class="btn btn-primary" type="submit">Submit${used ? ' again' : ''}</button> <span class="muted small">${left} submission(s) left</span></form>`
        : `<div class="alert">${overdue && !a.allow_late ? 'The deadline has passed.' : 'You have used all submissions.'}</div>`}</div>
      <h2 style="margin-top:20px">Submission history</h2>${subs.length ? subs.map(s => `<div class="card" style="margin-bottom:10px"><div class="row between"><strong>Submission #${s.attempt_no}</strong><span class="muted small">${DK.fmt(s.submitted_at)} ${s.is_late ? DK.badge('Late', 'bad') : ''}</span></div>
        ${s.text_content ? `<p class="lesson-text">${esc(s.text_content)}</p>` : ''}${s.has_file ? `<button class="btn btn-sm" data-action="dl-sub" data-id="${s.id}" data-name="${esc(s.original_filename)}">📎 ${esc(s.original_filename)}</button>` : ''}
        <div style="margin-top:8px">${s.points != null ? `<strong>Grade: ${DK.num(s.points)}/${DK.num(a.max_points)}</strong>${s.feedback ? `<p class="alert">Feedback: ${esc(s.feedback)}</p>` : ''}` : '<span class="muted">Awaiting grade</span>'}</div></div>`).join('') : '<p class="muted">Nothing submitted yet.</p>'}`}`);
};
DK.submits['submit-assignment'] = async (f, fd) => {
  const id = fd.get('id');
  const body = new FormData();
  if (fd.get('text_content')) body.set('text_content', fd.get('text_content'));
  const file = fd.get('file');
  if (file && file.size) body.set('file', file);
  await DK.api('POST', `/assignments/${id}/submissions`, body);
  DK.toast('Submitted! 🎉', 'ok'); DK.reload();
};
DK.actions['dl-sub'] = (el) => DK.download(`/submissions/${el.dataset.id}/file`, el.dataset.name);

// ---------- Grades ----------
DK.views.grades = async (ctx) => {
  const gs = await DK.get('/grades/me');
  ctx.render(`<h1>My grades</h1><p class="muted">Quiz scores and assignment grades are shown separately; the overall figure only counts items that have been graded.</p>
    ${gs.length ? gs.map(g => `<div class="card stack" style="margin-bottom:16px"><div class="row between"><h2 style="margin:0"><a href="#/learn/${g.course_id}">${esc(g.course_title)}</a></h2>
      <div class="row">${DK.badge('Quizzes ' + DK.pct(g.quiz_percent), 'info')}${DK.badge('Assignments ' + DK.pct(g.assignment_percent), 'info')}${DK.badge('Overall ' + DK.pct(g.overall_percent))}</div></div>
      <div class="table-wrap"><table class="t"><tr><th>Item</th><th>Type</th><th>Result</th><th>Notes</th></tr>
      ${g.quizzes.map(q => `<tr><td><a href="#/quiz/${q.quiz_id}">${esc(q.title)}</a></td><td>Quiz</td><td>${q.best_score != null ? `${DK.num(q.best_score)}/${DK.num(q.max_score)} (best of ${q.attempts})` : q.attempts ? 'Awaiting grade' : 'Not attempted'}</td><td>${q.pending_review ? DK.badge('Review pending', 'info') : ''}</td></tr>`).join('')}
      ${g.assignments.map(a => `<tr><td><a href="#/assignment/${a.assignment_id}">${esc(a.title)}</a></td><td>Assignment</td><td>${a.points != null ? `${DK.num(a.points)}/${DK.num(a.max_points)}` : a.submitted ? 'Awaiting grade' : 'Not submitted'}</td><td>${esc(a.feedback || '')}${a.is_late ? DK.badge('Late', 'bad') : ''}</td></tr>`).join('')}
      </table></div></div>`).join('') : DK.empty('No grades yet', 'Grades show up here after you take quizzes or submit assignments.')}`);
};

// ---------- Notifications ----------
DK.views.notifications = async (ctx) => {
  const page = ctx.query.page || 1;
  const res = await DK.get(`/notifications?page=${page}&page_size=20`);
  DK.refreshBell();
  const icon = { ENROLLMENT: '🎓', ANNOUNCEMENT: '📣', ASSIGNMENT: '📝', DEADLINE: '⏰', GRADE: '✅', QUIZ: '🧠', QUIZ_RESULT: '🧠', QUIZ_REVIEW: '🧠', SESSION: '📅', SUBMISSION: '📥', MODERATION: '🛡️' };
  ctx.render(`<div class="row between"><h1>Notifications</h1><button class="btn btn-sm" data-action="read-all">Mark all as read</button></div>
    ${res.items.length ? res.items.map(n => `<a class="lesson-row" href="${n.link ? esc(n.link) : '#/notifications'}" data-action="read-notif" data-id="${n.id}" style="${n.is_read ? 'opacity:.7' : 'border-color:var(--saffron)'}"><span>${icon[n.type] || '🔔'}</span><span style="flex:1"><strong>${esc(n.title)}</strong>${n.body ? `<div class="small muted">${esc(n.body)}</div>` : ''}</span><span class="small muted">${DK.fmt(n.created_at)}</span></a>`).join('') + DK.pager(res, '/notifications?')
      : DK.empty('All caught up!', 'New enrollments, deadlines and grades will appear here.')}`);
};
DK.actions['read-notif'] = async (el) => { await DK.post(`/notifications/${el.dataset.id}/read`); DK.refreshBell(); };
DK.actions['read-all'] = async () => { await DK.post('/notifications/read-all'); DK.refreshBell(); DK.reload(); };

// ---------- Profile ----------
DK.views.profile = async (ctx) => {
  const u = await DK.get('/users/me');
  ctx.render(`<h1>Profile</h1><div class="grid two">
    <form class="card stack" data-submit="save-profile"><h2>About you</h2><div class="field"><label>Email</label><input value="${esc(u.email)}" disabled></div>
      <div class="field"><label>Roles</label><div>${u.roles.map(r => DK.badge(r)).join(' ')}</div></div>
      <div class="field"><label for="fn">Full name</label><input id="fn" name="full_name" value="${esc(u.full_name)}" required maxlength="150"></div>
      <div class="field"><label for="bio">Bio</label><textarea id="bio" name="bio" maxlength="2000">${esc(u.bio || '')}</textarea></div><button class="btn btn-primary" type="submit">Save</button></form>
    <form class="card stack" data-submit="change-password"><h2>Change password</h2>
      <div class="field"><label>Current password</label><input type="password" name="current_password" required autocomplete="current-password"></div>
      <div class="field"><label>New password</label><input type="password" name="new_password" minlength="8" required autocomplete="new-password"></div><button class="btn" type="submit">Update password</button></form></div>`);
};
DK.submits['save-profile'] = async (f, fd) => { DK.state.user = await DK.patch('/users/me', { full_name: fd.get('full_name'), bio: fd.get('bio') }); DK.toast('Profile saved', 'ok'); DK.renderTopbar('/profile'); };
DK.submits['change-password'] = async (f, fd) => { await DK.post('/users/me/password', DK.formObj(fd)); f.reset(); DK.toast('Password updated', 'ok'); };
})();
