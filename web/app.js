// Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
import { createAvatar } from "/static/avatar.js";

const $ = (id) => document.getElementById(id);

const T = {
  en: {
    author: "Author: Leonid Shamarin", rights: "All rights reserved. Demo with made-up data.", licences: "3D model licences", startBig: "Start talking",
    start: "Start", stop: "Finish", micOn: "Microphone on", micOff: "Microphone off", code: "Access code", state: { new: "Contact", edit: "Changing a contact", reminder: "Reminder" },
    confirm: "Confirm and save", cancel: "Cancel", send: "Send", text: "Type a message or a correction", noCode: "Enter the access code from the author.", cleared: "Cleared", login: "If a login page opens, just press the login button.",
    examplesLabel: "Try saying, or press to send as text:",
    examples: ["Add Anna Koval, anna at example dot com, no phone", "Wait, the last name is Parker", "Find Emma Anderson and change the city to Lviv", "Remind me to call Emma Anderson tomorrow at 15:00", "Cancel, do not save"],
    steps: ["Fill in", "Check", "Saved"],
    mode: { opening: ["Connecting...", ""], off: ["Voice assistant", "Press Start to talk"], listening: ["Listening", "Speak, pauses are fine"], hearing: ["I hear you", "Finish your phrase"], thinking: ["Thinking...", ""], speaking: ["Speaking", "You can interrupt"], muted: ["Microphone is off", "You can type"] },
    intro: ["Work with a customer database (CRM) by voice", "Press Start and allow the microphone. You can also just type.", "Add, find or change a contact, or set a reminder: \"Remind me to call Anna Koval tomorrow at three\".", "Listen to the read-back. Interrupt at any moment to correct it.", "Say yes, and it is saved and checked in the CRM."],
    introNote: "Use made-up data only. Headphones are recommended.",
    status: { idle: "No form open", editing: "Not saved", confirming: "Waiting for your yes", saving: "Saving...", saved: "Saved and checked", unknown: "Result not confirmed" },
    fields: { first_name: "First name", last_name: "Last name", email: "Email", phone: "Phone", company: "Company", city: "City", country: "Country", note: "Note" },
    reminder: { contact: "Contact", task: "What to do", date: "Date", time: "Time" }, found: "Found", nobody: "Nothing found",
    opening_crm: "Opening the CRM...", ready: "Ready. Speak or type.", noMic: "The microphone is not available. Allow it in the browser's address bar, or just type below.",
    reserve: "The main voice is not available, the reserve one is on.", reconnect: "Reconnecting...",
    correction: "The agent spoke too early: it is not saved yet.",
    tools: { open_contact_form: "Opened the form", set_field: "Filled in", read_form: "Read the form", request_confirmation: "Asks to confirm", save_contact: "Saved and checked", cancel: "Discarded", find_contact: "Search", edit_contact: "Opened for changes", set_reminder: "Reminder" },
    failed: "Not done", none: "none", save: "Save", over: { saved: "Saved and checked", unsure: "Check the CRM", not: "Ended, not saved", idle: "Ended" },
    openCrm: "Open the CRM",
    problem: {
      reminder_day: (r) => `is it ${r.expected}?`, reminder_past: () => "this time has already passed", reminder_hour: () => "morning or evening?", nothing_changed: () => "nothing is changed yet",
      no_such_company: () => "not in the CRM yet",
      duplicate: () => "a contact like this already exists",
      phone_characters: () => "only digits are possible", phone_country: () => "check the country code",
      phone_length: (r) => r.unfinished ? `${r.digits_so_far}… ${r.got} of ${r.expected} digits${r.prefix ? ` after ${r.prefix}` : ""}` : r.expected ? `${r.prefix ? `after ${r.prefix} ` : ""}there must be ${r.expected} digits, not ${r.got}` : "too few digits",
      phone_code: (r) => `${r.prefix} has no numbers that begin like this`,
      spelling: (r) => `spelled: ${r.expected}`, email_at: () => "there must be one @ sign", email_name: () => "the part before @ is missing", email_domain: () => "the part after @ is missing",
      email_ending: () => "check the ending, for example .com", email_dot: () => "a dot is in the wrong place",
      email_characters: () => "Latin letters, digits and . _ - only", email_domain_typo: (r) => `is it ${r.expected}?`,
    },
    ended: { stopped: "Finished.", idle: "Finished: nobody spoke for a while.", session_limit: "Finished: the time limit is reached.", no_provider: "The voice service is not available now. Try again later.", crm_down: "The CRM does not open right now. Try again later.", busy: "Someone is using the demo. Try again in a few minutes.", bad_code: "Wrong access code.", bad_language: "This language is not available.", daily_limit: "Today's limit of sessions is reached.", error: "Something failed. Start again.", lost: "The connection is lost. Check the internet and press Start." },
    notSaved: "The last data was not saved.", open: "Open in CRM", unsure: "It is not known whether the data was saved: check the CRM.", finishing: "Finishing...",
  },
  uk: {
    author: "Автор: Leonid Shamarin", rights: "Усі права захищено. Демо з вигаданими даними.", licences: "Ліцензії 3D-моделі", startBig: "Почати розмову",
    start: "Почати", stop: "Завершити", micOn: "Мікрофон увімкнено", micOff: "Мікрофон вимкнено", code: "Код доступу", state: { new: "Контакт", edit: "Зміна контакту", reminder: "Нагадування" },
    confirm: "Підтвердити і зберегти", cancel: "Скасувати", send: "Надіслати", text: "Напишіть...", noCode: "Введіть код доступу, який дав автор.", cleared: "Очищено", login: "Якщо відкриється сторінка входу, просто натисніть кнопку входу.",
    examplesLabel: "Скажіть або натисніть, щоб надіслати текстом:",
    examples: ["Додай Анну Коваль, пошта anna@example.com, телефону немає", "Стій, прізвище Шевченко", "Знайди Emma Anderson і зміни місто на Львів", "Нагадай зателефонувати Emma Anderson завтра о 15:00", "Скасуй, не зберігай"],
    steps: ["Заповнення", "Перевірка", "Збережено"],
    mode: { opening: ["З'єднуюся...", ""], off: ["Голосова помічниця", "Натисніть \"Почати\""], listening: ["Слухаю", "Говоріть, паузи не заважають"], hearing: ["Чую вас", "Договоріть фразу"], thinking: ["Думаю...", ""], speaking: ["Говорю", "Можна перебити"], muted: ["Мікрофон вимкнено", "Можна писати"] },
    intro: ["Працюйте з базою клієнтів (CRM) голосом", "Натисніть \"Почати\" і дозвольте мікрофон. Можна й просто писати.", "Додайте, знайдіть чи змініть контакт або поставте нагадування: \"Нагадай зателефонувати Анні Коваль завтра о третій\".", "Послухайте, що записано. Перебивайте й виправляйте будь-коли.", "Скажіть \"так\", і все буде збережено й перевірено в CRM."],
    introNote: "Використовуйте лише вигадані дані. Краще в навушниках.",
    status: { idle: "Форму не відкрито", editing: "Не збережено", confirming: "Чекає на ваше \"так\"", saving: "Зберігаю...", saved: "Збережено і перевірено", unknown: "Результат не підтверджено" },
    fields: { first_name: "Ім'я", last_name: "Прізвище", email: "Email", phone: "Телефон", company: "Компанія", city: "Місто", country: "Країна", note: "Нотатка" },
    reminder: { contact: "Контакт", task: "Що зробити", date: "Дата", time: "Час" }, found: "Знайдено", nobody: "Нічого не знайдено",
    opening_crm: "Відкриваю CRM...", ready: "Готово. Говоріть або пишіть.", noMic: "Мікрофон недоступний. Дозвольте його в адресному рядку браузера або просто пишіть нижче.",
    reserve: "Основний голос недоступний, увімкнено запасний.", reconnect: "Відновлюю з'єднання...",
    correction: "Агент поспішив: ще не збережено.",
    tools: { open_contact_form: "Форму відкрито", set_field: "Заповнено", read_form: "Форму прочитано", request_confirmation: "Просить підтвердити", save_contact: "Збережено і перевірено", cancel: "Скасовано", find_contact: "Пошук", edit_contact: "Відкрито для змін", set_reminder: "Нагадування" },
    failed: "Не виконано", none: "немає", save: "Збереження", over: { saved: "Збережено і перевірено", unsure: "Перевірте в CRM", not: "Завершено, не збережено", idle: "Завершено" },
    openCrm: "Відкрити CRM",
    problem: {
      reminder_day: () => "уточнюю день", reminder_past: () => "цей час уже минув", reminder_hour: () => "ранок чи вечір?", nothing_changed: () => "ще нічого не змінено",
      no_such_company: () => "такої компанії в CRM ще немає",
      duplicate: () => "такий контакт уже є",
      phone_characters: () => "можливі лише цифри", phone_country: () => "перевірте код країни",
      phone_length: (r) => r.unfinished ? `${r.digits_so_far}… цифр${r.prefix ? ` після ${r.prefix}` : ""}: ${r.got} із ${String(r.expected).replaceAll("or", "або").replace("from", "від").replace("to", "до")}` : r.expected ? `${r.prefix ? `після ${r.prefix} ` : ""}має бути цифр: ${String(r.expected).replace("from", "від").replace("to", "до").replaceAll("or", "або")}, а не ${r.got}` : "замало цифр",
      phone_code: (r) => `у ${r.prefix} немає номерів із таким початком`,
      spelling: (r) => `по літерах: ${r.expected}`, email_at: () => "має бути один знак @", email_name: () => "немає частини перед @", email_domain: () => "немає частини після @",
      email_ending: () => "перевірте закінчення, наприклад .com", email_dot: () => "крапка не на своєму місці",
      email_characters: () => "лише латинські літери, цифри та . _ -", email_domain_typo: (r) => `це ${r.expected}?`,
    },
    ended: { stopped: "Завершено.", idle: "Завершено: довго ніхто не говорив.", session_limit: "Завершено: вичерпано ліміт часу.", no_provider: "Голосовий сервіс зараз недоступний. Спробуйте пізніше.", crm_down: "CRM зараз не відкривається. Спробуйте пізніше.", busy: "Демо зараз зайняте. Спробуйте за кілька хвилин.", bad_code: "Неправильний код доступу.", bad_language: "Ця мова недоступна.", daily_limit: "Вичерпано денний ліміт сесій.", error: "Сталася помилка. Почніть знову.", lost: "З'єднання втрачено. Перевірте інтернет і натисніть \"Почати\"." },
    notSaved: "Останні дані не збережено.", open: "Відкрити в CRM", unsure: "Невідомо, чи збережено дані: перевірте в CRM.", finishing: "Завершую...",
  },
};

