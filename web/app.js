const $ = (id) => document.getElementById(id);

const T = {
  en: {
    start: "Start", stop: "Finish", micOn: "Microphone on", micOff: "Microphone off", code: "Access code", state: "Contact",
    confirm: "Confirm and save", cancel: "Cancel", send: "Send", text: "Type a message or a correction", noCode: "Enter the access code.", cleared: "Cleared", login: "If a login page opens, just press the login button.",
    hint: "Say: \"Add Anna Koval, anna at example dot com\". Then try to interrupt: \"Wait, the last name is Parker\".",
    intro: "Press Start and say who to add, for example: \"Add Anna Koval, anna at example dot com\". You can interrupt at any moment. Use made-up data only. Headphones are recommended.",
    status: { idle: "No form open", editing: "Not saved", confirming: "Waiting for your yes", saving: "Saving...", saved: "Saved and checked", unknown: "Result not confirmed" },
    fields: { first_name: "First name", last_name: "Last name", email: "Email", phone: "Phone" },
    opening_crm: "Opening the CRM...", ready: "Ready. Speak or type.", noMic: "No microphone access. You can type instead.",
    reserve: "The main voice is not available, the reserve one is on.", reconnect: "Reconnecting...",
    correction: "The agent spoke too early: the contact is not saved yet.",
    tools: { open_contact_form: "Opened the form", set_field: "Filled in", read_form: "Read the form", request_confirmation: "Asks to confirm", save_contact: "Saved and checked", cancel: "Discarded" },
    failed: "Not done",
    problem: {
      phone_characters: () => "only digits are possible", phone_country: () => "check the country code",
      phone_length: (r) => r.unfinished ? `${r.digits_so_far}… ${r.got} of ${r.expected} digits${r.prefix ? ` after ${r.prefix}` : ""}` : r.expected ? `${r.prefix ? `after ${r.prefix} ` : ""}there must be ${r.expected} digits, not ${r.got}` : "too few digits",
      phone_code: (r) => `${r.prefix} has no numbers that begin like this`,
      spelling: (r) => `spelled: ${r.expected}`, email_at: () => "there must be one @ sign", email_name: () => "the part before @ is missing", email_domain: () => "the part after @ is missing",
      email_ending: () => "check the ending, for example .com", email_dot: () => "a dot is in the wrong place",
      email_characters: () => "Latin letters, digits and . _ - only", email_domain_typo: (r) => `is it ${r.expected}?`,
    },
    ended: { stopped: "Finished.", idle: "Finished: nobody spoke for a while.", session_limit: "Finished: the time limit is reached.", no_provider: "The voice service is not available now. Try again later.", crm_down: "The CRM does not open right now. Try again later.", busy: "Someone is using the demo. Try again in a few minutes.", bad_code: "Wrong access code.", bad_language: "This language is not available.", daily_limit: "Today's limit of sessions is reached.", error: "Something failed. Start again.", lost: "The connection is lost." },
    notSaved: "The contact was not saved.", open: "Open in CRM", unsure: "It is not known whether the contact was saved: check the CRM.", finishing: "Finishing...",
  },
  uk: {
    start: "Почати", stop: "Завершити", micOn: "Мікрофон увімкнено", micOff: "Мікрофон вимкнено", code: "Код доступу", state: "Контакт",
    confirm: "Підтвердити і зберегти", cancel: "Скасувати", send: "Надіслати", text: "Повідомлення або виправлення", noCode: "Введіть код доступу.", cleared: "Очищено", login: "Якщо відкриється сторінка входу, просто натисніть кнопку входу.",
    hint: "Скажіть: \"Додай Анну Коваль, anna на example крапка com\". Потім спробуйте перебити: \"Стій, прізвище Шевченко\".",
    intro: "Натисніть \"Почати\" і скажіть, кого додати, наприклад: \"Додай Анну Коваль, anna на example крапка com\". Перебивати можна будь-коли. Використовуйте лише вигадані дані. Краще в навушниках.",
    status: { idle: "Форму не відкрито", editing: "Не збережено", confirming: "Чекає на ваше \"так\"", saving: "Зберігаю...", saved: "Збережено і перевірено", unknown: "Результат не підтверджено" },
    fields: { first_name: "Ім'я", last_name: "Прізвище", email: "Email", phone: "Телефон" },
    opening_crm: "Відкриваю CRM...", ready: "Готово. Говоріть або пишіть.", noMic: "Немає доступу до мікрофона. Можна писати текстом.",
    reserve: "Основний голос недоступний, увімкнено запасний.", reconnect: "Відновлюю з'єднання...",
    correction: "Агент поспішив: контакт ще не збережено.",
    tools: { open_contact_form: "Форму відкрито", set_field: "Заповнено", read_form: "Форму прочитано", request_confirmation: "Просить підтвердити", save_contact: "Збережено і перевірено", cancel: "Скасовано" },
    failed: "Не виконано",
    problem: {
      phone_characters: () => "можливі лише цифри", phone_country: () => "перевірте код країни",
      phone_length: (r) => r.unfinished ? `${r.digits_so_far}… цифр${r.prefix ? ` після ${r.prefix}` : ""}: ${r.got} із ${String(r.expected).replaceAll("or", "або").replace("from", "від").replace("to", "до")}` : r.expected ? `${r.prefix ? `після ${r.prefix} ` : ""}має бути цифр: ${String(r.expected).replace("from", "від").replace("to", "до").replaceAll("or", "або")}, а не ${r.got}` : "замало цифр",
      phone_code: (r) => `у ${r.prefix} немає номерів із таким початком`,
      spelling: (r) => `по літерах: ${r.expected}`, email_at: () => "має бути один знак @", email_name: () => "немає частини перед @", email_domain: () => "немає частини після @",
      email_ending: () => "перевірте закінчення, наприклад .com", email_dot: () => "крапка не на своєму місці",
      email_characters: () => "лише латинські літери, цифри та . _ -", email_domain_typo: (r) => `це ${r.expected}?`,
    },
    ended: { stopped: "Завершено.", idle: "Завершено: довго ніхто не говорив.", session_limit: "Завершено: вичерпано ліміт часу.", no_provider: "Голосовий сервіс зараз недоступний. Спробуйте пізніше.", crm_down: "CRM зараз не відкривається. Спробуйте пізніше.", busy: "Демо зараз зайняте. Спробуйте за кілька хвилин.", bad_code: "Неправильний код доступу.", bad_language: "Ця мова недоступна.", daily_limit: "Вичерпано денний ліміт сесій.", error: "Сталася помилка. Почніть знову.", lost: "З'єднання втрачено." },
    notSaved: "Контакт не збережено.", open: "Відкрити в CRM", unsure: "Невідомо, чи збережено контакт: перевірте в CRM.", finishing: "Завершую...",
  },
};

