// Model output is only ever inserted as text nodes, never as HTML.

const ICON = {
  article: '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6M9 12h6M9 16h3"/>',
  report: '<path d="M4 20h16"/><path d="M7 20v-5M12 20V8M17 20v-9"/>',
  story: '<path d="M12 6.5C10.3 5 7.8 4.5 4 5v13c3.8-.5 6.3 0 8 1.5 1.7-1.5 4.2-2 8-1.5V5c-3.8-.5-6.3 0-8 1.5z"/><path d="M12 6.5v13"/>',
  qa: '<path d="M4 5.5A1.5 1.5 0 0 1 5.5 4h13A1.5 1.5 0 0 1 20 5.5v9a1.5 1.5 0 0 1-1.5 1.5H10l-4 3.5V16h-.5A1.5 1.5 0 0 1 4 14.5z"/><path d="M10.2 8.4a1.9 1.9 0 1 1 2.6 1.8c-.5.2-.8.6-.8 1.1v.4"/><path d="M12 13.6h.01"/>',
  conversation: '<path d="M3.5 5.5A1.5 1.5 0 0 1 5 4h8a1.5 1.5 0 0 1 1.5 1.5v5A1.5 1.5 0 0 1 13 12H8l-3 2.5V12a1.5 1.5 0 0 1-1.5-1.5z"/><path d="M17.5 8.5H19a1.5 1.5 0 0 1 1.5 1.5v5a1.5 1.5 0 0 1-1.5 1.5h-.5V19l-3-2.5H11A1.5 1.5 0 0 1 9.5 15v-.5"/>',
  spark: '<path d="M12 3.5l1.7 4.8 4.8 1.7-4.8 1.7-1.7 4.8-1.7-4.8L5.5 10l4.8-1.7z"/><path d="M18.5 15.5l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7z"/>',
  folder: '<path d="M3.5 7.5A1.5 1.5 0 0 1 5 6h4l2 2h8a1.5 1.5 0 0 1 1.5 1.5v8A1.5 1.5 0 0 1 19 19H5a1.5 1.5 0 0 1-1.5-1.5z"/>',
  left: '<path d="M14.5 6.5L9 12l5.5 5.5"/>',
  right: '<path d="M9.5 6.5L15 12l-5.5 5.5"/>',
  moon: '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M4.6 4.6L6 6M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4L6 18M18 6l1.4-1.4"/>',
  download: '<path d="M12 4v11M7.5 10.5L12 15l4.5-4.5"/><path d="M5 19.5h14"/>',
  trash: '<path d="M4.5 7h15M9.5 7V5h5v2M6.5 7l1 12.5h9l1-12.5"/>',
  expand: '<path d="M14 4.5h5.5V10M10 19.5H4.5V14M19.5 4.5l-6 6M4.5 19.5l6-6"/>',
  braces: '<path d="M8.5 4.5C6.5 4.5 6 5.5 6 7.5v2c0 1.5-.8 2.5-2 2.5 1.2 0 2 1 2 2.5v2c0 2 .5 3 2.5 3M15.5 4.5c2 0 2.5 1 2.5 3v2c0 1.5.8 2.5 2 2.5-1.2 0-2 1-2 2.5v2c0 2-.5 3-2.5 3"/>',
  close: '<path d="M6 6l12 12M18 6L6 18"/>',
  stop: '<rect x="6.5" y="6.5" width="11" height="11" rx="1.5"/>',
};

const svg = (name) => `<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">${ICON[name]}</svg>`;

// Tile colour and JSON shape per document type
const TYPES = {
  article: { colour: "blue", schema: "sections[].paragraphs[] + table + list" },
  report: { colour: "green", schema: "sections[].paragraphs[] + table + list" },
  story: { colour: "pink", schema: "sections[].paragraphs[]" },
  qa: { colour: "yellow", schema: "sections[].pairs[] {question, answer}" },
  conversation: { colour: "teal", schema: "speakers[] + sections[].turns[] {speaker, text}" },
};

const IDEAS = {
  article: ["Lithium-ion battery degradation", "Monsoon variability and kharif crop yields", "How UPI routes a payment"],
  report: ["Rooftop solar adoption in tier-2 cities", "Urban groundwater depletion", "Cold-chain losses in fruit supply"],
  story: ["A lighthouse keeper on the Konkan coast", "Two founders run out of runway", "A signal from a dead satellite"],
  qa: ["TCP congestion control", "Personal income tax basics", "How vaccines train the immune system"],
  conversation: ["A farmer and a soil scientist on crop rotation", "A patient asks a doctor about diabetes", "Two engineers review a database migration"],
};

const FORMAT_NOTES = {
  pdf: "Typeset and fitted to the page count",
  docx: "Word document",
  json: "Full structure",
  jsonl: "One training record per section, pair or conversation",
  md: "Markdown",
  html: "Standalone web page",
  txt: "Plain text",
};

const SHARE_COLOURS = ["var(--blue)", "var(--salmon)", "var(--green)", "var(--lavender)", "var(--yellow)", "var(--teal)"];
const SAVED_SETTINGS = "sdg-settings";
const SAVED_THEME = "sdg-theme";

