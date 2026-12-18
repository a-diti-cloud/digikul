(() => {
const esc = DK.esc;
const CHIPS = {
  STUDENT: ['Where can I find my assignments?', 'How do I resume a course?', 'Explain normalization simply'],
  INSTRUCTOR: ['How do I create a quiz?', 'How do I schedule a live session?', 'How do I grade submissions?'],
  ADMIN: ['Where can I suspend a user?', 'How do I moderate a course?'],
};
let convId = null, open = false, status = null;

DK.chatMount = async () => {
  const root = document.getElementById('chat-root');
  if (!DK.state.user || root.dataset.mounted) return;
  root.dataset.mounted = '1';
  try { status = await DK.get('/ai/status', { quiet: true }); } catch (e) { status = { demo_mode: true }; }
  root.innerHTML = `<button class="chat-fab" data-action="chat-toggle" aria-label="Open Digi, the DigiKul assistant" title="Ask Digi">${DK.mascot('', '')}</button>
    <section class="chat hidden" id="chat" role="dialog" aria-label="Digi, the DigiKul assistant">
      <div class="chat-head">${DK.mascot('', '')}<div style="flex:1"><strong>Digi</strong><div class="small muted">${status.demo_mode ? 'Demo mode · search-based replies' : 'AI assistant'}</div></div>
        <button class="btn btn-sm btn-ghost" data-action="chat-new" title="New chat">＋</button><button class="btn btn-sm btn-ghost" data-action="chat-toggle" aria-label="Close">✕</button></div>
      <div class="chat-msgs" id="chat-msgs" aria-live="polite"></div>
      <form class="chat-in" data-submit="chat-send"><input name="message" placeholder="Ask Digi anything…" maxlength="4000" autocomplete="off" required aria-label="Message"><button class="btn btn-primary btn-sm" type="submit">Send</button></form></section>`;
  greet();
};
DK.chatTeardown = () => { const r = document.getElementById('chat-root'); r.innerHTML = ''; delete r.dataset.mounted; convId = null; open = false; };

const add = (role, html) => { const m = document.getElementById('chat-msgs'); const d = document.createElement('div'); d.className = 'msg ' + (role === 'user' ? 'user' : 'bot'); d.innerHTML = html; m.appendChild(d); m.scrollTop = m.scrollHeight; return d; };
const greet = () => {
  const name = DK.state.user.full_name.split(' ')[0];
  document.getElementById('chat-msgs').innerHTML = '';
  add('bot', `Hey ${esc(name)}! I’m <strong>Digi</strong> 🙏 I can help you find your way around DigiKul or explain things from your course materials.
    <div class="chips" style="margin-top:8px">${(CHIPS[DK.state.user.roles[0]] || CHIPS.STUDENT).map(c => `<button class="chip" data-action="chat-chip" data-q="${esc(c)}">${esc(c)}</button>`).join('')}</div>`);
};
DK.actions['chat-toggle'] = () => { open = !open; document.getElementById('chat').classList.toggle('hidden', !open); if (open) document.querySelector('#chat input[name=message]').focus(); };
DK.actions['chat-new'] = () => { convId = null; greet(); };
DK.actions['chat-chip'] = (el) => send(el.dataset.q);
DK.submits['chat-send'] = async (f, fd) => { const m = fd.get('message').trim(); f.reset(); if (m) await send(m); };

async function send(message) {
  add('user', esc(message));
  const wait = add('bot', '<span class="muted">Digi is thinking…</span>');
  const courseMatch = location.hash.match(/#\/(?:learn|course)\/(\d+)/);
  try {
    const r = await DK.post('/ai/chat', { message, conversation_id: convId, mode: 'auto', course_id: courseMatch ? +courseMatch[1] : null });
    convId = r.conversation_id;
    const rep = r.reply;
    wait.innerHTML = DK.md(rep.content) + (rep.sources && rep.sources.length ? rep.sources.map((s, i) => `<a class="src" href="${esc(s.link)}">📚 [${i + 1}] ${esc(s.lesson_title)} — ${esc(s.course_title)}</a>`).join('') : '');
  } catch (e) { wait.innerHTML = `<span style="color:var(--bad)">Sorry, I couldn’t answer: ${esc(e.message)}</span>`; }
  const m = document.getElementById('chat-msgs'); m.scrollTop = m.scrollHeight;
}
})();