const MAIN = ["first_name", "last_name", "email", "phone"]; // the others are shown when they are filled
let t = T.en, ws = null, ended = false, status = "idle", version = 0, session = 0, micStarting = false;
let startedAt = -1e4, codeFromLink = false;
let crmUrl = "", problems = {}, shown = {};
let ctx = null, micStream = null, micNode = null, micOn = false;
let mode = "", heardAt = -1e4, waitingSince = 0, meter = null, inLevel = null, outLevel = null, began = 0;
let endReason = "", crmLogin = false;
let outcome = ""; // how the last talk ended
let opening = false; // the CRM and the voice service are not ready yet
let finishing = false; // Finish was pressed, the server is closing the session
let sound = { open: 0, wide: 0.5 };
let turn = 0, nextTime = 0, playing = new Set(), frameUrl = null, bubble = null;

function labels() {
  t = T[$("language").value] || T.en;
  document.documentElement.lang = $("language").value || "en";
  for (const id of ["start", "stop", "confirm", "cancel", "send", "examplesLabel", "author", "rights", "licences"]) $(id).textContent = t[id];
  showMic(); $("recordHint").textContent = t.login;
  $("notice").textContent = outcome ? endText() : "";
  $("code").placeholder = t.code; $("code").setAttribute("aria-label", t.code);
  $("text").placeholder = t.text; $("text").setAttribute("aria-label", t.text);
  showIntro();
  $("chips").replaceChildren(...t.examples.map((text) => {
    const chip = document.createElement("button");
    chip.type = "button"; chip.textContent = text; chip.onclick = () => say(text);
    return chip;
  }));
  setMode(ctx ? mode : "off"); problems = {};
  showState(shown.values ? shown : { status, values: {} });
  if (outcome) { $("state").textContent = t.over[outcome]; $("decision").hidden = true; }
}