const state = {
  options: null,
  status: null,
  type: "article",
  languages: [], // [{code, percent}] in the order picked; the first is the title's language
  topic: "",
  pages: 2,
  model: null,
  plan: null,
  planError: null,
  run: null, // the document being generated
  view: null, // a saved document opened from the list: {meta, document}
  documents: [],
  tab: "pages",
  page: 1,
  spread: false, // two-page view
  follow: true, // during a run, keep showing the newest page
  versions: {}, // page -> render count, used to bust the image cache
};

const $ = (selector) => document.querySelector(selector);

function h(tag, props = {}, ...children) {
  const element = document.createElement(tag);

  for (const [key, value] of Object.entries(props)) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") element.className = value;
    else if (key === "icon") { element.dataset.icon = value; element.innerHTML = svg(value); } // fixed icons only
    else if (key.startsWith("on")) element.addEventListener(key.slice(2), value);
    else element.setAttribute(key, value === true ? "" : value);
  }

  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    element.append(child instanceof Node ? child : String(child));
  }

  return element;
}

function fillIcons(root = document) {
  for (const element of root.querySelectorAll("[data-icon]")) {
    if (!element.firstChild) element.innerHTML = svg(element.dataset.icon);
  }
}

async function api(path, { method = "GET", body } = {}) {
  const response = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    const detail = Array.isArray(data.detail) ? `Check the form: ${data.detail[0]?.msg}` : data.detail;
    throw new Error(detail || `The server answered ${response.status}`);
  }

  return data;
}

// Languages and their fonts

const language = (code) => state.options.languages.find((l) => l.code === code);
const fontName = (file) => file.replace(/\.[^.]+$/, "");

function registerFonts() {
  const files = [...new Set(state.options.languages.map((l) => l.font).filter(Boolean))];
  const style = document.createElement("style");
  style.textContent = files
    .map((file) => `@font-face{font-family:"${fontName(file)}";src:url("/fonts/${file}") format("truetype");font-display:swap}`)
    .join("\n");
  document.head.append(style);
}

function inLanguage(element, code) {
  const l = language(code);
  if (!l) return element;

  element.lang = l.iso;
  if (l.font) element.style.fontFamily = `"${fontName(l.font)}", var(--font)`;
  if (l.rtl) element.dir = "rtl";
  return element;
}

function names(codes) {
  const list = codes.map((code) => language(code)?.name || code);
  return list.length > 1 ? `${list.slice(0, -1).join(", ")} and ${list.at(-1)}` : list[0];
}

const plural = (n, word) => `${n.toLocaleString()} ${word}${n === 1 ? "" : "s"}`;
const typeOf = (key) => state.options.types.find((type) => type.key === key);
const sectionWord = (type) => (type === "story" ? "scene" : "section");
const date = (iso) => new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short" }).format(new Date(iso));

function tile(type) {
  return h("span", { class: "tile", "data-colour": TYPES[type]?.colour || "blue", icon: type in ICON ? type : "article" });
}

// Theme

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  const button = $("#theme");
  button.replaceChildren(h("span", { icon: theme === "dark" ? "sun" : "moon" }));
  button.setAttribute("aria-label", theme === "dark" ? "Switch to the light theme" : "Switch to the dark theme");
}

function toggleTheme() {
  const theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  try { localStorage.setItem(SAVED_THEME, theme); } catch { /* private browsing */ }
  applyTheme(theme);
}

// 01 Document type

function chooseType(key) {
  state.type = key;
  save();
  renderTypes();
  renderTypeDependent();
  renderPlan();
}

function renderTypes() {
  $("#types").replaceChildren(...state.options.types.map((type) => h("label", { class: "type" },
    h("input", {
      type: "radio", name: "type", value: type.key, checked: type.key === state.type,
      onchange: () => chooseType(type.key),
    }),
    tile(type.key),
    h("span", { class: "type-name" }, type.name))));
}

function renderTypeDependent() {
  const type = typeOf(state.type);

  $("#type-info").replaceChildren(h("span", {}, type.description), h("code", {}, TYPES[type.key]?.schema || "sections[]"));
  $("#ideas").replaceChildren(...(IDEAS[type.key] || []).map((idea) => h("button", {
    type: "button", class: "idea",
    onclick: () => { $("#topic").value = idea; state.topic = idea; save(); $("#topic").focus(); clearNote(); },
  }, idea)));
}

// 02 Languages

function renderLanguages() {
  const picked = state.languages.map((l) => l.code);

  $("#languages").replaceChildren(...state.options.languages.map((l) => {
    const position = picked.indexOf(l.code);
    const native = h("span", { class: "native" }, l.native);
    if (l.code !== "eng") inLanguage(native, l.code);

    return h("button", {
      type: "button", class: "language", "aria-pressed": String(position >= 0),
      "aria-label": position >= 0 && picked.length > 1 ? `${l.name}, language ${position + 1}` : l.name,
      onclick: () => toggleLanguage(l.code),
    },
    h("span", { class: "iso", "aria-hidden": "true" }, picked.length > 1 && position >= 0 ? position + 1 : l.iso),
    native,
    l.code === "eng" ? null : h("span", { class: "english", "aria-hidden": "true" }, l.name));
  }));

  $("#languages-hint").textContent = picked.length > 1
    ? `Sections alternate between these languages in proportion to their share. The title uses ${language(picked[0]).name}.`
    : "Select one language, or several to alternate languages between sections.";

  renderMix();
}

function toggleLanguage(code) {
  const index = state.languages.findIndex((l) => l.code === code);

  if (index >= 0) state.languages.splice(index, 1);
  else state.languages.push({ code, percent: 0 });

  splitEvenly();
  renderLanguages();
  clearNote();
}