let t = T.en, ws = null, ended = false, status = "idle", version = 0, session = 0, micStarting = false;
let startedAt = -1e4, codeFromLink = false;
let crmUrl = "", problems = {}, shown = {};
let ctx = null, micStream = null, micNode = null, micOn = false;
let turn = 0, nextTime = 0, playing = new Set(), frameUrl = null, bubble = null;

function labels() {
  t = T[$("language").value] || T.en;
  document.documentElement.lang = $("language").value || "en";
  for (const id of ["start", "stop", "confirm", "cancel", "send", "hint"]) $(id).textContent = t[id];
  showMic(); $("recordHint").textContent = t.login; $("notice").textContent = "";
  $("code").placeholder = t.code; $("code").setAttribute("aria-label", t.code);
  $("text").placeholder = t.text; $("text").setAttribute("aria-label", t.text);
  $("stateLabel").textContent = t.state; $("placeholder").textContent = t.intro;
  problems = {};
  showState(shown.values ? shown : { status, values: {} });
}

function showMic() {
  $("mic").setAttribute("aria-pressed", micOn); $("mic").textContent = micOn ? t.micOn : t.micOff;
}

// Checking the saved record takes a few seconds, so a soft sound tells that the yes was heard.
function savingSound() {
  if (!ctx) return;
  const tone = ctx.createOscillator(), volume = ctx.createGain(), now = ctx.currentTime;
  tone.frequency.setValueAtTime(523, now); tone.frequency.setValueAtTime(659, now + 0.12);
  volume.gain.setValueAtTime(0.05, now); volume.gain.linearRampToValueAtTime(0, now + 0.28);
  tone.connect(volume).connect(ctx.destination); tone.start(now); tone.stop(now + 0.3);
}