function endText() {
  const tail = outcome === "unsure" ? ` ${t.unsure}` : outcome === "not" ? ` ${t.notSaved}` : "";
  return (t.ended[endReason] || t.ended.error) + tail;
}

function showIntro() {
  const [title, ...steps] = t.intro, make = (tag, text) => { const x = document.createElement(tag); x.textContent = text; return x; };
  const list = document.createElement("ol");
  list.append(...steps.map((text) => make("li", text)));
  const go = make("button", t.startBig);
  go.className = "primary"; go.type = "button"; go.onclick = () => $("start").click();
  $("intro").replaceChildren(make("h2", title), list, go, make("small", t.introNote));
}

function showMic() {
  $("mic").setAttribute("aria-pressed", micOn); $("mic").textContent = micOn ? t.micOn : t.micOff;
}

const LEVEL = new Uint8Array(256);
function loudness(node) {
  if (!node) return 0;
  node.getByteTimeDomainData(LEVEL);
  let sum = 0;
  for (const x of LEVEL) sum += (x - 128) ** 2;
  return Math.sqrt(sum / LEVEL.length) / 128;
}

function setMode(name) {
  mode = name; $("voice").dataset.mode = name;
  [$("mode").textContent, $("modeHint").textContent] = t.mode[name];
}

// Mouth shape from the voice: louder opens it, bright sounds like "ee" and "s" make it wider.
const BINS = new Uint8Array(128);
function mouthShape(now) {
  if (window.speechSynthesis?.speaking) return { open: 0.25 + 0.25 * Math.sin(now / 55) * Math.sin(now / 130), wide: 0.5 };
  if (!outLevel || !playing.size) return { open: 0, wide: 0.5 };
  const level = loudness(outLevel);
  outLevel.getByteFrequencyData(BINS);
  let low = 1, high = 1; // about 200-900 Hz and 1500-4500 Hz
  const bin = ctx.sampleRate / 256;
  for (let i = 1; i < 40; i++) { const hz = i * bin; if (hz < 1000) low += BINS[i]; else if (hz > 1500 && hz < 4500) high += BINS[i]; }
  return { open: level < 0.008 ? 0 : Math.min(1, level * 3.8), wide: Math.min(1, high / low) };
}
// The 3D assistant, or a flat drawing where 3D is not available or would be slow.
let drawAvatar = null;
import("/static/robot.js").then((m) => m.createRobot($("avatar"), { force: location.search === "?3d" }))
  .catch(flat).then((draw) => { drawAvatar = draw; $("avatar").classList.add("ready"); });