function splitEvenly() {
  // The same split as the command line: the first languages get any remainder
  const count = state.languages.length;
  state.languages.forEach((l, i) => { l.percent = Math.floor(100 / count) + (i < 100 % count ? 1 : 0); });
  save();
}

const mixTotal = () => state.languages.reduce((sum, l) => sum + (Number.isFinite(l.percent) ? l.percent : 0), 0);
const mixOk = () => state.languages.length === 1
  || (mixTotal() === 100 && state.languages.every((l) => l.percent >= 1));

function renderMix() {
  const mixed = state.languages.length > 1;
  $("#mix").hidden = !mixed;

  if (mixed) {
    $("#mix-rows").replaceChildren(...state.languages.map((l, i) => {
      const id = `share-${l.code}`;
      return h("div", { class: "mix-row" },
        h("span", { class: "swatch", style: `background:${SHARE_COLOURS[i % SHARE_COLOURS.length]}` }),
        h("label", { for: id }, language(l.code).name),
        h("span", { class: "percent" },
          h("input", {
            id, type: "number", min: "1", max: "99", step: "5", inputmode: "numeric", value: l.percent,
            oninput: (event) => { l.percent = parseInt(event.target.value, 10); save(); renderMixSummary(); },
          }),
          h("span", { "aria-hidden": "true" }, "%")));
    }));
    renderMixSummary();
  } else {
    requestPlan();
  }
}

function renderMixSummary() {
  $("#mix-bar").replaceChildren(...state.languages.map((l, i) => h("span", {
    style: `flex-grow:${Math.max(0, l.percent || 0)};background:${SHARE_COLOURS[i % SHARE_COLOURS.length]}`,
  })));

  const ok = mixOk();
  $("#mix-total").textContent = ok ? "Total 100%" : `Total ${mixTotal()}%. Shares must add up to 100%, at least 1% each.`;
  $("#mix-total").classList.toggle("bad", !ok);
  requestPlan();
}

// 04 Parameters and plan

let planTimer = null;
let planRequest = 0;

function requestPlan() {
  clearTimeout(planTimer);
  planTimer = setTimeout(loadPlan, 150);
}

async function loadPlan() {
  if (!state.languages.length || !mixOk()) {
    state.plan = null;
    state.planError = null;
    renderPlan();
    return;
  }

  const request = ++planRequest;
  const languages = state.languages.map((l) => `${l.code}:${l.percent}`).join(",");

  try {
    const plan = await api(`/api/plan?${new URLSearchParams({ pages: state.pages, languages })}`);
    if (request !== planRequest) return;
    state.plan = plan;
    state.planError = null;
  } catch (error) {
    if (request !== planRequest) return;
    state.plan = null;
    state.planError = error.message;
  }

  renderPlan();
}

function renderPlan() {
  const spec = $("#spec");
  const plan = state.plan;

  if (!plan) {
    spec.replaceChildren(...(state.planError ? [h("dd", { class: "warning" }, state.planError)] : []));
    return;
  }

  const split = Object.entries(plan.split);
  const rows = [
    ["Sections", plural(plan.sections, sectionWord(state.type))],
    ["Target length", `≈ ${plan.words.toLocaleString()} words`],
  ];

  if (split.length > 1) rows.push(["Allocation", split.map(([code, n]) => `${language(code).name} ${n}`).join(" · ")]);
  if (state.type === "conversation") rows.push(["Speakers", "2 to 3, named in the outline"]);

  const items = rows.flatMap(([term, value]) => [h("dt", {}, term), h("dd", {}, value)]);
  const missing = split.filter(([, n]) => n === 0).map(([code]) => code);

  if (missing.length) {
    items.push(h("dd", { class: "warning" },
      `${names(missing)} ${missing.length === 1 ? "gets" : "get"} no sections at this length. Add pages or raise the share.`));
  }

  spec.replaceChildren(...items);
}

function renderPages() {
  $("#pages-value").textContent = plural(state.pages, "page");
  $("#pages").setAttribute("aria-valuetext", plural(state.pages, "page"));
}

function renderModels() {
  const select = $("#model");
  const models = state.status?.models || [];

  if (!models.length) {
    select.replaceChildren(h("option", { value: "" }, state.status?.ollama ? "No models downloaded" : "Ollama is offline"));
    select.disabled = true;
    return;
  }

  if (!models.includes(state.model)) state.model = state.status.default_model;

  select.disabled = false;
  select.replaceChildren(...models.map((name) => h("option", { value: name, selected: name === state.model }, name)));
}

function renderOllama() {
  const status = state.status;
  if (!status) return;

  $("#ollama").dataset.state = status.ollama ? "on" : "off";
  $("#ollama-text").textContent = status.ollama ? "Ollama running" : "Ollama offline";
}

// Generating

function setNote(text, bad = false) {
  $("#submit-note").textContent = text;
  $("#submit-note").classList.toggle("bad", bad);
}

function clearNote() {
  if (state.run?.active) return;

  if (state.status && !state.status.ollama) setNote("Start Ollama to generate: open the Ollama app, or run ollama serve.", true);
  else if (state.status && !state.status.models.length) setNote("Download a model first, for example: ollama pull gemma3", true);
  else setNote("");
}