function showState(m) {
  if (m.status === "saving" && status !== "saving") savingSound();
  if (["idle", "saved"].includes(m.status)) problems = {};
  status = m.status; shown = m; version = m.version ?? 0;
  $("state").textContent = t.status[status]; $("state").dataset.status = status;
  $("decision").hidden = status !== "confirming";
  const known = /^https?:\/\//.test(crmUrl) && /^\w+$/.test(m.record_id || "");
  $("record").hidden = $("recordHint").hidden = !known; $("record").textContent = t.open;
  if (known) $("record").href = `${crmUrl.replace(/\/+$/, "")}/#Contact/view/${m.record_id}`;
  $("values").replaceChildren(...Object.entries(t.fields).flatMap(([k, label]) => {
    const dt = document.createElement("dt"), dd = document.createElement("dd");
    dt.textContent = label; dd.textContent = m.values[k] || "";
    if (problems[k]) {
      const why = document.createElement("span");
      why.className = problems[k].unfinished ? "problem unfinished" : "problem"; why.textContent = problems[k].text; dd.append(why);
    }
    return [dt, dd];
  }));
}

function line(kind, text, join = false) {
  if (join && bubble?.className === kind) bubble.textContent += text;
  else {
    bubble = document.createElement("p");
    bubble.className = kind; bubble.textContent = text.trimStart();
    $("chat").append(bubble);
    while ($("chat").childElementCount > 200) $("chat").firstChild.remove();
  }
  $("chat").scrollTop = $("chat").scrollHeight;
}

function stopSound() {
  for (const s of playing) { s.onended = null; s.stop(); }
  playing.clear(); nextTime = 0;
  window.speechSynthesis?.cancel();
}

function play(buffer) {
  if (!ctx) return;
  const pcm = new Int16Array(buffer, 4);
  if (!pcm.length) return;
  const audio = ctx.createBuffer(1, pcm.length, 24000), data = audio.getChannelData(0);
  for (let i = 0; i < pcm.length; i++) data[i] = pcm[i] / 32768;
  const source = ctx.createBufferSource();
  source.buffer = audio; source.connect(ctx.destination);
  // A small lead hides network jitter at the start of a phrase.
  nextTime = Math.max(nextTime, ctx.currentTime + (playing.size ? 0 : 0.06));
  source.start(nextTime); nextTime += audio.duration;
  playing.add(source); source.onended = () => playing.delete(source);
}

function onBinary(buffer) {
  const head = new DataView(buffer), kind = head.getUint8(0);
  if (kind === 1) { if (head.getUint16(2, true) === turn % 65536) play(buffer); return; }
  const url = URL.createObjectURL(new Blob([new Uint8Array(buffer, 4)], { type: "image/jpeg" }));
  $("frame").src = url; $("frame").hidden = false; $("placeholder").hidden = true;
  if (frameUrl) URL.revokeObjectURL(frameUrl);
  frameUrl = url;
}