function flat() { $("avatar").classList.add("flat"); return createAvatar($("avatar")); }

// If the computer is too slow for 3D, the talk matters more: change to the drawing.
let frameAt = 0, slowFrames = 0;
function watchSpeed(now) {
  const gap = now - frameAt; frameAt = now;
  if (drawAvatar?.broken) { drawAvatar.stop(); drawAvatar = flat(); }
  if (!drawAvatar?.stop || gap > 3000) return; // a longer gap is a hidden tab
  slowFrames = gap > 120 ? slowFrames + 1 : Math.max(0, slowFrames - 0.5);
  if (slowFrames > 15 && location.search !== "?3d") { drawAvatar.stop(); drawAvatar = flat(); }
}
function animate(now) {
  watchSpeed(now);
  sound = mouthShape(now);
  drawAvatar?.(now, mode, sound);
  requestAnimationFrame(animate); // the browser pauses it when the tab is not visible
}

// Shows whether the agent listens, thinks or speaks, and that the microphone really hears.
function tick() {
  if (!ctx) return;
  const now = performance.now(), mic = micOn ? loudness(inLevel) : 0;
  if (mic > 0.03) heardAt = now;
  const hears = now - heardAt < 500, waits = waitingSince && now - waitingSince < 20000;
  const next = opening ? "opening" : playing.size || window.speechSynthesis?.speaking ? "speaking" : hears ? "hearing" : waits ? "thinking" : micOn ? "listening" : "muted";
  if (next !== mode) setMode(next);
  const level = Math.min(1, (playing.size ? loudness(outLevel) : mic) * 5);
  [...$("bars").children].forEach((bar, i) => { bar.style.transform = `scaleY(${(0.15 + level * [0.5, 0.8, 1, 0.8, 0.5][i]).toFixed(2)})`; });
  const s = Math.floor((now - began) / 1000);
  $("clock").textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function say(text) { stopSound(); waitingSince = performance.now(); send({ type: "text", text }); }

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
  if (["idle", "confirming", "saved"].includes(m.status)) problems = {};
  const before = shown.values || {};
  status = m.status; shown = m; version = m.version ?? 0;
  const kind = m.form || "new", was = m.was || {}, names = kind === "reminder" ? t.reminder : t.fields;
  $("stateLabel").textContent = t.state[kind];
  $("state").textContent = t.status[status]; $("state").dataset.status = status;
  $("decision").hidden = status !== "confirming";
  const step = { editing: 0, confirming: 1, saving: 2, unknown: 2, saved: 3 }[status] ?? -1;
  $("steps").replaceChildren(...t.steps.map((name, i) => {
    const item = document.createElement("li");
    item.textContent = name; item.className = i < step ? "done" : i === step ? "now" : "";
    if (i === step) item.setAttribute("aria-current", "step");
    return item;
  }));
  const known = /^https?:\/\//.test(crmUrl) && /^\w+$/.test(m.record_id || "");
  const unknown = m.status === "unknown" && /^https?:\/\//.test(crmUrl);
  $("record").hidden = !known && !unknown; $("record").textContent = known ? t.open : t.openCrm;
  $("recordHint").hidden = $("record").hidden || !crmLogin;
  if (unknown) $("record").href = `${crmUrl.replace(/\/+$/, "")}/#${kind === "reminder" ? "Task" : "Contact"}`;
  if (known) $("record").href = `${crmUrl.replace(/\/+$/, "")}/#${kind === "reminder" ? "Task" : "Contact"}/view/${m.record_id}`;
  $("values").replaceChildren(...Object.entries(names).filter(([k]) => kind === "reminder" || MAIN.includes(k) || was[k] || m.values[k] || problems[k]).map(([k, label]) => {
    const dt = document.createElement("dt"), dd = document.createElement("dd");
    dt.textContent = label; dd.textContent = (k === "date" ? longDate(m.values[k]) : m.values[k]) || (["confirming", "saving", "saved"].includes(m.status) ? t.none : "");
    if (!m.values[k]) dd.className = "none";
    if (m.values[k] && m.values[k] !== before[k]) dd.className = "fresh";
    if (was[k] !== undefined && was[k] !== (m.values[k] || "")) { // a change of a stored contact
      const old = document.createElement("s"); old.textContent = was[k] || t.none; dd.prepend(old, " → "); dd.classList.add("changed");
    }
    if (problems[k]) {
      const why = document.createElement("span");
      why.className = problems[k].unfinished ? "problem unfinished" : "problem"; why.textContent = problems[k].text; dd.append(why);
    }
    const cell = document.createElement("div"); cell.append(dt, dd); return cell;
  }));
  if (status === "confirming") $("decision").scrollIntoView({ block: "nearest" }); // the buttons must be seen
}