function formProblem() {
  if (!state.status?.ollama) return ["Start Ollama to generate: open the Ollama app, or run ollama serve.", null];
  if (!state.model) return ["Download a model first, for example: ollama pull gemma3", null];
  if (!state.languages.length) return ["Select at least one language.", $("#languages button")];
  if (!mixOk()) return ["The language shares must add up to 100%.", $("#mix-rows input")];
  if (!state.topic.trim()) return ["Enter a subject.", $("#topic")];
  return null;
}

async function submit() {
  if (state.run?.active) return;

  const problem = formProblem();

  if (problem) {
    setNote(problem[0], true);
    problem[1]?.focus();
    return;
  }

  const settings = {
    type: state.type,
    topic: state.topic.trim(),
    pages: state.pages,
    languages: Object.fromEntries(state.languages.map((l) => [l.code, l.percent])),
    model: state.model,
  };

  $("#generate").disabled = true;

  try {
    const { id } = await api("/api/jobs", { method: "POST", body: settings });
    startRun(id, settings);
  } catch (error) {
    $("#generate").disabled = false;
    setNote(error.message, true);
  }
}

function renderComposerLock() {
  const active = Boolean(state.run?.active);
  $("#generate").disabled = active;
  $("#generate-label").textContent = active ? "Generating" : "Generate document";

  if (active) setNote(`Generating "${state.run.settings.topic}". The files are saved when the last ${sectionWord(state.run.settings.type)} is done.`);
  else clearNote();
}

// A document being generated

let source = null;

function resetOutput() {
  state.page = 1;
  state.follow = true;
  state.versions = {};
  forgetPages();
}

function startRun(id, settings) {
  source?.close();
  state.view = null;
  resetOutput();
  state.run = {
    id, settings,
    active: true,
    phase: "planning",
    title: null,
    speakers: [],
    sections: [],
    done: 0,
    current: null,
    warnings: [],
    lastEventId: -1,
    stopping: false,
    reconnecting: false,
    meta: null,
    message: null,
    pageCount: 0,
  };

  renderComposerLock();
  renderOutput();
  renderDocuments();
  listen(id);

  if (window.matchMedia("(max-width: 1120px)").matches) $("#output").scrollIntoView({ block: "start" });
}

function listen(id) {
  source = new EventSource(`/api/jobs/${id}/events`);

  source.onmessage = (message) => {
    const run = state.run;
    const eventId = Number(message.lastEventId);

    if (!run || run.id !== id || eventId <= run.lastEventId) return;

    run.lastEventId = eventId;
    run.reconnecting = false;
    handle(JSON.parse(message.data));
  };

  source.onerror = () => {
    const run = state.run;
    if (!run?.active) return;

    if (source.readyState === EventSource.CLOSED) {
      finish("error", "Lost the connection to the server. Check that app.py is still running, then reload the page.");
    } else {
      run.reconnecting = true;
      renderOutputHead();
    }
  };
}

function handle(event) {
  const run = state.run;

  switch (event.event) {
    case "outline":
      run.title = event.title;
      run.speakers = event.speakers || [];
      run.sections = event.sections.map((plan) => ({ plan, state: "pending", content: null }));
      run.phase = "writing";
      break;
    case "writing":
      run.current = event.index;
      run.sections[event.index].state = "writing";
      break;
    case "section":
      run.sections[event.index].state = "done";
      run.sections[event.index].content = event.section;
      run.done += 1;
      break;
    case "warning":
      run.warnings.push(event.message);
      break;
    case "pages":
      run.pageCount = event.count;
      for (let n = event.from; n <= event.count; n++) state.versions[n] = (state.versions[n] || 0) + 1;
      if (state.follow || state.page > event.count) state.page = event.count;
      break;
    case "stopping":
      run.stopping = true;
      break;
    case "done":
      run.meta = event.document;
      run.pageCount = event.document.page_count || run.pageCount;
      state.page = 1;
      state.follow = false;
      finish("done");
      loadDocuments();
      return;
    case "cancelled":
      finish("cancelled", "Stopped. Nothing was saved.");
      return;
    case "error":
      finish("error", event.message);
      return;
  }

  renderOutput();
}

function finish(phase, message = null) {
  const run = state.run;
  run.active = false;
  run.phase = phase;
  run.message = message;
  run.sections.forEach((section) => { if (section.state === "writing") section.state = "pending"; });

  source?.close();
  renderComposerLock();
  renderOutput();
  renderDocuments();
}

// Output card (current run or saved document)

function current() {
  if (state.view) {
    const { meta, document: doc } = state.view;
    return { id: meta.id, meta, doc, pageCount: meta.page_count || 0, languages: Object.keys(meta.languages || {}) };
  }

  const run = state.run;
  if (!run) return null;

  return { id: run.id, meta: run.meta, doc: null, pageCount: run.pageCount, languages: Object.keys(run.settings.languages) };
}

function outputSections() {
  if (state.view) {
    const doc = state.view.document;
    const first = (doc.language || "eng").split(",")[0];

    return doc.sections.map((section) => ({
      plan: {
        heading: section.heading,
        language: section.language || first,
        element: section.table ? "table" : section.list?.length ? "list" : "none",
      },
      state: "done",
      content: section,
    }));
  }

  return state.run?.sections || [];
}

function renderOutput() {
  renderOutputHead();
  renderSegments();
  renderTabs();
  renderViewer();
  renderOutline();
  if (state.tab === "json") renderJson();
  renderFoot();
}