function onMessage(m) {
  if (m.type === "state") showState(m);
  else if (m.type === "user" || m.type === "agent") line(m.type, m.text, true);
  else if (m.type === "turn_done") bubble = null;
  else if (m.type === "interrupted") { turn = m.turn; stopSound(); bubble = null; }
  else if (m.type === "tool") {
    const ok = m.result.ok, value = m.name === "set_field" ? `: ${t.fields[m.args.field] || ""} = ${m.args.value ?? ""}` : "";
    const why = ok ? "" : t.problem[m.result.problem]?.(m.result);
    if (m.name === "set_field" && m.args.field) {
      if (why) problems[m.args.field] = { text: why, unfinished: m.result.unfinished }; else if (ok) delete problems[m.args.field];
      if (shown.values) showState(shown);
    }
    if (m.result.offer_typing) $("text").focus();
    const time = m.ms >= 100 ? ` · ${(m.ms / 1000).toFixed(1)} s` : "";
    const done = m.name === "set_field" && ok && !m.args.value ? `${t.cleared}: ${t.fields[m.args.field] || ""}` : `${t.tools[m.name] || m.name}${value}`;
    line(ok || m.result.unfinished ? "step" : "step bad", ok ? `✓ ${done}${time}` : m.result.unfinished ? `… ${why}` : why ? `! ${value.slice(2)}: ${why}` : `! ${t.failed}: ${t.tools[m.name] || m.name}${value}`);
    bubble = null;
  }
  else if (m.type === "say") {
    const u = new SpeechSynthesisUtterance(m.text);
    u.lang = m.language === "uk" ? "uk-UA" : "en-US";
    window.speechSynthesis?.speak(u);
  }
  else if (m.type === "status") $("notice").textContent = t[m.text] || "";
  else if (m.type === "ready") { crmUrl = m.crm_url || ""; $("notice").textContent = t.ready; startMic(); }
  else if (m.type === "provider") { if (m.name === "groq") $("notice").textContent = t.reserve; else if ($("notice").textContent === t.reconnect) $("notice").textContent = t.ready; }
  else if (m.type === "provider_lost") $("notice").textContent = t.reconnect;
  else if (m.type === "correction") { line("step bad", `! ${t.correction}`); bubble = null; }
  else if (m.type === "ended") finish(m.reason);
}

function send(m) { if (ws?.readyState === 1) ws.send(JSON.stringify(m)); }

async function startMic() {
  if (micOn || micStarting) return;
  micStarting = true;
  const mine = session;
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
    });
    if (mine !== session || ended) return stream.getTracks().forEach((x) => x.stop());
    micStream = stream;
    micNode = new AudioWorkletNode(ctx, "mic");
    micNode.port.onmessage = (e) => { if (micOn && ws?.readyState === 1 && ws.bufferedAmount < 200000) ws.send(e.data); };
    const source = ctx.createMediaStreamSource(micStream);
    source.connect(micNode).connect(ctx.destination); // its output is silence, but unconnected nodes may not run
    micOn = true;
  } catch { if (mine === session && !ended) { $("notice").textContent = t.noMic; stopMic(); } }
  finally { if (mine === session) micStarting = false; }
  showMic();
}

function stopMic() {
  if (micOn) send({ type: "mic_off" });
  micOn = false;
  micStream?.getTracks().forEach((x) => x.stop());
  micNode?.disconnect(); micStream = micNode = null;
  showMic();
}

function live(on) {
  $("start").hidden = on; $("mic").hidden = $("stop").hidden = !on;
  $("language").hidden = on; $("hint").hidden = !on;
  $("code").hidden = on || !config.code_required || codeFromLink;
  $("text").disabled = $("send").disabled = !on;
  $("stop").disabled = false;
}