function longDate(day) {
  if (!day) return "";
  return new Date(`${day}T12:00`).toLocaleDateString($("language").value || "en", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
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
  source.buffer = audio; source.connect(outLevel || ctx.destination);
  waitingSince = 0;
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
  else if (m.type === "user") { waitingSince = performance.now(); line("user", m.text, true); }
  else if (m.type === "agent") line(m.type, m.text, true);
  else if (m.type === "turn_done") { bubble = null; if (performance.now() - waitingSince > 800) waitingSince = 0; }
  else if (m.type === "interrupted") { turn = m.turn; stopSound(); bubble = null; }
  else if (m.type === "tool") {
    const ok = m.result.ok, value = m.name === "set_field" ? `: ${t.fields[m.args.field] || ""} = ${m.args.value ?? ""}` : m.name === "find_contact" ? `: ${m.args.query ?? ""}` : m.name === "set_reminder" ? `: ${m.args.text ?? ""}` : "";
    const why = ok ? "" : t.problem[m.result.problem || m.result.error]?.(m.result);
    if (m.name === "set_field" && m.args.field) {
      if (why) problems[m.args.field] = { text: why, unfinished: m.result.unfinished }; else if (ok) delete problems[m.args.field];
      if (shown.values) showState(shown);
    }
    if (m.result.offer_typing) $("text").focus();
    const people = m.result.found?.length ? `. ${t.found}: ${m.result.found.map((x) => x.name).join(", ")}` : m.result.found ? `. ${t.nobody}` : "";
    const time = m.ms >= 100 ? ` · ${(m.ms / 1000).toFixed(1)} s` : "";
    const done = m.name === "set_field" && ok && !m.args.value ? `${t.cleared}: ${t.fields[m.args.field] || ""}` : `${t.tools[m.name] || m.name}${value}${people}`;
    line(ok || m.result.unfinished ? "step" : "step bad", ok ? `✓ ${done}${time}` : m.result.unfinished ? `… ${why}` : why ? `! ${value.slice(2) || t.save}: ${why}` : `! ${t.failed}: ${m.name === "save_contact" ? t.save : t.tools[m.name] || m.name}${value}`);
    bubble = null;
  }
  else if (m.type === "say") {
    const u = new SpeechSynthesisUtterance(m.text);
    u.lang = m.language === "uk" ? "uk-UA" : "en-US";
    window.speechSynthesis?.speak(u);
  }
  else if (m.type === "status") $("notice").textContent = t[m.text] || "";
  else if (m.type === "ready") { crmUrl = m.crm_url || ""; crmLogin = !!m.crm_login; opening = false; $("notice").textContent = t.ready; startMic(); }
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
    if (mine !== session || ended || finishing) return stream.getTracks().forEach((x) => x.stop());
    micStream = stream;
    micNode = new AudioWorkletNode(ctx, "mic");
    micNode.port.onmessage = (e) => { if (micOn && ws?.readyState === 1 && ws.bufferedAmount < 200000) ws.send(e.data); };
    const source = ctx.createMediaStreamSource(micStream);
    source.connect(inLevel = ctx.createAnalyser());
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
  document.body.classList.toggle("live", on); if (on) document.body.classList.add("used");
  $(on ? "voice" : "heroFace").prepend($("avatar"));
  $("start").hidden = on; $("mic").hidden = $("stop").hidden = !on;
  $("language").hidden = on; $("examples").hidden = $("clock").hidden = $("bars").hidden = !on;
  $("code").hidden = on || !config.code_required || codeFromLink;
  $("text").disabled = $("send").disabled = !on;
  $("stop").disabled = false;
}

function finish(reason) {
  if (ended) return;
  ended = true;
  // After a lost connection a save may still be running on the server.
  const unsure = ["saving", "unknown"].includes(status) || (reason === "lost" && status === "confirming");
  if (reason === "bad_code") { codeFromLink = false; sessionStorage.removeItem("code"); }
  $("decision").hidden = true;
  endReason = reason; opening = false;
  outcome = unsure ? "unsure" : ["editing", "confirming"].includes(status) ? "not" : status === "saved" ? "saved" : "idle"; $("state").textContent = t.over[outcome];
  $("notice").textContent = endText();
  document.body.classList.toggle("result", Object.values(shown.values || {}).some(Boolean));
  if (unsure && /^https?:\/\//.test(crmUrl) && $("record").hidden) {
    $("record").textContent = t.openCrm; $("record").href = `${crmUrl.replace(/\/+$/, "")}/#Contact`;
    $("record").hidden = false; $("recordHint").hidden = !crmLogin;
  }
  showIntro();
  stopMic(); stopSound(); live(false);
  $("chat").scrollTop = $("chat").scrollHeight;
  $("notice").classList.toggle("bad", reason !== "stopped");
  if (reason === "bad_code") $("code").select(); else $("start").focus();
  clearInterval(meter); setMode("off"); inLevel = outLevel = null;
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
  ended = finishing = false; opening = true; outcome = ""; micStarting = false; turn = 0; bubble = null;
  $("chat").replaceChildren(); $("frame").hidden = true; $("placeholder").hidden = false; $("placeholder").textContent = t.opening_crm; showState({ status: "idle", values: {} });
  live(true); $("stop").focus();
  ctx = new AudioContext(); // must be created by a click, otherwise the browser mutes it
  outLevel = ctx.createAnalyser(); outLevel.fftSize = 256; outLevel.connect(ctx.destination);
  heardAt = -1e4; waitingSince = 0; began = performance.now();
  clearInterval(meter); meter = setInterval(tick, 80); tick();
  try { await ctx.audioWorklet.addModule("/static/mic-worklet.js"); } catch { /* text still works */ }
  if (ended || mine !== session) return;
  const socket = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
  ws = socket; socket.binaryType = "arraybuffer";
  socket.onopen = () => send({ type: "start", language: $("language").value, code: $("code").value.trim(), utc_offset: -new Date().getTimezoneOffset() });
  socket.onmessage = (e) => { if (ws !== socket) return; typeof e.data === "string" ? onMessage(JSON.parse(e.data)) : onBinary(e.data); };
  socket.onclose = () => { if (ws === socket) finish("lost"); };
};
$("stop").onclick = () => {
  if (performance.now() - startedAt < 900) return; // the second half of a double click on Start
  if (ws?.readyState !== 1) return finish("stopped");
  // The server answers after a running save has finished, so the last status is the true one.
  finishing = true; stopMic(); stopSound(); $("decision").hidden = true; $("stop").disabled = true;
  $("notice").textContent = t.finishing;
  send({ type: "stop" });
  const mine = session;
  setTimeout(() => { if (mine === session) finish("lost"); }, 65000);
};
$("mic").onclick = () => (micOn ? stopMic() : startMic());
$("confirm").onclick = () => { $("decision").hidden = true; stopSound(); waitingSince = performance.now(); send({ type: "confirm", version }); $("text").focus(); };
$("cancel").onclick = () => { $("decision").hidden = true; stopSound(); waitingSince = performance.now(); send({ type: "cancel" }); $("text").focus(); };
$("form").onsubmit = (e) => {
  e.preventDefault();
  const text = $("text").value.trim();
  if (text) { say(text); $("text").value = ""; }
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
labels(); live(false); requestAnimationFrame(animate);
window.onhashchange = () => { takeCode(); if (!ws) live(false); };