function describe(meta) {
  const kind = typeOf(meta.type)?.name || meta.type;
  const pages = meta.page_count || meta.pages;
  return [kind, plural(pages, "page"), names(Object.keys(meta.languages || {})), meta.model].filter(Boolean).join(" · ");
}

function runStatus(run) {
  if (run.reconnecting) return "Reconnecting to the server";
  if (run.stopping && run.active) return `Stopping after the current ${sectionWord(run.settings.type)}`;

  switch (run.phase) {
    case "planning":
      return `Planning the outline with ${run.settings.model}`;
    case "writing": {
      const index = run.current ?? run.done;
      const code = run.sections[index]?.plan.language;
      const mixed = Object.keys(run.settings.languages).length > 1;
      const where = mixed && code ? ` · ${language(code).name}` : "";
      return `Generating ${sectionWord(run.settings.type)} ${index + 1} of ${run.sections.length}${where}`;
    }
    case "done":
      return describe(run.meta);
    default:
      return run.message;
  }
}

function renderOutputHead() {
  const out = current();
  const run = state.run;
  const title = $("#output-title");
  const status = $("#output-status");
  const titleText = state.view?.meta.title || run?.title;

  title.replaceChildren(titleText || (run ? "Untitled" : "Preview"));
  title.removeAttribute("lang");
  title.removeAttribute("dir");
  title.style.fontFamily = "";
  if (titleText && out?.languages[0]) inLanguage(title, out.languages[0]);

  if (state.view) status.textContent = `${describe(state.view.meta)} · ${date(state.view.meta.created)}`;
  else if (run) status.textContent = runStatus(run);
  else status.textContent = "No document loaded";

  status.classList.toggle("bad", run?.phase === "error" && !state.view);

  const stop = $("#stop");
  stop.hidden = !run?.active || Boolean(state.view);
  stop.disabled = Boolean(run?.stopping);
  stop.lastChild.textContent = run?.stopping ? "Stopping" : "Stop";
}

function renderSegments() {
  const run = state.run;
  const show = run && !state.view && run.sections.length && run.phase !== "done";

  $("#segments").replaceChildren(...(show ? run.sections.map((section) => h("span", { "data-state": section.state })) : []));
}

function renderTabs() {
  const out = current();
  const sections = outputSections();

  $("#tab-pages-count").textContent = out?.pageCount || "";
  $("#tab-outline-count").textContent = sections.length || "";

  for (const tab of document.querySelectorAll(".tab")) {
    const selected = tab.dataset.tab === state.tab;
    tab.setAttribute("aria-selected", String(selected));
    tab.tabIndex = selected ? 0 : -1;
    $(`#${tab.getAttribute("aria-controls")}`).hidden = !selected;
  }
}

function selectTab(name, focus = false) {
  state.tab = name;
  renderTabs();
  if (name === "json") renderJson();
  if (focus) $(`#tab-${name}`).focus();
}

// Pages

let thumbsKey = null;

// 2 × 340px pages + 16px gap + 2 × 18px padding
const SPREAD_WIDTH = 2 * 340 + 16 + 2 * 18;

function pageUrl(n) {
  return `/api/documents/${current().id}/pages/${n}?v=${state.versions[n] || 0}`;
}

function emptyState(heading, text, skeleton = true) {
  return [
    skeleton ? h("div", { class: "skeleton", "aria-hidden": "true" }, h("span"), h("span"), h("span"), h("span", { style: "width:80%" })) : null,
    h("h3", {}, heading),
    text ? h("p", {}, text) : null,
  ];
}

function renderViewer() {
  const out = current();
  const count = out?.pageCount || 0;
  const empty = $("#viewer-empty");

  $("#viewer").hidden = !count;
  empty.hidden = Boolean(count);

  if (!count) {
    const run = state.run;
    let content;

    if (!run || state.view) {
      content = emptyState("No document loaded",
        "Set the parameters and generate. Pages appear here as each section is typeset, exactly as they are in the PDF.");
    } else if (run.active) {
      content = emptyState(run.phase === "planning" ? "Planning the outline" : "Typesetting the first page",
        run.phase === "planning"
          ? "The model is choosing the title, the section headings and their order."
          : "The first page appears when the first section is generated.");
    } else {
      content = emptyState(run.phase === "cancelled" ? "Stopped" : "Nothing was generated", run.message, false);
    }

    empty.replaceChildren(...content);
    forgetPages();
    thumbsKey = null;
    return;
  }

  state.page = Math.min(Math.max(1, state.page), count);
  state.spread = fitsSpread(count);
  const shown = shownPages(count);
  const first = shown[0];
  const last = shown.at(-1);
  showPages(shown, count);

  $("#page-number").replaceChildren(shown.length > 1 ? "Pages " : "Page ",
    h("strong", {}, shown.length > 1 ? `${first}–${last}` : first), ` / ${count}`);
  $("#prev").disabled = first === 1;
  $("#next").disabled = last === count;

  renderThumbs(count, shown);
  if ($("#zoom").open) renderZoom();
}

// Needs 2+ pages, except during a run (avoids a layout jump when page 2 arrives)
function fitsSpread(count) {
  const writing = Boolean(state.run?.active) && !state.view;
  return (count > 1 || writing) && $("#page-frame").clientWidth >= SPREAD_WIDTH;
}