function finish(reason) {
  if (ended) return;
  ended = true;
  // After a lost connection a save may still be running on the server.
  const unsure = ["saving", "unknown"].includes(status) || (reason === "lost" && status === "confirming");
  const tail = unsure ? ` ${t.unsure}` : ["editing", "confirming"].includes(status) ? ` ${t.notSaved}` : "";
  if (reason === "bad_code") { codeFromLink = false; sessionStorage.removeItem("code"); }
  $("notice").textContent = (t.ended[reason] || t.ended.error) + tail;
  $("decision").hidden = true;
  $("placeholder").textContent = t.intro;
  stopMic(); stopSound(); live(false);
  $("notice").classList.toggle("bad", reason !== "stopped");
  if (reason === "bad_code") $("code").select(); else $("start").focus();
  ws?.close(); ws = null;
  ctx?.close(); ctx = null;
}

$("start").onclick = async () => {
  $("notice").classList.remove("bad"); $("notice").textContent = "";
  if (config.code_required && !$("code").value.trim()) {
    $("notice").textContent = t.noCode; $("notice").classList.add("bad"); return $("code").focus();
  }
  const mine = ++session;
  startedAt = performance.now();
  ended = false; micStarting = false; turn = 0; bubble = null;
  $("chat").replaceChildren(); $("frame").hidden = true; $("placeholder").hidden = false; $("placeholder").textContent = t.opening_crm; showState({ status: "idle", values: {} });
  live(true); $("stop").focus();
  ctx = new AudioContext(); // must be created by a click, otherwise the browser mutes it
  try { await ctx.audioWorklet.addModule("/static/mic-worklet.js"); } catch { /* text still works */ }
  if (ended || mine !== session) return;
  const socket = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
  ws = socket; socket.binaryType = "arraybuffer";
  socket.onopen = () => send({ type: "start", language: $("language").value, code: $("code").value.trim() });
  socket.onmessage = (e) => { if (ws !== socket) return; typeof e.data === "string" ? onMessage(JSON.parse(e.data)) : onBinary(e.data); };
  socket.onclose = () => { if (ws === socket) finish("lost"); };
};
$("stop").onclick = () => {
  if (performance.now() - startedAt < 900) return; // the second half of a double click on Start
  if (ws?.readyState !== 1) return finish("stopped");
  // The server answers after a running save has finished, so the last status is the true one.
  stopMic(); stopSound(); $("decision").hidden = true; $("stop").disabled = true;
  $("notice").textContent = t.finishing;
  send({ type: "stop" });
  const mine = session;
  setTimeout(() => { if (mine === session) finish("lost"); }, 65000);
};
$("mic").onclick = () => (micOn ? stopMic() : startMic());
$("confirm").onclick = () => { $("decision").hidden = true; stopSound(); send({ type: "confirm", version }); };
$("cancel").onclick = () => { $("decision").hidden = true; stopSound(); send({ type: "cancel" }); };
$("form").onsubmit = (e) => {
  e.preventDefault();
  const text = $("text").value.trim();
  if (text) { stopSound(); send({ type: "text", text }); $("text").value = ""; }
};
$("language").onchange = labels;
$("code").onkeydown = (e) => { if (e.key === "Enter") $("start").click(); };

const config = await (await fetch("/config")).json();
document.title = $("title").textContent = config.title;
$("language").replaceChildren(...config.languages.map((l) => new Option({ en: "English", uk: "Українська" }[l], l)));
const own = navigator.language.slice(0, 2);
if (config.languages.includes(own)) $("language").value = own;
// A link like https://demo.example/#code=abc fills the access code and is not sent to the server.
// It is remembered for this tab only, so a reload does not lose it.
function takeCode() {
  const linked = new URLSearchParams(location.hash.slice(1)).get("code");
  if (linked) { sessionStorage.setItem("code", linked); history.replaceState(null, "", location.pathname); }
  const known = sessionStorage.getItem("code");
  if (known) { $("code").value = known; codeFromLink = true; }
}
takeCode();
labels(); live(false);
window.onhashchange = () => { takeCode(); if (!ws) live(false); };