// Pages in view: 1–2, 3–4, … in spread mode
function shownPages(count) {
  if (!state.spread) return [state.page];
  const first = state.page - ((state.page - 1) % 2);
  return first < count ? [first, first + 1] : [first];
}

function showPages(shown, count) {
  const right = $("#page-b");
  $("#page-frame").classList.toggle("spread", state.spread);
  showImage($("#page-a"), shown[0], count);

  right.hidden = !state.spread;
  if (!state.spread) return;

  if (shown[1]) {
    right.dataset.state = "page";
    right.disabled = false;
    showImage(right, shown[1], count);
  } else {
    // odd last page stays on the left; placeholder while generating
    right.dataset.state = state.run?.active && !state.view ? "pending" : "blank";
    right.disabled = true;
    right.removeAttribute("aria-label");
    const image = right.querySelector("img");
    delete image.dataset.want;
    image.removeAttribute("src");
  }
}

function showImage(slot, n, count) {
  const image = slot.querySelector("img");
  const url = pageUrl(n);
  slot.dataset.page = n;
  slot.setAttribute("aria-label", `Enlarge page ${n}`);
  if (image.dataset.want === url) return;

  image.dataset.want = url;
  const next = new Image();
  next.src = url;

  // decode before swapping to avoid a blank flash
  next.decode().then(() => {
    if (image.dataset.want !== url) return;
    image.src = url;
    image.alt = `Page ${n} of ${count}`;
  }).catch(() => {});
}

function forgetPages() {
  for (const image of document.querySelectorAll(".page-slot img")) delete image.dataset.want;
}

function renderThumbs(count, shown) {
  const key = `${current().id}:${count}:${Array.from({ length: count }, (_, i) => state.versions[i + 1] || 0).join(",")}`;

  if (key !== thumbsKey) {
    thumbsKey = key;
    $("#thumbs").replaceChildren(...Array.from({ length: count }, (_, i) => h("li", {},
      h("button", {
        type: "button", class: "thumb", "aria-label": `Page ${i + 1}`, "data-page": i + 1,
        onclick: () => goToPage(i + 1),
      },
      h("img", { src: pageUrl(i + 1), alt: "", loading: "lazy" }),
      String(i + 1)))));
  }

  const strip = $("#thumbs");
  for (const thumb of strip.querySelectorAll(".thumb")) {
    thumb.setAttribute("aria-current", String(shown.includes(Number(thumb.dataset.page))));
  }

  // scroll the strip only, not the window
  const box = strip.getBoundingClientRect();
  if (!box.width) return;
  const left = strip.querySelector(`[data-page="${shown[0]}"]`).getBoundingClientRect().left;
  const right = strip.querySelector(`[data-page="${shown.at(-1)}"]`).getBoundingClientRect().right;
  if (left < box.left) strip.scrollLeft -= box.left - left + 4;
  else if (right > box.right) strip.scrollLeft += right - box.right + 4;
}

function goToPage(n) {
  const count = current()?.pageCount || 0;
  if (!count) return;

  state.page = Math.min(Math.max(1, n), count);
  state.follow = Boolean(state.run?.active) && shownPages(count).at(-1) === count;
  renderViewer();
}

// prev/next move by a whole spread
function turnPage(direction) {
  const count = current()?.pageCount || 0;
  if (count) goToPage(shownPages(count)[0] + direction * (state.spread ? 2 : 1));
}

function renderZoom() {
  const count = current()?.pageCount || 0;
  $("#zoom-title").textContent = `Page ${state.page} / ${count}`;
  $("#zoom-image").src = pageUrl(state.page);
  $("#zoom-image").alt = `Page ${state.page} of ${count}`;
  $("#zoom-prev").disabled = state.page === 1;
  $("#zoom-next").disabled = state.page === count;
}

function openZoom() {
  if (!current()?.pageCount) return;
  renderZoom();
  $("#zoom").showModal();
}

// Outline and JSON

function unitCount(content) {
  if (!content) return null;
  if (content.turns?.length) return plural(content.turns.length, "turn");
  if (content.pairs?.length) return plural(content.pairs.length, "pair");
  return plural(content.paragraphs?.length || 0, "paragraph");
}

function wordCount(content) {
  const texts = [...(content.paragraphs || []), ...(content.pairs || []).flatMap((p) => [p.question, p.answer]),
    ...(content.turns || []).map((t) => t.text)];
  return texts.join(" ").split(/\s+/).filter(Boolean).length;
}

function renderOutline() {
  const sections = outputSections();
  const out = current();
  const mixed = (out?.languages.length || 0) > 1;
  const list = $("#outline");

  if (!sections.length) {
    list.replaceChildren(h("li", { class: "outline-empty" },
      state.run?.active ? "The outline appears when the model has planned it." : "No outline yet."));
    return;
  }

  const labels = { done: "Done", writing: "Generating", pending: "Queued" };

  list.replaceChildren(...sections.map((section, i) => {
    const meta = [];
    if (mixed) meta.push(language(section.plan.language)?.name || section.plan.language);
    if (section.plan.element !== "none") meta.push(section.plan.element === "table" ? "Table" : "List");
    if (section.content) meta.push(unitCount(section.content), plural(wordCount(section.content), "word"));

    return h("li", {},
      h("span", { class: "rank" }, String(i + 1).padStart(2, "0")),
      inLanguage(h("span", { class: "outline-heading" }, section.plan.heading), section.plan.language),
      h("span", { class: "state", "data-state": section.state }, labels[section.state]),
      meta.length ? h("span", { class: "outline-meta" }, meta.map((item) => h("span", {}, item))) : null);
  }));
}

function outputJson() {
  if (state.view) return state.view.document;

  const run = state.run;
  if (!run?.title) return null;

  const doc = {
    title: run.title,
    topic: run.settings.topic,
    type: run.settings.type,
    pages: run.settings.pages,
    language: Object.keys(run.settings.languages).join(","),
  };

  if (run.speakers.length) doc.speakers = run.speakers;
  doc.sections = run.sections.filter((section) => section.content).map((section) => section.content);
  return doc;
}

function renderJson() {
  const doc = outputJson();
  $("#json").textContent = doc ? JSON.stringify(doc, null, 2) : "// The JSON appears once the outline is planned.";
}

// Numbers and downloads

function statItems(meta) {
  const stats = meta.stats;
  const items = [[meta.page_count || meta.pages, "Pages"], [stats.sections, meta.type === "story" ? "Scenes" : "Sections"],
    [stats.words, "Words"]];

  if (typeOf(meta.type)?.elements) items.push([stats.tables, "Tables"], [stats.lists, "Lists"]);
  if (meta.type === "qa") items.push([stats.questions, "Q&A pairs"]);
  if (meta.type === "conversation") items.push([stats.turns || 0, "Turns"]);

  return items;
}

function renderFoot() {
  const out = current();
  const meta = out?.meta;
  const notes = state.view ? meta?.notes || [] : state.run?.warnings || [];
  const foot = $("#output-foot");

  foot.hidden = !meta && !notes.length;
  $("#stats").hidden = !meta;
  $("#exports").hidden = !meta;

  if (meta) {
    $("#stats").replaceChildren(...statItems(meta).map(([n, label]) => h("div", {}, h("dt", {}, label), h("dd", {}, n.toLocaleString()))));
    $("#exports").replaceChildren(...state.options.formats.map((kind) => h("a", {
      class: `export${kind === "pdf" ? " primary" : ""}`,
      href: `/api/documents/${meta.id}/download/${kind}`, download: true,
      title: FORMAT_NOTES[kind], "aria-label": `Download ${kind.toUpperCase()}: ${FORMAT_NOTES[kind]}`,
    }, h("span", { icon: "download" }), kind)));
  }

  $("#notes").hidden = !notes.length;
  $("#notes-summary").textContent = `${plural(notes.length, "validation note")}`;
  $("#notes-list").replaceChildren(...notes.map((note) => h("li", {},
    `Kept the best of several attempts for ${note.replace(/^kept the best of \d+ tries for /, "")}`)));
}

// Saved documents

async function loadDocuments() {
  try {
    state.documents = (await api("/api/documents")).documents;
  } catch {
    state.documents = [];
  }

  $("#doc-count").textContent = state.documents.length;
  renderDocuments();
}

function renderDocuments() {
  const box = $("#library-list");

  if (!state.documents.length) {
    box.replaceChildren(h("div", { class: "empty hatched" }, emptyState("Nothing here yet",
      "Generated documents are listed here with all seven exports, so you can reopen, download or delete them.", false)));
    return;
  }

  const busy = Boolean(state.run?.active);
  const openId = state.view?.meta.id || (state.run?.meta?.id ?? null);

  box.replaceChildren(h("ol", { class: "documents" }, state.documents.map((meta, i) => {
    const codes = Object.keys(meta.languages || {});
    const kind = typeOf(meta.type)?.name || meta.type;

    return h("li", { class: "doc-row", "aria-current": meta.id === openId ? "true" : null },
      h("span", { class: "rank", "aria-hidden": "true" }, String(i + 1).padStart(2, "0")),
      tile(meta.type),
      h("button", {
        type: "button", class: "doc-open", disabled: busy,
        title: busy ? "Available when the current document is finished" : null,
        onclick: () => openDocument(meta.id),
      },
      inLanguage(h("span", { class: "doc-title" }, meta.title), codes[0]),
      h("span", { class: "doc-meta" }, `${kind} · ${plural(meta.page_count || meta.pages, "page")} · ${names(codes)} · ${date(meta.created)}`)),
      h("div", { class: "doc-actions" },
        h("a", {
          class: "icon-button", href: `/api/documents/${meta.id}/download/pdf`, download: true,
          "aria-label": `Download the PDF of ${meta.title}`, title: "Download PDF",
        }, h("span", { icon: "download" })),
        h("button", {
          type: "button", class: "icon-button", "aria-label": `Delete ${meta.title}`, title: "Delete",
          onclick: () => deleteDocument(meta),
        }, h("span", { icon: "trash" }))));
  })));
}

async function openDocument(id) {
  try {
    const view = await api(`/api/documents/${id}`);
    source?.close();
    state.run = null;
    state.view = view;
    // refitting an old document can change its page count
    state.documents = state.documents.map((meta) => (meta.id === id ? view.meta : meta));
    resetOutput();
    state.follow = false;
    renderComposerLock();
    renderOutput();
    renderDocuments();
    $("#output").scrollIntoView({ block: "start" });
  } catch (error) {
    alert(error.message);
  }
}

async function deleteDocument(meta) {
  if (!confirm(`Delete "${meta.title}"? Its PDF and every other export are removed from outputs/web.`)) return;

  try {
    await api(`/api/documents/${meta.id}`, { method: "DELETE" });
  } catch (error) {
    alert(error.message);
    return;
  }

  if (state.view?.meta.id === meta.id) state.view = null;
  if (state.run?.meta?.id === meta.id) state.run = null;
  if (!state.view && !state.run) resetOutput();
  renderOutput();
  loadDocuments();
}

// Ollama status: poll faster while it's down

let statusTimer = null;

async function checkStatus() {
  try {
    state.status = await api("/api/status");
  } catch {
    state.status = { ollama: false, models: [], default_model: null };
  }

  renderOllama();
  renderModels();
  clearNote();

  clearTimeout(statusTimer);
  statusTimer = setTimeout(checkStatus, state.status.ollama ? 30000 : 4000);
}

// Saved settings

function save() {
  try {
    localStorage.setItem(SAVED_SETTINGS, JSON.stringify({
      type: state.type, languages: state.languages, topic: state.topic, pages: state.pages, model: state.model,
    }));
  } catch {
    // private browsing
  }
}

function restore() {
  try {
    const saved = JSON.parse(localStorage.getItem(SAVED_SETTINGS)) || {};
    const known = new Set(state.options.languages.map((l) => l.code));

    if (typeOf(saved.type)) state.type = saved.type;
    if (Array.isArray(saved.languages)) state.languages = saved.languages.filter((l) => known.has(l.code));
    if (typeof saved.topic === "string") state.topic = saved.topic;
    if (Number.isInteger(saved.pages)) state.pages = Math.min(state.options.max_pages, Math.max(1, saved.pages));
    if (typeof saved.model === "string") state.model = saved.model;
  } catch {
    // ignore unreadable settings
  }

  if (!state.languages.length) state.languages = [{ code: "eng", percent: 100 }];
  if (state.languages.length > 1 && !mixOk()) splitEvenly();
}

async function resume() {
  const { job } = await api("/api/jobs/current");
  if (job) startRun(job.id, job.settings);
}

function bindEvents() {
  $("#composer").addEventListener("submit", (event) => { event.preventDefault(); submit(); });
  $("#topic").addEventListener("input", (event) => { state.topic = event.target.value; save(); clearNote(); });
  $("#pages").addEventListener("input", (event) => { state.pages = Number(event.target.value); save(); renderPages(); requestPlan(); });
  $("#model").addEventListener("change", (event) => { state.model = event.target.value; save(); });
  $("#split-evenly").addEventListener("click", () => { splitEvenly(); renderMix(); });
  $("#stop").addEventListener("click", async () => {
    $("#stop").disabled = true;
    await api(`/api/jobs/${state.run.id}/cancel`, { method: "POST" }).catch(() => {});
  });

  $("#theme").addEventListener("click", toggleTheme);

  // Tabs, with arrow keys between them
  const tabs = [...document.querySelectorAll(".tab")];
  for (const tab of tabs) {
    tab.addEventListener("click", () => selectTab(tab.dataset.tab));
    tab.addEventListener("keydown", (event) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
      if (!step) return;
      event.preventDefault();
      const next = tabs[(tabs.indexOf(tab) + step + tabs.length) % tabs.length];
      selectTab(next.dataset.tab, true);
    });
  }

  // Page viewer
  $("#prev").addEventListener("click", () => turnPage(-1));
  $("#next").addEventListener("click", () => turnPage(1));
  $("#enlarge").addEventListener("click", openZoom);
  for (const slot of document.querySelectorAll(".page-slot")) {
    slot.addEventListener("click", () => { state.page = Number(slot.dataset.page); openZoom(); });
  }
  $("#viewer").addEventListener("keydown", (event) => {
    if (event.target.closest("input, select")) return;
    if (event.key === "ArrowLeft") { event.preventDefault(); turnPage(-1); }
    if (event.key === "ArrowRight") { event.preventDefault(); turnPage(1); }
  });

  // toggle the spread on resize
  new ResizeObserver(() => {
    const count = current()?.pageCount || 0;
    if (count && fitsSpread(count) !== state.spread) renderViewer();
  }).observe($("#page-frame"));

  $("#zoom-prev").addEventListener("click", () => goToPage(state.page - 1));
  $("#zoom-next").addEventListener("click", () => goToPage(state.page + 1));
  $("#zoom-close").addEventListener("click", () => $("#zoom").close());
  $("#zoom").addEventListener("click", (event) => { if (event.target === $("#zoom")) $("#zoom").close(); });
  $("#zoom").addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft") goToPage(state.page - 1);
    if (event.key === "ArrowRight") goToPage(state.page + 1);
  });
}

async function init() {
  fillIcons();
  applyTheme(document.documentElement.dataset.theme);

  state.options = await api("/api/options");
  state.pages = state.options.default_pages;
  registerFonts();
  restore();

  $("#pages").max = state.options.max_pages;
  $("#pages").value = state.pages;
  $("#topic").value = state.topic;
  $("#format-chips").replaceChildren(...state.options.formats.map((kind) => h("li", { title: FORMAT_NOTES[kind] }, kind)));

  renderTypes();
  renderTypeDependent();
  renderLanguages();
  renderPages();
  renderOutput();
  renderDocuments();
  bindEvents();

  await checkStatus();
  await Promise.all([loadDocuments(), resume()]);
}

init().catch((error) => {
  document.querySelector("main").prepend(h("p", { class: "submit-note bad", role: "alert" },
    `The page could not load: ${error.message}. Check that app.py is running.`));
});
