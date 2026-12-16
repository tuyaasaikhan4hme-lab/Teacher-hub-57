const STATUSES = ["Ноорог", "Илгээсэн", "Хянаж байгаа", "Засвар шаардлагатай", "Баталгаажсан"];
const PLAN_TYPE = "Багшийн үйл ажиллагааны төлөвлөгөө";
const PLAN_ACCEPT = ".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.odt,.jpg,.jpeg,.png";
const PLAN_NAMES = [PLAN_TYPE, "Жилийн төлөвлөгөө", "Улирлын төлөвлөгөө", "Сарын төлөвлөгөө", "Нэгж хичээлийн төлөвлөгөө", "Ээлжит хичээлийн төлөвлөгөө", "Ялгаатай / ганцаарчилсан сургалтын төлөвлөгөө", "Дугуйлан, секцийн төлөвлөгөө", "Анги удирдсан багшийн ажлын төлөвлөгөө", "Мэргэжил дээшлүүлэх төлөвлөгөө", "Сурагчийн хөгжлийг дэмжих төлөвлөгөө", "Эцэг эхтэй хамтран ажиллах төлөвлөгөө"];
const BUILTIN_TYPES = [PLAN_TYPE, "Жилийн төлөвлөгөө", "Улирлын төлөвлөгөө", "Сарын төлөвлөгөө", "Нэгж хичээлийн төлөвлөгөө", "Ээлжит хичээлийн төлөвлөгөө", "Ялгаатай / ганцаарчилсан сургалтын төлөвлөгөө", "Дугуйлан, секцийн төлөвлөгөө", "Улирлын тайлан", "Хагас жилийн тайлан", "Жилийн эцсийн тайлан", "Үйл ажиллагааны тайлан", "Ангийн ажлын тайлан", "Хурлын тэмдэглэл", "Бусад баримт"];
const CATEGORY_LABELS = { plan: "Төлөвлөгөө", report: "Тайлан", other: "Бусад" };
const customTypes = () => state.docTypes || [];
const allTypes = () => [...BUILTIN_TYPES.filter((type) => type !== "Бусад баримт"), ...customTypes().map((item) => item.name), "Бусад баримт"];
const planNames = () => [...PLAN_NAMES, ...customTypes().filter((item) => item.category === "plan").map((item) => item.name)];
const docGuides = () => [...DOC_GUIDES, ...customTypes().filter((item) => item.guide).map((item) => [item.name, item.guide])];
const SECTIONS = [
  ["goal", "Зорилго", "Баримтын зорилгыг бичнэ үү"],
  ["activities", "Хэрэгжүүлсэн ажил", "Хийсэн ажил, үйл ажиллагаагаа тэмдэглэнэ үү"],
  ["results", "Хүрсэн үр дүн", "Бодит үр дүнг бичнэ үү"],
  ["evidence", "Нотлох баримт", "Хавсралт, эх сурвалжийг дурдана уу"],
  ["next_actions", "Дараагийн арга хэмжээ", "Цаашдын ажлаа бичнэ үү"],
];
const AI_ACTIONS = ["Тайлан боловсруулах", "Жилийн болон сарын төлөвлөгөө боловсруулах", "Ээлжит хичээлийн төлөвлөгөө боловсруулах", "Ангийн ажлын тайлан боловсруулах", "Хурлын тэмдэглэл боловсруулах", "Үйл ажиллагааны тайлан боловсруулах", "Өгсөн мэдээллийг албан бичгийн найруулгатай болгох", "Өмнөх тайланг нэгтгэн дүгнэх", "Дутуу мэдээллийг илрүүлж, тодруулах", "Тайланг шаардлагатай загварт оруулах"];
const ROLE_LABELS = { teacher: "Багш", admin: "Сургалтын удирдлага", system_admin: "Системийн администратор", director: "Захирал" };
const canManage = () => ["admin", "system_admin"].includes(state.user?.role);
const LEVEL_LABELS = { primary: "Бага анги", middle: "Дунд анги", senior: "Ахлах анги" };
const LEVEL_RANGES = { primary: "1–5-р анги", middle: "6–9-р анги", senior: "10–12-р анги" };
const levelsOf = (value) => String(value || "").split(",").filter((level) => LEVEL_LABELS[level]);
const myLevels = () => (state.user?.role === "admin" ? levelsOf(state.user.level) : []);
const myLevel = () => myLevels().join(",");
const myLevelLabel = () => myLevels().map((level) => LEVEL_LABELS[level]).join(" · ");
const myLevelRange = () => myLevels().map((level) => LEVEL_RANGES[level]).join(", ");
const canReviewDoc = (doc) => canManage() && (!myLevels().length || !doc.level || myLevels().includes(doc.level));
const levelTag = (level) => (LEVEL_LABELS[level] ? `<span class="level-tag level-${level}">${LEVEL_LABELS[level]}</span>` : "");
const isDirector = () => state.user?.role === "director";
const state = { compose: null, noteImages: [], docNote: { doc: null, notes: [], images: [], body: "" }, classes: [], students: [], avatarHintClosed: false, pendingAvatar: "", chat: { channels: [], unread: 0, active: "general", messages: [], lastId: 0, ticks: 0 }, chatTimer: null, chatBadgeTimer: null, docTab: "all", classNotes: [], noteFilter: "", waste: [], wasteMonth: new Date().toISOString().slice(0, 7), templates: [], selected: new Set(), user: null, csrf: "", docs: [], users: [], stats: null, audit: [], view: "dashboard", search: "", statusFilter: "", typeFilter: "", modal: null, noticesOpen: false, saving: false, saveTimer: null, assistantContent: null, assistantMissing: [], assistantNotice: "" };
const $ = (selector, root = document) => root.querySelector(selector);
const esc = (value = "") => String(value).replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);
const fmtDate = (value) => value ? new Intl.DateTimeFormat("mn-MN", { day: "numeric", month: "short", year: "numeric" }).format(new Date(`${value.slice(0, 10)}T00:00:00`)) : "Товлоогүй";
const shortDate = (value) => value ? new Intl.DateTimeFormat("mn-MN", { day: "numeric", month: "short" }).format(new Date(value)) : "—";

async function api(path, options = {}) {
  const headers = { ...(options.body ? { "Content-Type": "application/json" } : {}), ...(options.method && options.method !== "GET" && state.csrf ? { "X-CSRF-Token": state.csrf } : {}), ...options.headers };
  const response = await fetch(path, { ...options, headers, credentials: "same-origin" });
  const data = response.headers.get("Content-Type")?.includes("application/json") ? await response.json() : null;
  if (!response.ok) throw new Error(data?.error || "Хүсэлтийг боловсруулахад алдаа гарлаа.");
  return data;
}
const jsonBody = (method, data) => ({ method, body: JSON.stringify(data) });

function icon(name, size = 19) {
  const shapes = {
    grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
    file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h8"/>',
    spark: '<path d="m12 3 1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2L12 3Z"/><path d="m19 14 1.2 2.8L23 18l-2.8 1.2L19 22l-1.2-2.8L15 18l2.8-1.2L19 14Z"/>',
    users: '<path d="M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="10" cy="7" r="4"/><path d="M20 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
    bell: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    image: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8.5" cy="9.5" r="1.5"/><path d="m21 16-5-5L6 20"/>',
    arrow: '<path d="M7 17 17 7M7 7h10v10"/>',
    check: '<path d="m5 12 4 4L19 6"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    alert: '<path d="m10.3 3.9-8.1 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.8-3.1l-8.1-14a2 2 0 0 0-3.4 0Z"/><path d="M12 9v4m0 4h.01"/>',
    download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>',
    logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
    chat: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
    close: '<path d="m18 6-12 12M6 6l12 12"/>',
    paper: '<path d="M12 3v12m0 0 4-4m-4 4-4-4"/><path d="M5 20h14"/>',
    shield: '<path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11Z"/><path d="m9 12 2 2 4-4"/>',
    heart: '<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1 1.1L12 21l7.8-7.5 1-1.1a5.5 5.5 0 0 0 0-7.8Z"/>',
    leaf: '<path d="M11 20A7 7 0 0 1 4 13c0-5 4-9 16-10-1 12-5 16-9 17Z"/><path d="M4 21c3-6 6-9 11-12"/>',
    access: '<circle cx="12" cy="4.5" r="2"/><path d="M5 8.5 12 10l7-1.5M12 10v4.5M9 21l3-6.5 3 6.5"/>',
    award: '<circle cx="12" cy="9" r="6"/><path d="m8.5 14 -1.5 8 5-3 5 3-1.5-8"/>',
    book: '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2Z"/>',
  };
  return `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${shapes[name] || shapes.file}</svg>`;
}

function toast(message, kind = "success") {
  const node = document.createElement("div");
  node.className = `toast toast-${kind}`;
  node.textContent = message;
  $("#toast-root").append(node);
  setTimeout(() => node.remove(), 3600);
}

function statusBadge(status) {
  const styles = { "Ноорог": "draft", "Илгээсэн": "submitted", "Хянаж байгаа": "reviewing", "Засвар шаардлагатай": "revision", "Баталгаажсан": "approved" };
  return `<span class="status status-${styles[status] || "draft"}"><i></i>${esc(status)}</span>`;
}

function loginView(message = "") {
  $("#app").innerHTML = `
    <main class="login-shell">
      <section class="login-story">
        <div class="school-lockup"><img class="lockup-logo" src="/school-logo.jpg" alt="Нийслэлийн 57-р сургуулийн лого" /><span><strong>SMART TEACHER HUB</strong><small>AI NATIVE SCHOOL 2026</small></span></div>
        <div class="story-copy"><span class="story-pill">«${SCHOOL_IDENTITY.motto}»</span><h1>Багшийн ажлыг<br><em>ухаалгаар</em><br>хөнгөвчилье.</h1><p><b>Алсын хараа:</b> ${SCHOOL_IDENTITY.vision}</p></div>
        ${valuesBanner("story")}
        <div class="story-bottom">НИЙСЛЭЛИЙН ЕРӨНХИЙ БОЛОВСРОЛЫН 57 ДУГААР СУРГУУЛЬ</div>
      </section>
      <section class="login-panel"><div class="login-form-wrap">
        <span class="eyebrow">ТАВТАЙ МОРИЛ</span><h2>Системд нэвтрэх</h2><p class="login-subtitle">Өөрийн бүртгэлийн мэдээллийг оруулна уу.</p>
        ${message ? `<p class="form-error">${esc(message)}</p>` : ""}
        <form id="login-form"><label>Нэвтрэх нэр<input name="username" autocomplete="username" autocapitalize="none" autocorrect="off" spellcheck="false" placeholder="Багш: ner@moes.edu.mn" required /></label><label>Нууц үг<span class="password-field"><input name="password" type="password" autocomplete="current-password" placeholder="Нууц үгээ оруулна уу" required /><button type="button" class="password-toggle" data-action="toggle-password">Харах</button></span></label><button class="button button-primary button-wide" type="submit">НЭВТРЭХ ${icon("arrow", 17)}</button></form>
        <p class="login-note">${icon("shield", 13)} Зөвшөөрөгдсөн хэрэглэгчдэд зориулсан хамгаалалттай систем</p>
      </div><footer>Нэвтрэх эрх авах бол сургуулийн системийн администраторт хандана уу.</footer></section>
    </main>`;
  $("[data-action=toggle-password]").addEventListener("click", (event) => {
    const input = $("#login-form [name=password]");
    const hidden = input.type === "password";
    input.type = hidden ? "text" : "password";
    event.currentTarget.textContent = hidden ? "Нуух" : "Харах";
  });
  $("#login-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = $("#login-form button");
    button.disabled = true;
    try {
      const form = new FormData(event.currentTarget);
      const data = await api("/api/login", jsonBody("POST", { username: form.get("username"), password: form.get("password") }));
      state.user = data.user; state.csrf = data.csrf; state.view = "dashboard";
      await refresh();
    } catch (error) { loginView(error.message); }
  });
}

async function refresh() {
  const [docs, stats, users, audit, templates, waste, classNotes, chat, classes] = await Promise.all([
    isDirector() ? Promise.resolve([]) : api("/api/documents"),
    state.user.role === "teacher" ? Promise.resolve(null) : api("/api/stats"),
    state.user.role === "teacher" ? Promise.resolve([]) : api("/api/users"),
    state.user.role === "system_admin" ? api("/api/audit") : Promise.resolve([]),
    api("/api/templates").catch(() => []),
    api("/api/waste").catch(() => []),
    state.user.role === "teacher" ? api("/api/class-notes").catch(() => []) : Promise.resolve([]),
    api("/api/chat/channels").catch(() => null),
    api("/api/classes").catch(() => []),
  ]);
  state.docTypes = await api("/api/document-types").catch(() => []);
  state.docs = docs; state.stats = stats; state.users = users; state.audit = audit; state.templates = templates; state.waste = waste; state.classNotes = classNotes;
  if (chat) { state.chat.channels = chat.channels; state.chat.unread = chat.unread; }
  state.classes = classes;
  state.students = state.user.role === "teacher" && classes[0] ? await api(`/api/classes/${classes[0].id}/students`).catch(() => []) : [];
  try { const session = await api("/api/session"); if (session.authenticated) state.user = session.user; } catch {}
  if (!state.chatBadgeTimer) state.chatBadgeTimer = setInterval(updateChatBadge, 20000);
  render();
}

function render() {
  clearInterval(state.chatTimer); state.chatTimer = null;
  if (!state.user) return loginView();
  const teacher = state.user.role === "teacher";
  const navGroups = [
    ["ҮНДСЭН", [["dashboard", "Ерөнхий тойм", "grid"], ["documents", teacher ? "Миний баримтууд" : "Баримтын сан", "file"], ...(teacher ? [["homeroom", "Даасан анги", "users"]] : [["classes", "Ангиуд", "grid"], ["users", "Багш нар", "users"]]), ["templates", "Загвар файлууд", "book"]]],
    ["ХАМТЫН АЖИЛ", [["chat", "Чат", "chat"], ["assistant", "Ухаалаг туслах", "spark"]]],
    ["НОГООН СУРГУУЛЬ", [["waste", "Хог хаягдлын мэдээ", "leaf"]]],
    ...(state.user.role === "system_admin" ? [["СИСТЕМ", [["audit", "Үйл ажиллагааны бүртгэл", "shield"]]]] : []),
  ];
  const navItems = navGroups.flatMap(([, items]) => items);
  $("#app").innerHTML = `<div class="app-shell">
    <aside class="sidebar"><a class="brand" href="#dashboard" data-view="dashboard"><img class="brand-logo" src="/school-logo.jpg" alt="Нийслэлийн 57-р сургуулийн лого" /><span><b>SMART TEACHER</b><strong>HUB</strong></span></a><div class="school-mini">НИЙСЛЭЛИЙН ЕБС<br><strong>57-Р СУРГУУЛЬ</strong></div>
      ${navGroups.map(([group, items]) => `<div class="nav-label">${group}</div><nav>${items.map(([view, label, symbol]) => `<button class="nav-link ${state.view === view ? "active" : ""}" data-view="${view}">${icon(symbol)}<span>${label}</span>${view === "documents" && !teacher && (state.stats?.statuses?.["Илгээсэн"] || 0) ? `<i class="nav-count">${state.stats.statuses["Илгээсэн"]}</i>` : ""}${view === "chat" ? `<i class="nav-count chat-badge" id="chat-badge" ${state.chat.unread ? "" : "hidden"}>${state.chat.unread}</i>` : ""}</button>`).join("")}</nav>`).join("")}<div class="nav-label">ГАДААД AI</div><div class="ext-ai-row">${EXTERNAL_AI.map((tool) => `<button class="ext-ai-chip" data-external-ai="${tool.key}" title="${tool.name} шинэ цонхонд нээгдэнэ"><span class="external-nav-mark ext-${tool.key}">${tool.name.slice(0, 1)}</span>${tool.name}${icon("arrow", 12)}</button>`).join("")}</div><div class="ext-ai-row ext-system-row">${EXTERNAL_SYSTEMS.map((site) => `<a class="ext-ai-chip ext-system-link" href="${site.url}" target="_blank" rel="noopener noreferrer" title="${site.name} шинэ таб дээр нээгдэнэ"><span class="ext-system-logo"><img src="${site.logo}" alt="" onerror="this.remove()" /><span class="external-nav-mark ext-system-mark">${site.mark}</span></span><span class="ext-system-text">${site.name}</span>${icon("arrow", 12)}</a>`).join("")}</div>
      <div class="sidebar-spacer"></div><button class="sidebar-note sidebar-award" data-action="about" title="Сургуулийн алсын хараа, уриа, эрхэм зорилго"><span class="note-mark">${icon("leaf", 18)}</span><div><strong>«${SCHOOL_IDENTITY.motto}»</strong><small>Сургуулийн тухай ${icon("arrow", 12)}</small></div></button><div class="sidebar-footer"><span class="green-dot"></span><span>АЖЛЫН ОРЧИН</span><span class="sidebar-version">1.0</span></div>
    </aside>
    <main class="workspace"><header class="topbar"><button class="icon-button mobile-menu" title="Цэс" data-action="toggle-sidebar">${icon("menu")}</button><div class="breadcrumb"><span>57-Р СУРГУУЛЬ</span><b>/</b><strong>${navItems.find(([view]) => view === state.view)?.[1] || "Ерөнхий тойм"}</strong></div><div class="topbar-tools"><div class="global-search">${icon("search", 17)}<input id="global-search" placeholder="Баримт хайх..." aria-label="Баримт хайх" /><kbd>⌘ K</kbd></div><div class="notice-wrap"><button class="icon-button notice-button" title="Мэдэгдэл" data-action="toggle-notices">${icon("bell")}<span class="notice-pip"></span></button>${state.noticesOpen ? noticePopover() : ""}</div><div class="topbar-divider"></div><button class="profile" data-action="profile" title="Миний профайл, нүүр зураг">${avatarHtml(state.user)}<span><strong>${esc(state.user.name)}</strong><small>${esc(personTitle(state.user))}</small></span></button><button class="icon-button logout-button" title="Гарах" data-action="logout">${icon("logout", 18)}</button></div></header>
      <div class="page-content">${state.view === "dashboard" && !state.user.avatar_version && !state.avatarHintClosed ? avatarReminder() : ""}${state.view === "dashboard" ? (teacher ? teacherDashboard() : isDirector() ? directorDashboard() : adminDashboard()) : state.view === "documents" ? documentsPage() : state.view === "homeroom" ? homeroomPage() : state.view === "templates" ? templatesPage() : state.view === "waste" ? wastePage() : state.view === "chat" ? chatPage() : state.view === "classes" ? classesPage() : state.view === "assistant" ? assistantPage() : state.view === "users" ? usersPage() : auditPage()}</div>
      <footer class="app-footer"><span>Нийслэлийн Ерөнхий боловсролын 57-р сургууль</span><span>«${SCHOOL_IDENTITY.motto}»</span></footer>
    </main>
  </div>`;
  bindGlobalEvents();
  if (state.view === "chat") initChat();
}

function noticePopover() {
  const pending = state.docs.filter((doc) => ["Засвар шаардлагатай", "Илгээсэн", "Хянаж байгаа"].includes(doc.status)).slice(0, 4);
  const recent = state.docs.filter((doc) => doc.status === "Баталгаажсан").slice(0, 2);
  const notices = [...pending, ...recent];
  return `<div class="notice-popover"><div class="notice-title"><strong>Мэдэгдэл</strong><span>${notices.length} шинэ</span></div>${notices.length ? notices.map((doc) => `<button data-open-doc="${doc.id}" class="notice-item"><span class="notice-dot ${doc.status === "Засвар шаардлагатай" ? "notice-dot-warn" : ""}"></span><span><strong>${esc(doc.title)}</strong><small>${esc(doc.status)} · ${shortDate(doc.updated_at)}</small></span></button>`).join("") : `<p class="empty-inline">Одоогоор шинэ мэдэгдэл алга.</p>`}<button class="notice-all" data-view="documents">Бүх баримт харах ${icon("arrow", 14)}</button></div>`;
}

function statCard(label, value, helper, symbol, tone = "green") {
  return `<article class="stat-card"><div class="stat-top"><span>${label}</span><span class="stat-icon tone-${tone}">${icon(symbol, 18)}</span></div><strong class="stat-value">${value}</strong><div class="stat-helper">${helper}</div></article>`;
}

function teacherDashboard() {
  const docs = state.docs;
  const approved = docs.filter((doc) => doc.status === "Баталгаажсан").length;
  const attention = docs.filter((doc) => doc.status === "Засвар шаардлагатай");
  const inReview = docs.filter((doc) => ["Илгээсэн", "Хянаж байгаа"].includes(doc.status));
  const total = docs.length;
  const progress = total ? Math.round(approved / total * 100) : 0;
  const plans = docs.filter((doc) => doc.document_type.includes("төлөвлөгөө")).length;
  const reports = docs.filter((doc) => doc.document_type.includes("тайлан") || doc.document_type.includes("Тайлан")).length;
  const due = docs.filter((doc) => doc.status !== "Баталгаажсан" && doc.deadline).sort((a, b) => a.deadline.localeCompare(b.deadline)).slice(0, 3);
  const recent = [...docs].sort((a, b) => b.updated_at.localeCompare(a.updated_at)).slice(0, 4);
  return `<section class="welcome-row"><div><span class="eyebrow">${new Intl.DateTimeFormat("mn-MN", { weekday: "long", day: "numeric", month: "long" }).format(new Date()).toLocaleUpperCase("mn-MN")}</span><h1>Сайн байна уу, ${esc(state.user.name.split(" ").at(-1))} багш</h1>${valuesPills()}</div><div class="welcome-actions"><button class="button button-quiet" data-action="open-ai">${icon("spark", 17)} AI туслахаар боловсруулах</button><button class="button button-outline" data-action="upload-plan">${icon("paper", 17)} Төлөвлөгөө файлаар оруулах</button><button class="button button-primary" data-action="new-doc">${icon("plus", 18)} Шинэ баримт үүсгэх</button></div></section>${identityStrip()}
  <section class="teacher-overview"><div class="overview-main"><div class="section-heading"><div><span class="eyebrow">2026 ОНЫ 10 САР</span><h2>Энэ сарын ажлын тойм</h2></div><button class="text-button" data-view="documents">Бүгдийг харах ${icon("arrow", 15)}</button></div><div class="mini-stats"><div class="mini-stat"><span class="mini-symbol mini-emerald">${icon("book", 17)}</span><span><small>Миний төлөвлөгөө</small><strong>${plans} <em>баримт</em></strong></span></div><div class="mini-stat"><span class="mini-symbol mini-gold">${icon("file", 17)}</span><span><small>Миний тайлан</small><strong>${reports} <em>баримт</em></strong></span></div><div class="mini-stat"><span class="mini-symbol mini-sky">${icon("clock", 17)}</span><span><small>Хянагдаж буй</small><strong>${inReview.length} <em>баримт</em></strong></span></div></div><div class="progress-head"><span>Ажлын гүйцэтгэлийн хувь</span><strong>${progress}%</strong></div><div class="progress-track"><span style="width:${progress}%"></span></div><div class="progress-caption"><span>${approved} баримт баталгаажсан</span><span>Нийт ${total} баримт</span></div></div><aside class="overview-side"><div class="completion-ring" style="--progress:${progress * 3.6}deg"><div><strong>${progress}<small>%</small></strong><span>ГҮЙЦЭТГЭЛ</span></div></div><p>Бичиг цаасны ажил тань нэг дор цэгцэрч байна.</p><button class="round-arrow" data-view="documents" title="Баримтууд харах">${icon("arrow", 17)}</button></aside></section>
  <section class="dashboard-grid"><div class="panel deadlines-panel"><div class="panel-heading"><div><span class="eyebrow">ТОВЛОСОН АЖИЛ</span><h3>Хугацаа дөхсөн ажил</h3></div><span class="panel-counter">${due.length.toString().padStart(2, "0")}</span></div>${due.length ? `<div class="deadline-list">${due.map((doc) => `<button class="deadline-row" data-open-doc="${doc.id}"><span class="deadline-date"><strong>${new Date(`${doc.deadline}T00:00:00`).getDate()}</strong><small>${new Intl.DateTimeFormat("mn-MN", { month: "short" }).format(new Date(`${doc.deadline}T00:00:00`))}</small></span><span class="deadline-info"><strong>${esc(doc.title)}</strong><small>${esc(doc.document_type)} · ${esc(doc.class_name || doc.reporting_period)}</small></span>${statusBadge(doc.status)}</button>`).join("")}</div>` : `<div class="empty-state compact"><span>${icon("check", 22)}</span><p>Ойрын хугацаатай ажил алга.</p></div>`}<button class="panel-link" data-view="documents">Хугацааны жагсаалт харах ${icon("arrow", 14)}</button></div>
  <div class="panel attention-panel"><div class="panel-heading"><div><span class="eyebrow">АНХААРАЛ ХАНДУУЛАХ</span><h3>Засвар шаардлагатай баримт</h3></div><span class="attention-count">${attention.length}</span></div>${attention.length ? attention.slice(0, 2).map((doc) => `<button class="attention-item" data-open-doc="${doc.id}"><span class="attention-mark">${icon("alert", 17)}</span><span><strong>${esc(doc.title)}</strong><small>${esc(doc.feedback || "Удирдлагын тайлбарыг харж, засварлана уу.")}</small></span>${icon("arrow", 15)}</button>`).join("") : `<div class="clear-state"><span class="clear-icon">${icon("check", 20)}</span><span><strong>Одоогоор засварлах баримт алга</strong><small>Удирдлагын санал энд харагдана.</small></span></div>`}<div class="approval-summary"><span class="approval-check">${icon("check", 15)}</span><span><strong>${approved}</strong> баталгаажсан баримт</span><button data-view="documents" title="Баталгаажсан баримтууд харах">${icon("arrow", 14)}</button></div></div></section>
  <section class="panel recent-panel"><div class="panel-heading"><div><span class="eyebrow">СҮҮЛИЙН ҮЕИЙН МЭДЭЭЛЭЛ</span><h3>Миний баримтууд</h3></div><button class="text-button" data-view="documents">Бүх баримт ${icon("arrow", 15)}</button></div>${recent.length ? `<div class="table-wrap"><table class="data-table"><thead><tr><th>БАРИМТЫН НЭР</th><th>ТӨРӨЛ</th><th>ХУГАЦАА</th><th>ТӨЛӨВ</th><th></th></tr></thead><tbody>${recent.map((doc) => `<tr><td><button class="table-title" data-open-doc="${doc.id}">${esc(doc.title)}</button>${doc.fictional ? `<small class="fictional-mark">ДЕМО МЭДЭЭЛЭЛ</small>` : ""}</td><td>${esc(doc.document_type)}</td><td>${fmtDate(doc.deadline)}</td><td>${statusBadge(doc.status)}</td><td><button class="icon-button row-open" data-open-doc="${doc.id}" title="Баримт нээх">${icon("arrow", 15)}</button></td></tr>`).join("")}</tbody></table></div>` : `<div class="empty-state"><span>${icon("file", 24)}</span><strong>Баримт хараахан алга</strong><p>Шинэ баримт үүсгэн ажлаа эхлүүлээрэй.</p></div>`}</section>`;
}

function directorDashboard() {
  const stats = state.stats || { teachers: 0, total: 0, statuses: {}, overdue: 0 };
  const approved = stats.statuses["Баталгаажсан"] || 0;
  const pending = (stats.statuses["Илгээсэн"] || 0) + (stats.statuses["Хянаж байгаа"] || 0);
  const completion = stats.total ? Math.round(approved / stats.total * 100) : 0;
  const students = state.classes.reduce((sum, item) => sum + item.students, 0);
  const boys = state.classes.reduce((sum, item) => sum + item.boys, 0);
  const month = new Date().toISOString().slice(0, 7);
  const today = new Date().toISOString().slice(0, 10);
  const wasteRows = state.waste.filter((row) => row.report_date.startsWith(month));
  const waste = wasteSummary(wasteRows);
  const progress = new Map((stats.teacher_progress || []).map((item) => [item.teacher_id, item]));
  const teachers = state.users.filter((user) => user.role === "teacher").map((teacher) => {
    const item = progress.get(teacher.id) || { total: 0, done: 0, waiting: 0, late: 0 };
    return { teacher, total: item.total, done: item.done, percent: item.total ? Math.round(item.done / item.total * 100) : 0, waiting: item.waiting, late: item.late };
  }).sort((a, b) => b.percent - a.percent || b.total - a.total);
  const wasteByClass = new Map();
  wasteRows.forEach((row) => wasteByClass.set(row.class_name, (wasteByClass.get(row.class_name) || 0) + wasteTotal(row)));
  const topClasses = [...wasteByClass.entries()].sort((a, b) => b[1] - a[1]).slice(0, 3);
  return `<section class="admin-heading"><div><span class="eyebrow">ЗАХИРЛЫН САМБАР · ${month.replace("-", ".")}</span><h1>Сургуулийн нэгдсэн тойм</h1>${valuesPills()}</div><div class="admin-actions"><span class="readonly-badge">${icon("shield", 14)} Зөвхөн харах эрх</span><button class="button button-quiet" data-action="export">${icon("download", 16)} Тайлан татах</button><button class="button button-primary" data-view="documents">${icon("file", 16)} Баримтын сан</button></div></section>${identityStrip()}
  <section class="stat-grid">${statCard("Багш", stats.teachers, `${state.classes.filter((item) => item.teacher_id).length} нь анги даасан`, "users", "green")}${statCard("Бүртгэлтэй сурагч", students, `${state.classes.length} анги · эрэгтэй ${boys} · эмэгтэй ${students - boys}`, "grid", "sky")}${statCard("Баримтын гүйцэтгэл", `${completion}%`, `${approved}/${stats.total} батлагдсан · ${pending} хянагдаж буй`, "check", "gold")}${statCard("Ангилсан хуванцар · энэ сар", kg(waste.total), `${wasteRows.length} бүртгэл · ${wasteByClass.size} анги`, "leaf", "coral")}</section>
  <div class="director-grid"><section class="panel director-panel"><div class="panel-heading"><div><span class="eyebrow">БАГШ НАРЫН ГҮЙЦЭТГЭЛ</span><h3>Баримтын явц багш бүрээр</h3></div><button class="text-button" data-view="users">Багш нар ${icon("arrow", 15)}</button></div>${teachers.length ? `<ul class="teacher-progress">${teachers.map((item) => `<li>${avatarHtml(item.teacher, "avatar avatar-small")}<span class="tp-name"><strong>${esc(item.teacher.name)}</strong><small>${esc(personTitle(item.teacher))}${item.teacher.homeroom_class ? ` · ${esc(item.teacher.homeroom_class)} анги` : ""}</small></span><span class="tp-bar"><span style="width:${item.percent}%"></span></span><strong class="tp-percent">${item.percent}%</strong><span class="tp-meta">${item.done}/${item.total} батлагдсан${item.waiting ? ` · <b class="tp-wait">${item.waiting} хүлээгдэж буй</b>` : ""}${item.late ? ` · <b class="tp-late">${item.late} хоцорсон</b>` : ""}</span></li>`).join("")}</ul>` : `<div class="empty-state compact"><p>Бүртгэлтэй багш алга.</p></div>`}</section>
  <div class="director-side"><section class="panel director-panel"><div class="panel-heading"><div><span class="eyebrow">АНГИУД</span><h3>Анги, сурагчийн бүрэлдэхүүн</h3></div><button class="text-button" data-view="classes">Бүгд ${icon("arrow", 15)}</button></div>${state.classes.length ? `<ul class="class-mini">${state.classes.map((item) => `<li><span class="class-chip">${esc(item.name)}</span><span><strong>${esc(item.teacher_name || "Багш оноогоогүй")}</strong><small>эрэгтэй ${item.boys} · эмэгтэй ${item.girls}</small></span><b>${item.students}</b></li>`).join("")}</ul>` : `<div class="empty-state compact"><p>Анги бүртгэгдээгүй.</p></div>`}</section>
  <section class="panel director-panel"><div class="panel-heading"><div><span class="eyebrow">НОГООН СУРГУУЛЬ · ${month.replace("-", ".")}</span><h3>Ангилсан хуванцар</h3></div><button class="text-button" data-view="waste">Дэлгэрэнгүй ${icon("arrow", 15)}</button></div><div class="director-waste">${wasteDonut(waste)}<div>${topClasses.length ? `<ol class="top-classes">${topClasses.map(([name, total], index) => `<li><span class="rank-no rank-${index + 1}">${index + 1}</span><strong>${esc(name)}</strong><span>${kg(total)}</span></li>`).join("")}</ol>` : `<p class="info-empty">Энэ сард бүртгэл алга.</p>`}</div></div></section></div></div>`;
}

function adminDashboard() {
  const stats = state.stats || { teachers: 0, total: 0, statuses: {}, overdue: 0, by_type: [] };
  const st = stats.statuses;
  const approved = st["Баталгаажсан"] || 0;
  const completion = stats.total ? Math.round(approved / stats.total * 100) : 0;
  const queue = state.docs.filter((doc) => ["Илгээсэн", "Хянаж байгаа"].includes(doc.status) && canReviewDoc(doc)).sort((a, b) => (a.deadline || "9999").localeCompare(b.deadline || "9999"));
  const students = state.classes.reduce((sum, item) => sum + item.students, 0);
  return `<section class="admin-heading"><div><span class="eyebrow">СУРГУУЛИЙН АЖЛЫН ТОЙМ · ${new Date().toISOString().slice(0, 7).replace("-", ".")}</span><h1>Сургалтын удирдлагын тойм${myLevel() ? ` · ${myLevelLabel()}` : ""}</h1>${valuesPills()}</div><div class="admin-actions"><button class="button button-quiet" data-action="export">${icon("download", 16)} Тайлан татах</button><button class="button button-primary" data-action="assign">${icon("plus", 18)} Үүрэгт баримт үүсгэх</button></div></section>
  ${identityStrip()}<section class="stat-grid">${statCard("Багш", stats.teachers, `${state.classes.length} анги · ${students} сурагч`, "users", "green")}${statCard("Гүйцэтгэл", `${completion}%`, `${approved} / ${stats.total} баримт батлагдсан`, "check", "sky")}${statCard("Хянах дараалал", queue.length, myLevel() ? `${myLevelRange()} · таны шийдвэр хүлээж буй` : "Таны шийдвэр хүлээж буй", "clock", "gold")}${statCard("Хугацаа хэтэрсэн", stats.overdue, "Баталгаажаагүй баримт", "alert", "coral")}</section>
  <div class="admin-grid"><section class="panel queue-panel"><div class="panel-heading"><div><span class="eyebrow">ХЯНАХ ДАРААЛАЛ</span><h3>Шийдвэр хүлээж буй баримтууд</h3></div><button class="text-button" data-view="documents">Баримтын сан ${icon("arrow", 15)}</button></div>${queue.length ? `<ul class="queue-list">${queue.slice(0, 6).map((doc) => `<li><span class="teacher-cell">${avatarHtml({ id: doc.teacher_id, name: doc.teacher_name, avatar_version: userById(doc.teacher_id)?.avatar_version }, "avatar avatar-small")}<span><strong>${esc(doc.teacher_name)}</strong><small>${esc(personTitle(userById(doc.teacher_id)) || "Багш")}</small></span></span><span class="queue-doc"><button class="table-title" data-open-doc="${doc.id}">${esc(doc.title)}</button><small>${esc(doc.document_type)} · ${fmtDate(doc.deadline)}</small></span>${statusBadge(doc.status)}<button class="button button-outline button-small" data-review-doc="${doc.id}">Хянах ${icon("arrow", 13)}</button></li>`).join("")}</ul>` : `<div class="empty-state compact"><span>${icon("check", 22)}</span><p>Хянах баримт одоогоор алга. Сайн байна!</p></div>`}</section>
  <section class="panel types-panel"><div class="panel-heading"><div><span class="eyebrow">БАРИМТЫН ТӨРЛӨӨР</span><h3>Батлагдсан хувь</h3></div></div>${stats.by_type.length ? `<div class="type-bars">${stats.by_type.map((item) => { const percent = item.total ? Math.round(item.approved / item.total * 100) : 0; return `<div class="type-row"><div><span>${esc(item.document_type)}</span><strong>${percent}%</strong></div><div class="bar-track"><span style="width:${percent}%"></span></div></div>`; }).join("")}</div>` : `<div class="empty-state compact"><p>Бүртгэлтэй баримт алга.</p></div>`}</section></div>`;
}

function filteredDocs() {
  const scopeMine = myLevel() && state.levelScope !== "all";
  return state.docs.filter((doc) => (!scopeMine || canReviewDoc(doc)) && (!state.search || `${doc.title} ${doc.document_type} ${doc.teacher_name} ${doc.class_name} ${doc.department}`.toLocaleLowerCase("mn").includes(state.search.toLocaleLowerCase("mn"))) && (!state.statusFilter || doc.status === state.statusFilter) && (!state.typeFilter || doc.document_type === state.typeFilter));
}

function directorDocumentsPage() {
  const stats = state.stats || { total: 0, statuses: {}, overdue: 0, by_type: [], departments: [], monthly: [] };
  const count = (status) => stats.statuses[status] || 0;
  const approved = count("Баталгаажсан");
  const reviewing = count("Илгээсэн") + count("Хянаж байгаа");
  const percent = (part) => stats.total ? Math.round(part / stats.total * 100) : 0;
  const statusRows = STATUSES.map((status) => [status, stats.total, count(status)]);
  const typeRows = [...stats.by_type].sort((a, b) => b.total - a.total).map((row) => [row.document_type, row.total, row.approved]);
  const deptRows = [...stats.departments].sort((a, b) => b.total - a.total).map((row) => [row.department || "Тодорхойгүй", row.total, row.approved]);
  const monthly = stats.monthly.length ? `<ul class="class-mini">${stats.monthly.map((row) => `<li><span class="class-chip">${esc(row.month.replace("-", "."))}</span><span><strong>Илгээсэн баримт</strong><small>тухайн сард</small></span><b>${row.count}</b></li>`).join("")}</ul>` : `<div class="empty-state compact"><p>Илгээсэн баримт хараахан алга.</p></div>`;
  const panel = (eyebrow, heading, body) => `<section class="panel director-panel"><div class="panel-heading"><div><span class="eyebrow">${eyebrow}</span><h3>${heading}</h3></div></div>${body}</section>`;
  const bars = (rows) => rows.length ? infoCounts(rows) : `<div class="empty-state compact"><p>Баримт бүртгэгдээгүй.</p></div>`;
  return `<section class="page-heading"><div><span class="eyebrow">НЭГДСЭН БАРИМТЫН САН · ЕРӨНХИЙ ТОЙМ</span><h1>Баримтын сан</h1><p>Сургуулийн хэмжээнд баримт бичгийн гүйцэтгэлийг нэгдсэн тоогоор харуулна. Баримт тус бүрийг сургалтын менежер хянана.</p></div><div class="heading-actions"><span class="readonly-badge">${icon("shield", 14)} Зөвхөн нэгдсэн тойм</span></div></section>
  <section class="stat-grid">${statCard("Нийт баримт", stats.total, `${stats.teachers || 0} багш`, "file", "green")}${statCard("Баталгаажсан", approved, `${percent(approved)}% нь батлагдсан`, "check", "sky")}${statCard("Хянагдаж буй", reviewing, "Илгээсэн, хянаж байгаа", "clock", "gold")}${statCard("Хугацаа хэтэрсэн", stats.overdue, "Батлагдаагүй, хугацаа өнгөрсөн", "alert", "coral")}</section>
  <div class="director-grid">${panel("ТӨРЛӨӨР", "Баримтын төрөл тус бүрийн гүйцэтгэл", bars(typeRows))}<div class="director-side">${panel("ТӨЛӨВӨӨР", "Баримтын явц", bars(statusRows))}${panel("ТЭНХИМЭЭР", "Тэнхимийн гүйцэтгэл", bars(deptRows))}${panel("САР БҮРЭЭР", "Ирсэн баримт", monthly)}</div></div>
  <div class="repository-footnote">${icon("shield", 15)} Тоо баримт системд бүртгэгдсэн мөрүүдээс тооцоологдоно. Мөр бүрт баталгаажсан / нийт тоог харуулав.</div>`;
}

function documentsPage() {
  if (isDirector()) return directorDocumentsPage();
  const isTeacher = state.user.role === "teacher";
  const results = filteredDocs();
  return `<section class="page-heading"><div><span class="eyebrow">НЭГДСЭН БАРИМТЫН САН</span><h1>${isTeacher ? "Миний баримтууд" : "Баримтын сан"}</h1><p>${isTeacher ? "Төлөвлөгөө, тайлангаа нэг дор хөтөлж, явцыг хянаарай." : "Багш нарын ирүүлсэн баримтыг шүүж, хянаж, баталгаажуулна."}</p></div><div class="heading-actions">${!isTeacher ? `<button class="button button-quiet" data-action="export">${icon("download", 16)} CSV татах</button><button class="button button-outline" data-action="zip-filtered">${icon("download", 16)} Шүүсэн бүгдийг татах (ZIP)</button><button class="button button-primary" data-action="zip-selected" id="zip-selected">${icon("download", 16)} Сонгосныг татах <span id="selected-count" class="count-pill">${state.selected.size}</span></button>` : ""}${isTeacher ? `<button class="button button-outline" data-action="upload-plan">${icon("paper", 17)} Төлөвлөгөө файлаар оруулах</button><button class="button button-primary" data-action="new-doc">${icon("plus", 18)} Шинэ баримт үүсгэх</button>` : canManage() ? `<button class="button button-primary" data-action="assign">${icon("plus", 18)} Үүрэгт баримт үүсгэх</button>` : ""}</div></section>
  ${isTeacher ? `<nav class="doc-tabs" aria-label="Баримтын хэсэг"><button class="doc-tab ${state.docTab === "all" ? "active" : ""}" data-doc-tab="all">${icon("file", 16)} Бүх баримт <span>${state.docs.length}</span></button><button class="doc-tab ${state.docTab === "class" ? "active" : ""}" data-doc-tab="class">${icon("users", 16)} Даасан анги${state.user.homeroom_class ? ` · ${esc(state.user.homeroom_class)}` : ""} <span>${state.classNotes.length}</span></button></nav>` : ""}
  ${isTeacher && state.docTab === "class" ? homeroomSection() : `<section class="panel repository-panel"><div class="repository-toolbar"><div class="repository-title"><strong>${results.length} баримт</strong><span>${isTeacher ? "Таны хувийн баримтын сан" : "Сургуулийн баримтын бүртгэл"}</span></div><div class="filter-set"><label class="filter-search">${icon("search", 16)}<input id="doc-search" placeholder="Нэр, багш, ангиар хайх" value="${esc(state.search)}" /></label><select id="status-filter" aria-label="Төлөвөөр шүүх"><option value="">Бүх төлөв</option>${STATUSES.map((status) => `<option ${state.statusFilter === status ? "selected" : ""}>${status}</option>`).join("")}</select>${myLevel() ? `<select id="level-scope" aria-label="Түвшингээр шүүх"><option value="mine" ${state.levelScope !== "all" ? "selected" : ""}>${myLevelLabel()} (${myLevelRange()})</option><option value="all" ${state.levelScope === "all" ? "selected" : ""}>Бүх түвшин</option></select>` : ""}<select id="type-filter" aria-label="Төрлөөр шүүх"><option value="">Бүх төрөл</option>${allTypes().map((type) => `<option ${state.typeFilter === type ? "selected" : ""}>${type}</option>`).join("")}</select></div></div><div id="doc-results">${documentTable(results, isTeacher)}</div></section>`}
  <div class="repository-footnote">${icon("shield", 15)} ${isTeacher ? "Таны ноорог болон баримтыг зөвхөн та, эрх бүхий удирдлага харах боломжтой." : "Харагдаж буй тоо баримт нь системд бүртгэгдсэн мөрүүдээс тооцоологдоно."}</div>`;
}

const docNoteButton = (doc, cls = "doc-note-desktop") => `<button type="button" class="doc-note-button ${cls}" data-doc-notes="${doc.id}" title="Тэмдэглэл, зураг хөтлөх">${icon("image", 14)} Тэмдэглэл<span class="doc-note-count" ${doc.note_count ? "" : "hidden"}>${doc.note_count || 0}</span></button>`;

function documentTable(docs, isTeacher) {
  if (!docs.length) return `<div class="empty-state"><span>${icon("file", 25)}</span><strong>Тохирох баримт алга</strong><p>Хайлт эсвэл шүүлтүүрээ өөрчлөөд үзнэ үү.</p></div>`;
  return `<div class="table-wrap"><table class="data-table repository-table"><thead><tr>${isTeacher ? "" : `<th class="select-cell"><input type="checkbox" data-select-all aria-label="Бүгдийг сонгох" ${docs.every((doc) => state.selected.has(doc.id)) ? "checked" : ""} /></th><th>БАГШ</th>`}<th>БАРИМТЫН НЭР</th><th>ТӨРӨЛ</th><th>АНГИ / ХУГАЦАА</th><th>ЭЦСИЙН ХУГАЦАА</th><th>ТӨЛӨВ</th><th></th></tr></thead><tbody>${docs.map((doc) => `<tr>${isTeacher ? "" : `<td class="select-cell"><input type="checkbox" data-select-doc="${doc.id}" aria-label="Сонгох" ${state.selected.has(doc.id) ? "checked" : ""} /></td><td><span class="teacher-cell">${avatarHtml({ id: doc.teacher_id, name: doc.teacher_name, avatar_version: userById(doc.teacher_id)?.avatar_version }, "avatar avatar-small")}<strong>${esc(doc.teacher_name)}</strong></span></td>`}<td><button class="table-title" data-open-doc="${doc.id}">${esc(doc.title)}</button>${doc.fictional ? `<small class="fictional-mark">ДЕМО МЭДЭЭЛЭЛ</small>` : ""}${isTeacher ? docNoteButton(doc, "doc-note-mobile") : ""}</td><td>${esc(doc.document_type)}</td><td>${esc(doc.class_name || doc.reporting_period || "—")}${isTeacher ? "" : levelTag(doc.level)}</td><td>${fmtDate(doc.deadline)}</td><td>${statusBadge(doc.status)}${!isTeacher && doc.attachments?.length ? `<small class="attach-count">${icon("paper", 12)} ${doc.attachments.length} файл</small>` : ""}</td><td class="row-actions">${isTeacher ? `${docNoteButton(doc)}` : `<a class="icon-button" href="/api/documents/${doc.id}/export/docx" title="DOCX татах">${icon("file", 15)}</a><a class="icon-button" href="/api/documents/export/zip?ids=${doc.id}" title="Баримт, хавсралтыг ZIP-ээр татах">${icon("download", 15)}</a>`}<button class="icon-button row-open" data-${isTeacher ? "open" : "review"}-doc="${doc.id}" title="${isTeacher ? "Нээх" : "Хянах"}">${icon("arrow", 15)}</button></td></tr>`).join("")}</tbody></table></div>`;
}

const fmtSize = (bytes) => bytes >= 1048576 ? `${(bytes / 1048576).toFixed(1)} МБ` : `${Math.max(1, Math.round(bytes / 1024))} КБ`;
const fileBadge = (name) => (name.split(".").pop() || "файл").slice(0, 4).toUpperCase();

function templateCards(templates, canManage) {
  if (!templates.length) return `<div class="empty-state"><span>${icon("book", 24)}</span><strong>Загвар файл хараахан алга</strong><p>${canManage ? "Дээрх хэсгээс багш нарт өгөх загвар файлаа байршуулна уу." : "Удирдлага загвар байршуулмагц энд харагдана."}</p></div>`;
  return `<div class="template-grid">${templates.map((item) => `<article class="template-card"><span class="template-badge badge-${fileBadge(item.filename).toLowerCase()}">${esc(fileBadge(item.filename))}</span><div class="template-body"><strong>${esc(item.title)}</strong>${item.document_type ? `<span class="template-type">${esc(item.document_type)}</span>` : ""}${item.description ? `<p>${esc(item.description)}</p>` : ""}<small>${esc(item.filename)} · ${fmtSize(item.size)} · ${shortDate(item.created_at)} · ${esc(item.uploaded_by_name)}</small></div><div class="template-actions"><a class="button button-primary button-small" href="/api/templates/${item.id}">${icon("download", 14)} Татах</a>${canManage ? `<button type="button" class="button button-quiet button-small" data-delete-template="${item.id}">Устгах</button>` : ""}</div></article>`).join("")}</div>`;
}

function docTypesPanel() {
  const types = customTypes();
  const list = types.length ? `<ul class="type-list">${types.map((item) => `<li><span class="type-chip type-${item.category}">${CATEGORY_LABELS[item.category] || "Бусад"}</span><span class="type-info"><strong>${esc(item.name)}</strong><small>${item.guide ? `${esc(item.guide)} · ` : ""}${item.templates} загвар · ${item.documents} баримт · ${esc(item.created_by_name)}</small></span>${item.documents ? "" : `<button class="icon-button" title="Устгах" data-delete-type="${item.id}" data-type-name="${esc(item.name)}">${icon("close", 14)}</button>`}</li>`).join("")}</ul>` : `<p class="info-empty">Нэмэлт төрөл хараахан алга. Үндсэн ${BUILTIN_TYPES.length} төрөл системд бий.</p>`;
  return `<section class="panel type-manager"><div class="panel-heading"><div><span class="eyebrow">БАРИМТЫН ТӨРӨЛ</span><h3>Шинэ баримтын төрөл нэмэх</h3></div></div><form id="type-form" class="template-form"><label class="field-label">Төрлийн нэр<input name="name" required minlength="3" maxlength="120" placeholder="Жишээ: Олимпиадын бэлтгэлийн төлөвлөгөө" /></label><label class="field-label">Ангилал<select name="category">${Object.entries(CATEGORY_LABELS).map(([key, label]) => `<option value="${key}">${label}</option>`).join("")}</select></label><label class="field-label template-desc">Баримтад байх хэсгүүд (заавал биш)<input name="guide" maxlength="400" placeholder="Жишээ: Зорилго · Сэдэв, хуваарь · Оролцогчид · Хүлээгдэж буй үр дүн" /></label><label class="plan-drop"><input name="file" type="file" />${icon("paper", 22)}<strong id="type-file-name">Загвар файл хавсаргах (заавал биш)</strong><small>Word, Excel, PDF гэх мэт · 4 МБ хүртэл</small></label><button class="button button-primary" type="submit">${icon("plus", 16)} Төрөл нэмэх</button></form><div class="panel-heading type-list-heading"><div><span class="eyebrow">НЭМЭЛТ ТӨРЛҮҮД · ${types.length}</span></div></div>${list}</section>`;
}

async function submitDocType(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const values = Object.fromEntries(new FormData(form).entries());
  const file = form.elements.file.files[0];
  if (file && file.size > 4 * 1024 * 1024) { toast("Загвар файл 4 МБ-аас ихгүй байна.", "error"); return; }
  const button = form.querySelector('[type="submit"]');
  button.disabled = true;
  try {
    const payload = { name: values.name, category: values.category, guide: values.guide };
    if (file) Object.assign(payload, { filename: file.name, data: await new Promise((resolve, reject) => { const reader = new FileReader(); reader.onload = () => resolve(reader.result.split(",")[1]); reader.onerror = reject; reader.readAsDataURL(file); }) });
    await api("/api/document-types", jsonBody("POST", payload));
    toast(file ? `«${values.name}» төрөл загвартайгаа нэмэгдлээ.` : `«${values.name}» төрөл нэмэгдлээ.`);
    await refresh();
  } catch (error) { toast(error.message, "error"); }
  finally { button.disabled = false; }
}

function templatesPage() {
  const manage = canManage();
  const upload = manage ? `<section class="panel template-upload"><div class="panel-heading"><div><span class="eyebrow">ШИНЭ ЗАГВАР</span><h3>Багш нарт загвар файл өгөх</h3></div></div><form id="template-form" class="template-form"><label class="field-label">Загварын нэр<input name="title" required maxlength="180" value="Багшийн үйл ажиллагааны төлөвлөгөөний загвар" /></label><label class="field-label">Баримтын төрөл<select name="document_type">${allTypes().map((type) => `<option>${type}</option>`).join("")}</select></label><label class="field-label template-desc">Тайлбар (заавал биш)<input name="description" maxlength="400" placeholder="Жишээ: 2026–2027 оны хичээлийн жилд мөрдөнө. Бүх хэсгийг бөглөнө." /></label><label class="plan-drop"><input name="file" type="file" required />${icon("paper", 22)}<strong id="template-file-name">Загвар файл сонгох</strong><small>Word, Excel, PDF гэх мэт · 4 МБ хүртэл</small></label><button class="button button-primary" type="submit">${icon("plus", 16)} Загвар байршуулах</button></form></section>` : "";
  const typesPanel = manage ? docTypesPanel() : "";
  return `<section class="page-heading"><div><span class="eyebrow">УДИРДЛАГААС ӨГСӨН</span><h1>Загвар файлууд</h1><p>${manage ? "Багш нарт мөрдөх загвар файлаа байршуулж, шинэчилнэ." : "Удирдлагаас өгсөн загварыг татаж, бөглөөд «Төлөвлөгөө файлаар оруулах» хэсгээр илгээнэ."}</p></div>${manage || isDirector() ? "" : `<div class="heading-actions"><button class="button button-primary" data-action="upload-plan">${icon("paper", 17)} Төлөвлөгөө файлаар оруулах</button></div>`}</section>${typesPanel}${upload}<section class="panel templates-list"><div class="panel-heading"><div><span class="eyebrow">НИЙТ ${state.templates.length} ЗАГВАР</span><h3>Татаж авах загварууд</h3></div></div>${templateCards(state.templates, manage)}</section>`;
}

async function submitTemplate(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const values = Object.fromEntries(new FormData(form).entries());
  const file = form.elements.file.files[0];
  if (!file) { toast("Загвар файлаа сонгоно уу.", "error"); return; }
  if (file.size > 4 * 1024 * 1024) { toast("Загвар файл 4 МБ-аас ихгүй байна.", "error"); return; }
  const button = form.querySelector('[type="submit"]');
  button.disabled = true;
  try {
    const data = await new Promise((resolve, reject) => { const reader = new FileReader(); reader.onload = () => resolve(reader.result.split(",")[1]); reader.onerror = reject; reader.readAsDataURL(file); });
    await api("/api/templates", jsonBody("POST", { title: values.title, document_type: values.document_type, description: values.description, filename: file.name, media_type: file.type || "application/octet-stream", data }));
    toast("Загвар байршлаа. Багш нар татаж авах боломжтой боллоо.");
    await refresh();
  } catch (error) { toast(error.message, "error"); }
  finally { button.disabled = false; }
}

const WASTE_KINDS = [
  ["plastic", "Хуванцар", "#e0a516"],
];
const kg = (value) => `${Number(value || 0).toLocaleString("mn-MN", { maximumFractionDigits: 1 })} кг`;
const wasteTotal = (row) => WASTE_KINDS.reduce((sum, [key]) => sum + Number(row[key] || 0), 0);

function wasteSummary(rows) {
  const totals = Object.fromEntries(WASTE_KINDS.map(([key]) => [key, rows.reduce((sum, row) => sum + Number(row[key] || 0), 0)]));
  const total = Object.values(totals).reduce((a, b) => a + b, 0);
  return { totals, total };
}

function wasteDonut(summary) {
  let start = 0;
  const stops = summary.total ? WASTE_KINDS.map(([key, , color]) => { const end = start + summary.totals[key] / summary.total * 100; const part = `${color} ${start}% ${end}%`; start = end; return part; }).join(", ") : "#e5ebf4 0% 100%";
  return `<div class="waste-donut" style="background: conic-gradient(${stops})"><div><strong>${Number(summary.total).toLocaleString("mn-MN", { maximumFractionDigits: 1 })}</strong><small>кг хуванцар</small></div></div>`;
}

function wasteBreakdown(summary) {
  return `<ul class="waste-legend">${WASTE_KINDS.map(([key, label, color]) => { const percent = summary.total ? Math.round(summary.totals[key] / summary.total * 100) : 0; return `<li><span class="waste-dot" style="background:${color}"></span><span>${label}</span><strong>${kg(summary.totals[key])}</strong><small>${percent}%</small></li>`; }).join("")}</ul>`;
}

function wasteTable(rows, isTeacher) {
  if (!rows.length) return `<div class="empty-state"><span>${icon("leaf", 24)}</span><strong>Энэ сард бүртгэл алга</strong><p>${isTeacher ? "Дээрх маягтаар ангийнхаа ангилсан хуванцарыг бүртгэнэ үү." : "Анги даасан багш нар бүртгэл оруулмагц энд харагдана."}</p></div>`;
  return `<div class="table-wrap"><table class="data-table waste-table"><thead><tr><th>ОГНОО</th><th>АНГИ</th>${isTeacher ? "" : "<th>БАГШ</th>"}${WASTE_KINDS.map(([, label, color]) => `<th><span class="waste-dot" style="background:${color}"></span>${label.toUpperCase()}</th>`).join("")}<th>ТЭМДЭГЛЭЛ</th><th></th></tr></thead><tbody>${rows.map((row) => `<tr><td>${fmtDate(row.report_date)}</td><td><strong>${esc(row.class_name)}</strong></td>${isTeacher ? "" : `<td>${esc(row.teacher_name)}</td>`}${WASTE_KINDS.map(([key]) => `<td>${Number(row[key]) ? Number(row[key]).toLocaleString("mn-MN") : "—"}</td>`).join("")}<td class="waste-note">${esc(row.note || "—")}</td><td>${isDirector() ? "" : `<button class="icon-button" title="Устгах" data-delete-waste="${row.id}">${icon("close", 15)}</button>`}</td></tr>`).join("")}</tbody></table></div>`;
}

function wastePage() {
  const isTeacher = state.user.role === "teacher";
  const homeroom = state.user.homeroom_class || "";
  const month = state.wasteMonth;
  const rows = state.waste.filter((row) => row.report_date.startsWith(month));
  const summary = wasteSummary(rows);
  const classCount = new Set(rows.map((row) => row.class_name)).size;
  const average = rows.length ? summary.total / rows.length : 0;
  const heading = `<section class="page-heading"><div><span class="eyebrow">НОГООН ЖИШИГ СУРГУУЛЬ · АНГИЛАН ЯЛГАЛТ</span><h1>Хог хаягдлын мэдээ</h1><p>${isTeacher ? (homeroom ? `${esc(homeroom)} ангийн ангилсан хуванцарын нийт хэмжээг кг-аар бүртгэнэ.` : "Хог хаягдлын мэдээг анги даасан багш бүртгэнэ.") : "Анги бүрийн ангилсан хуванцарын нийт хэмжээ, сургуулийн дүн."}</p></div><div class="heading-actions"><label class="month-picker">${icon("clock", 15)}<input type="month" id="waste-month" value="${month}" aria-label="Сар сонгох" /></label></div></section>`;
  const stats = `<section class="stat-grid">${statCard("Сарын нийт", kg(summary.total), `${rows.length} бүртгэл`, "leaf", "green")}${statCard("Оролцсон анги", classCount, "Энэ сард бүртгэл оруулсан", "users", "sky")}${statCard("Дундаж", kg(average), "Нэг бүртгэлд ногдох", "spark", "gold")}${statCard("Дахин боловсруулах", kg(summary.total), "Ангилсан хуванцар", "check", "coral")}</section>`;
  const chart = `<section class="panel waste-chart"><div class="panel-heading"><div><span class="eyebrow">${esc(month)} · ХУВАНЦАР</span><h3>Ангилсан хуванцарын нийт хэмжээ</h3></div></div><div class="waste-chart-body">${wasteDonut(summary)}${wasteBreakdown(summary)}</div></section>`;
  const today = new Date().toISOString().slice(0, 10);
  let left = "";
  if (isTeacher && homeroom) {
    left = `<section class="panel waste-form-panel"><div class="panel-heading"><div><span class="eyebrow">${esc(homeroom)} АНГИ · ШИНЭ БҮРТГЭЛ</span><h3>Ангилсан хуванцарын нийт хэмжээ</h3></div></div><form id="waste-form" class="waste-form"><div class="waste-form-top"><label class="field-label">Огноо<input type="date" name="report_date" value="${today}" max="${today}" required /></label><div class="field-label">Анги<span class="waste-class-chip">${icon("users", 15)} ${esc(homeroom)} анги</span></div></div><div class="waste-inputs">${WASTE_KINDS.map(([key, label, color]) => `<label class="waste-input" style="--kind:${color}"><span><i class="waste-dot" style="background:${color}"></i>${label}</span><div><input type="number" name="${key}" min="0" max="1000" step="0.1" inputmode="decimal" placeholder="0" /><em>кг</em></div></label>`).join("")}</div><label class="field-label">Тэмдэглэл (заавал биш)<input name="note" maxlength="300" placeholder="Жишээ: Ундааны сав, гялгар уут." /></label><div class="waste-form-foot"><span id="waste-form-total">Нийт: 0 кг</span><button class="button button-primary" type="submit">${icon("plus", 16)} Бүртгэх</button></div></form></section>`;
  } else if (isTeacher) {
    left = `<section class="panel waste-form-panel"><div class="empty-state"><span>${icon("users", 24)}</span><strong>Танд даасан анги оноогоогүй байна</strong><p>Хог хаягдлын мэдээг анги даасан багш бүртгэнэ. Менежер «Ангиуд» цэснээс танд анги онооно.</p></div></section>`;
  } else {
    const groups = new Map();
    rows.forEach((row) => { const item = groups.get(row.class_name) || { class_name: row.class_name, teachers: new Set(), rows: [] }; item.teachers.add(row.teacher_name); item.rows.push(row); groups.set(row.class_name, item); });
    const ranked = [...groups.values()].map((item) => ({ ...item, summary: wasteSummary(item.rows) })).sort((a, b) => b.summary.total - a.summary.total);
    const top = ranked[0]?.summary.total || 1;
    left = `<section class="panel waste-ranking"><div class="panel-heading"><div><span class="eyebrow">АНГИУДЫН ЭРЭМБЭ</span><h3>Хамгийн их ангилсан ангиуд</h3></div></div>${ranked.length ? `<ol class="rank-list">${ranked.map((item, index) => `<li><span class="rank-no rank-${index + 1}">${index + 1}</span><span class="rank-name"><strong>${esc(item.class_name)}</strong><small>${esc([...item.teachers].join(", "))} · ${item.rows.length} бүртгэл</small></span><span class="rank-bar"><span style="width:${Math.round(item.summary.total / top * 100)}%"></span></span><strong class="rank-score">${kg(item.summary.total)}</strong></li>`).join("")}</ol>` : `<div class="empty-state compact"><p>Энэ сард бүртгэл алга.</p></div>`}</section>`;
  }
  return `${heading}${stats}<div class="waste-grid">${left}${chart}</div><section class="panel waste-history"><div class="panel-heading"><div><span class="eyebrow">${esc(month)}</span><h3>Бүртгэлийн түүх</h3></div></div>${wasteTable(rows, isTeacher)}</section>`;
}

async function submitWaste(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const values = Object.fromEntries(new FormData(form).entries());
  const button = form.querySelector('[type="submit"]');
  button.disabled = true;
  try {
    await api("/api/waste", jsonBody("POST", values));
    state.wasteMonth = values.report_date.slice(0, 7);
    toast("Хог хаягдлын мэдээ бүртгэгдлээ. Баярлалаа!");
    await refresh();
  } catch (error) { toast(error.message, "error"); }
  finally { button.disabled = false; }
}

const NOTE_CATEGORIES = [["Ангийн цаг", "#2a63c4"], ["Эцэг эхийн хурал", "#6f42c1"], ["Арга хэмжээ", "#e07b16"], ["Сурлага, ирц", "#1f9d8a"], ["Амжилт", "#198754"], ["Бусад", "#6b7a90"]];
const noteColor = (category) => (NOTE_CATEGORIES.find(([name]) => name === category) || NOTE_CATEGORIES.at(-1))[1];

const chatTime = (value) => new Date(value).toLocaleTimeString("mn-MN", { hour: "2-digit", minute: "2-digit" });
const chatDay = (value) => new Date(value).toLocaleDateString("mn-MN", { year: "numeric", month: "long", day: "numeric" });

function chatAvatar(channel) {
  return channel.kind === "group" ? `<span class="chat-avatar group">${icon("users", 18)}</span>` : avatarHtml({ id: channel.user_id, name: channel.name, avatar_version: channel.avatar_version }, "chat-avatar");
}

function chatChannelsHtml() {
  return state.chat.channels.map((channel) => {
    const last = channel.last;
    const preview = last ? `${channel.kind === "group" ? `${esc(last.sender_name.split(" ").at(-1))}: ` : ""}${esc(last.body.slice(0, 60))}` : (channel.kind === "group" ? "Бүх хэрэглэгчийн нийтийн өрөө" : esc(personTitle(channel)));
    return `<button class="chat-channel ${state.chat.active === channel.channel ? "active" : ""}" data-chat-channel="${channel.channel}">${chatAvatar(channel)}<span class="chat-channel-text"><strong>${esc(channel.name)}</strong><small>${preview}</small></span><span class="chat-channel-meta">${last ? `<time>${chatTime(last.created_at)}</time>` : ""}${channel.unread ? `<i>${channel.unread}</i>` : ""}</span></button>`;
  }).join("");
}

function chatMessagesHtml(messages, previous = null) {
  const isGroup = state.chat.active === "general";
  let lastDay = previous ? chatDay(previous.created_at) : "";
  let lastSender = previous ? previous.sender_id : null;
  return messages.map((message) => {
    const day = chatDay(message.created_at);
    const mine = message.sender_id === state.user.id;
    const separator = day !== lastDay ? `<div class="chat-day"><span>${day}</span></div>` : "";
    const showName = isGroup && !mine && (lastSender !== message.sender_id || separator);
    lastDay = day; lastSender = message.sender_id;
    return `${separator}<div class="chat-message ${mine ? "mine" : ""}">${showName ? `<span class="chat-sender">${esc(message.sender_name)}${message.sender_role !== "teacher" ? ` · ${esc(ROLE_LABELS[message.sender_role] || "")}` : ""}</span>` : ""}<div class="chat-bubble"><p>${esc(message.body)}</p><time>${chatTime(message.created_at)}</time></div></div>`;
  }).join("");
}

function chatHeaderHtml() {
  const channel = state.chat.channels.find((item) => item.channel === state.chat.active) || { name: "Чат", kind: "group" };
  return `${chatAvatar(channel)}<div><strong>${esc(channel.name)}</strong><small>${channel.kind === "group" ? `${state.chat.channels.length} хэрэглэгч · нийтийн өрөө` : `${esc(personTitle(channel))} · хувийн яриа`}</small></div>`;
}

function chatPage() {
  return `<section class="chat-shell"><aside class="chat-list"><div class="chat-list-head"><h2>Чат</h2><label class="chat-search">${icon("search", 15)}<input id="chat-search" placeholder="Хүн хайх" aria-label="Хүн хайх" /></label></div><div id="chat-channels" class="chat-channels">${chatChannelsHtml()}</div></aside><div class="chat-main"><header class="chat-head" id="chat-head">${chatHeaderHtml()}</header><div class="chat-messages" id="chat-messages"><div class="chat-loading">Ачаалж байна...</div></div><form id="chat-form" class="chat-form"><textarea id="chat-input" rows="1" maxlength="2000" placeholder="Мессеж бичих... (Enter: илгээх, Shift+Enter: шинэ мөр)" aria-label="Мессеж"></textarea><button class="button button-primary" type="submit">${icon("arrow", 16)} Илгээх</button></form><p class="chat-privacy">${icon("shield", 13)} Хувийн яриаг зөвхөн та хоёр харна. Сурагчийн хувийн мэдээлэл бүү илгээгээрэй.</p></div></section>`;
}

function renderChatChannels() {
  const box = $("#chat-channels");
  if (!box) return;
  const query = ($("#chat-search")?.value || "").trim().toLowerCase();
  box.innerHTML = chatChannelsHtml();
  box.querySelectorAll("[data-chat-channel]").forEach((button) => {
    const channel = state.chat.channels.find((item) => item.channel === button.dataset.chatChannel);
    if (query && channel && !channel.name.toLowerCase().includes(query)) button.hidden = true;
    button.addEventListener("click", () => openChannel(button.dataset.chatChannel));
  });
  const badge = $("#chat-badge");
  if (badge) { badge.textContent = state.chat.unread; badge.hidden = !state.chat.unread; }
}

async function loadChannels() {
  try { const data = await api("/api/chat/channels"); state.chat.channels = data.channels; state.chat.unread = data.unread; renderChatChannels(); } catch {}
}

async function updateChatBadge() {
  if (!state.user || state.view === "chat") return;
  try { const data = await api("/api/chat/channels"); state.chat.channels = data.channels; state.chat.unread = data.unread; const badge = $("#chat-badge"); if (badge) { badge.textContent = data.unread; badge.hidden = !data.unread; } } catch {}
}

async function openChannel(channel) {
  state.chat.active = channel; state.chat.messages = []; state.chat.lastId = 0;
  const head = $("#chat-head"); if (head) head.innerHTML = chatHeaderHtml();
  const list = $("#chat-messages"); if (list) list.innerHTML = `<div class="chat-loading">Ачаалж байна...</div>`;
  try {
    const messages = await api(`/api/chat/messages?channel=${encodeURIComponent(channel)}`);
    if (state.chat.active !== channel) return;
    state.chat.messages = messages; state.chat.lastId = messages.at(-1)?.id || 0;
    if (list) { list.innerHTML = messages.length ? chatMessagesHtml(messages) : `<div class="chat-empty">${icon("chat", 26)}<strong>Яриа эхлээгүй байна</strong><p>Анхны мессежээ бичээрэй.</p></div>`; list.scrollTop = list.scrollHeight; }
  } catch (error) { toast(error.message, "error"); }
  loadChannels();
  $("#chat-input")?.focus();
}

function appendMessages(messages) {
  const list = $("#chat-messages");
  if (!list || !messages.length) return;
  const nearBottom = list.scrollHeight - list.scrollTop - list.clientHeight < 120;
  if (!state.chat.messages.length) list.innerHTML = "";
  list.insertAdjacentHTML("beforeend", chatMessagesHtml(messages, state.chat.messages.at(-1)));
  state.chat.messages.push(...messages); state.chat.lastId = messages.at(-1).id;
  if (nearBottom || messages.some((message) => message.sender_id === state.user.id)) list.scrollTop = list.scrollHeight;
}

async function pollChat() {
  if (state.view !== "chat" || !state.user) return;
  const channel = state.chat.active;
  try {
    const messages = await api(`/api/chat/messages?channel=${encodeURIComponent(channel)}&after=${state.chat.lastId}`);
    if (state.chat.active === channel) appendMessages(messages.filter((message) => message.id > state.chat.lastId));
  } catch {}
  state.chat.ticks += 1;
  if (state.chat.ticks % 3 === 0) loadChannels();
}

async function sendChat(event) {
  event.preventDefault();
  const input = $("#chat-input");
  const body = input.value.trim();
  if (!body) return;
  input.value = ""; input.style.height = "";
  try { const message = await api("/api/chat/messages", jsonBody("POST", { channel: state.chat.active, body })); appendMessages([message].filter((item) => item.id > state.chat.lastId)); loadChannels(); }
  catch (error) { input.value = body; toast(error.message, "error"); }
}

function initChat() {
  renderChatChannels();
  $("#chat-search")?.addEventListener("input", renderChatChannels);
  $("#chat-form")?.addEventListener("submit", sendChat);
  const input = $("#chat-input");
  input?.addEventListener("keydown", (event) => { if (event.key === "Enter" && !event.shiftKey && !event.isComposing) { event.preventDefault(); $("#chat-form").requestSubmit(); } });
  input?.addEventListener("input", () => { input.style.height = "auto"; input.style.height = `${Math.min(input.scrollHeight, 160)}px`; });
  openChannel(state.chat.active);
  state.chatTimer = setInterval(pollChat, 4000);
}

function avatarHtml(person, cls = "avatar") {
  const initial = esc(((person?.name || "?").replace(/^[^\s.]+\.\s*/, "") || "?").slice(0, 1));
  return person?.avatar_version ? `<img class="${cls} avatar-img" src="/api/avatars/${person.id}?v=${person.avatar_version}" alt="" />` : `<span class="${cls}">${initial}</span>`;
}
const userById = (id) => (state.user?.id === id ? state.user : state.users.find((item) => item.id === id) || state.chat.channels.find((item) => item.user_id === id && item.kind === "direct") && { id, name: state.chat.channels.find((item) => item.user_id === id).name, avatar_version: state.chat.channels.find((item) => item.user_id === id).avatar_version });

function personTitle(person) {
  if (!person) return "";
  return person.subject || (person.role === "teacher" ? "Багш" : ROLE_LABELS[person.role] || "");
}

function valuesPills() {
  return `<ul class="hero-values"><li class="hero-award" data-value-info="award" role="button" tabindex="0" aria-expanded="false" title="Дарж дэлгэрэнгүйг харах">${icon("leaf", 13)} ${GREEN_AWARD.title} · 2026.09.01</li>${SCHOOL_VALUES.map(([symbol, name, , tone]) => `<li class="value-${tone}" data-value-info="${tone}" role="button" tabindex="0" aria-expanded="false" title="Дарж дэлгэрэнгүйг харах">${icon(symbol, 13)} ${name}</li>`).join("")}</ul>`;
}

function avatarReminder() {
  return `<section class="avatar-reminder">${avatarHtml(state.user)}<span><strong>Нүүр зурагаа нэмээрэй.</strong> Хамт олон тань таныг чат, жагсаалтад амархан таних болно.</span><button class="button button-primary button-small" data-action="profile">${icon("plus", 14)} Зураг нэмэх</button><button class="icon-button" title="Дараа" data-action="close-avatar-hint">${icon("close", 15)}</button></section>`;
}

function profileModal() {
  const has = Boolean(state.user.avatar_version);
  return `<div class="modal-backdrop" data-action="backdrop-close"><section class="dialog assign-dialog profile-dialog" role="dialog" aria-modal="true" aria-labelledby="profile-title"><header class="dialog-header"><div><span class="eyebrow">МИНИЙ ПРОФАЙЛ</span><h2 id="profile-title">Нүүр зураг</h2></div><button class="icon-button" title="Хаах" data-action="close-modal">${icon("close")}</button></header><div class="profile-body"><div class="profile-preview" id="avatar-preview">${avatarHtml(state.user, "avatar avatar-xl")}</div><strong>${esc(state.user.name)}</strong><small>${ROLE_LABELS[state.user.role]}${state.user.homeroom_class ? ` · ${esc(state.user.homeroom_class)} анги` : ""}</small><label class="button button-outline avatar-pick">${icon("paper", 16)} ${has ? "Зураг солих" : "Зураг сонгох"}<input id="avatar-input" type="file" accept="image/png,image/jpeg,image/webp" /></label><p class="profile-hint">PNG, JPG, WEBP · дөрвөлжин хэлбэрт автоматаар тайрна</p><div class="profile-actions">${has ? `<button type="button" class="button button-quiet" id="avatar-remove">Зураг устгах</button>` : ""}<button type="button" class="button button-primary" id="avatar-save" disabled>${icon("check", 16)} Хадгалах</button></div></div></section></div>`;
}

function resizeAvatar(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = reject;
    reader.onload = () => {
      const image = new Image();
      image.onerror = () => reject(new Error("Зургийг уншиж чадсангүй."));
      image.onload = () => {
        const size = 320, side = Math.min(image.width, image.height);
        const canvas = document.createElement("canvas"); canvas.width = size; canvas.height = size;
        canvas.getContext("2d").drawImage(image, (image.width - side) / 2, (image.height - side) / 2, side, side, 0, 0, size, size);
        resolve(canvas.toDataURL("image/jpeg", 0.86));
      };
      image.src = reader.result;
    };
    reader.readAsDataURL(file);
  });
}

function bindProfile() {
  const input = $("#avatar-input"), save = $("#avatar-save");
  input?.addEventListener("change", async () => {
    const file = input.files[0];
    if (!file) return;
    if (!/^image\/(png|jpeg|webp)$/.test(file.type)) { toast("PNG, JPG эсвэл WEBP зураг сонгоно уу.", "error"); return; }
    try { state.pendingAvatar = await resizeAvatar(file); $("#avatar-preview").innerHTML = `<img class="avatar avatar-xl avatar-img" src="${state.pendingAvatar}" alt="" />`; save.disabled = false; }
    catch (error) { toast(error.message, "error"); }
  });
  save?.addEventListener("click", async () => {
    if (!state.pendingAvatar) return;
    save.disabled = true;
    try { state.user = await api("/api/profile/avatar", jsonBody("POST", { data: state.pendingAvatar.split(",")[1] })); state.pendingAvatar = ""; toast("Нүүр зураг хадгалагдлаа."); closeModal(); await refresh(); }
    catch (error) { save.disabled = false; toast(error.message, "error"); }
  });
  $("#avatar-remove")?.addEventListener("click", async () => {
    if (!confirm("Нүүр зургаа устгах уу?")) return;
    try { state.user = await api("/api/profile/avatar", { method: "DELETE" }); toast("Нүүр зураг устгагдлаа."); closeModal(); await refresh(); }
    catch (error) { toast(error.message, "error"); }
  });
}

function classesPage() {
  const classes = state.classes;
  const teachers = state.users.filter((user) => user.role === "teacher");
  const assigned = new Set(classes.map((item) => item.teacher_id).filter(Boolean));
  const total = classes.reduce((sum, item) => sum + item.students, 0);
  const boys = classes.reduce((sum, item) => sum + item.boys, 0);
  const girls = classes.reduce((sum, item) => sum + item.girls, 0);
  const free = teachers.filter((teacher) => !assigned.has(teacher.id));
  const teacherOptions = (current) => `<option value="">— Оноогоогүй —</option>${teachers.filter((teacher) => teacher.id === current || !assigned.has(teacher.id)).map((teacher) => `<option value="${teacher.id}" ${teacher.id === current ? "selected" : ""}>${esc(teacher.name)} · ${esc(personTitle(teacher))}</option>`).join("")}`;
  return `<section class="page-heading"><div><span class="eyebrow">СУРГАЛТЫН МЕНЕЖМЕНТ</span><h1>Ангиуд</h1><p>Анги нэмж, анги даах багш онооно. Багш нар өөрийн ангид сурагчдаа бүртгэнэ.</p></div></section>
  <section class="stat-grid">${statCard("Нийт анги", classes.length, `${classes.filter((item) => !item.teacher_id).length} анги багшгүй`, "grid", "green")}${statCard("Бүртгэлтэй сурагч", total, "Анги даасан багш нарын бүртгэснээр", "users", "sky")}${statCard("Эрэгтэй", boys, total ? `${Math.round(boys / total * 100)}%` : "—", "users", "gold")}${statCard("Эмэгтэй", girls, total ? `${Math.round(girls / total * 100)}%` : "—", "users", "coral")}</section>
  ${canManage() ? `<section class="panel class-panel"><div class="panel-heading"><div><span class="eyebrow">ШИНЭ АНГИ</span><h3>Анги нэмэх</h3></div></div><form id="class-form" class="class-form"><label class="field-label">Ангийн нэр<input name="name" required maxlength="12" placeholder="Жишээ: 6В" /></label><label class="field-label">Анги даах багш<select name="teacher_id"><option value="">— Дараа оноох —</option>${free.map((teacher) => `<option value="${teacher.id}">${esc(teacher.name)} · ${esc(personTitle(teacher))}</option>`).join("")}</select></label><button class="button button-primary" type="submit">${icon("plus", 16)} Анги нэмэх</button></form></section>` : ""}
  <section class="panel class-panel"><div class="panel-heading"><div><span class="eyebrow">НИЙТ ${classes.length} АНГИ</span><h3>Ангиуд ба бүртгэлтэй сурагчид</h3></div></div>${classes.length ? `<div class="table-wrap"><table class="data-table class-table"><thead><tr><th>АНГИ</th><th>АНГИ ДААСАН БАГШ</th><th>СУРАГЧ</th><th>ЭРЭГТЭЙ</th><th>ЭМЭГТЭЙ</th><th></th></tr></thead><tbody>${classes.map((item) => `<tr><td><span class="class-chip">${esc(item.name)}</span></td><td><div class="class-teacher">${item.teacher_id ? avatarHtml({ id: item.teacher_id, name: item.teacher_name, avatar_version: item.teacher_avatar }, "avatar avatar-small") : ""}<select data-class-teacher="${item.id}" ${canManage() ? "" : "disabled"} aria-label="${esc(item.name)} ангийн багш">${teacherOptions(item.teacher_id)}</select></div></td><td><strong class="class-count">${item.students}</strong></td><td>${item.boys}</td><td>${item.girls}</td><td>${canManage() ? "" : "<!--"}<button class="icon-button" title="Анги устгах" data-delete-class="${item.id}" data-class-name="${esc(item.name)}">${icon("close", 15)}</button>${canManage() ? "" : "-->"}</td></tr>`).join("")}</tbody></table></div>` : `<div class="empty-state"><span>${icon("grid", 24)}</span><strong>Анги хараахан алга</strong><p>Дээрх маягтаар анги нэмж, анги даах багшийг онооно уу.</p></div>`}<p class="repository-footnote">${icon("shield", 14)} Сурагчдын нэрсийг зөвхөн анги даасан багш харна; удирдлагад тоо харагдана.</p></section>`;
}

function studentImportResult() {
  const result = state.studentImport;
  if (!result) return "";
  const skipped = result.skipped || [];
  const more = (result.skipped_total || 0) - skipped.length;
  return `<div class="student-import-result ${result.added ? "ok" : "warn"}"><div><strong>${icon(result.added ? "check" : "alert", 15)} ${esc(result.filename)}: ${result.added} сурагч нэмэгдлээ${result.skipped_total ? ` · ${result.skipped_total} мөр алгассан` : ""}</strong><button class="icon-button" title="Хаах" data-action="close-import">${icon("close", 13)}</button></div>${skipped.length ? `<ul>${skipped.map((item) => `<li><b>${item.row}-р мөр</b> ${esc(item.reason)}</li>`).join("")}${more > 0 ? `<li>…бусад ${more} мөр</li>` : ""}</ul>` : ""}</div>`;
}

function studentsPanel() {
  const myClass = state.classes[0];
  if (!myClass) return "";
  const students = state.students;
  const boys = students.filter((item) => item.gender === "Эрэгтэй").length;
  return `<section class="panel class-panel"><div class="panel-heading"><div><span class="eyebrow">${esc(myClass.name)} АНГИ · СУРАГЧИД</span><h3>Сурагчдын бүртгэл</h3></div><span class="student-counter">Нийт <b>${students.length}</b> · эрэгтэй ${boys} · эмэгтэй ${students.length - boys}</span></div><form id="student-form" class="student-form"><label class="field-label">Овог<input name="last_name" maxlength="60" placeholder="Жишээ: Бат" /></label><label class="field-label">Нэр<input name="first_name" required maxlength="60" placeholder="Жишээ: Тэмүүлэн" /></label><label class="field-label">Хүйс<select name="gender" required><option value="">Сонгох</option><option>Эрэгтэй</option><option>Эмэгтэй</option></select></label><button class="button button-primary" type="submit">${icon("plus", 16)} Бүртгэх</button></form><div class="student-import"><div class="student-import-text"><strong>${icon("download", 15)} Excel-ээс олноор нь оруулах</strong><small>Овог · Нэр · Хүйс гэсэн баганатай .xlsx эсвэл .csv файл. Давхардсан нэрийг алгасна.</small></div><a class="button button-quiet" href="/api/students/template" download>${icon("download", 15)} Загвар татах</a><label class="button button-outline student-import-pick">${icon("paper", 15)} Файл сонгох<input id="student-import" type="file" accept=".xlsx,.csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,text/csv" hidden /></label></div>${studentImportResult()}<div class="privacy-hint">${icon("shield", 14)} Зөвхөн овог, нэр, хүйс бүртгэнэ. Регистр, утас, хаяг бүү оруулаарай. Нэрсийг зөвхөн та харна.</div>${students.length ? `<div class="table-wrap"><table class="data-table student-table"><thead><tr><th>№</th><th>ОВОГ</th><th>НЭР</th><th>ХҮЙС</th><th></th></tr></thead><tbody>${students.map((item, index) => `<tr><td>${index + 1}</td><td>${esc(item.last_name || "—")}</td><td><strong>${esc(item.first_name)}</strong></td><td><span class="gender-pill ${item.gender === "Эрэгтэй" ? "boy" : "girl"}">${esc(item.gender)}</span></td><td><button class="icon-button" title="Хасах" data-delete-student="${item.id}">${icon("close", 14)}</button></td></tr>`).join("")}</tbody></table></div>` : `<div class="empty-state compact"><span>${icon("users", 22)}</span><p>Ангийнхаа сурагчдыг нэг нэгээр нь эсвэл Excel файлаас бүртгэнэ үү. Бүртгэсэн тоо удирдлагад харагдана.</p></div>`}</section>`;
}

function homeroomSection() {
  const homeroom = state.user.homeroom_class || "";
  if (!homeroom) return `<section class="panel class-panel"><div class="empty-state"><span>${icon("users", 24)}</span><strong>Танд даасан анги оноогоогүй байна</strong><p>Менежер «Ангиуд» цэснээс анги нэмж, танд онооно.</p></div></section>`;
  const key = homeroom.trim().toLowerCase();
  const docs = state.docs.filter((doc) => (doc.class_name || "").trim().toLowerCase() === key);
  const notes = state.classNotes.filter((note) => note.class_name.trim().toLowerCase() === key);
  const shown = state.noteFilter ? notes.filter((note) => note.category === state.noteFilter) : notes;
  const approved = docs.filter((doc) => doc.status === "Баталгаажсан").length;
  const today = new Date().toISOString().slice(0, 10);
  const lastNote = notes[0] ? fmtDate(notes[0].note_date) : "—";
  return `<section class="class-hero"><div class="class-badge">${esc(homeroom)}</div><div class="class-hero-text"><span class="eyebrow">ДААСАН АНГИ</span><h2>${esc(homeroom)} анги</h2><p>${esc(state.user.name)} · ${esc(personTitle(state.user))}</p></div><ul class="class-facts"><li><strong>${state.user.student_count || 0}</strong><span>сурагч</span></li><li><strong>${docs.length}</strong><span>баримт · ${approved} батлагдсан</span></li><li><strong>${notes.length}</strong><span>тэмдэглэл</span></li><li><strong>${lastNote}</strong><span>сүүлийн тэмдэглэл</span></li></ul></section>
  <div class="class-grid"><section class="panel class-panel"><div class="panel-heading"><div><span class="eyebrow">ШИНЭ ТЭМДЭГЛЭЛ</span><h3>Ангийн тэмдэглэл бичих</h3></div></div><form id="note-form" class="note-form"><div class="note-form-row"><label class="field-label">Огноо<input type="date" name="note_date" value="${today}" required /></label><label class="field-label">Ангилал<select name="category">${NOTE_CATEGORIES.map(([name]) => `<option>${name}</option>`).join("")}</select></label></div><label class="field-label">Гарчиг<input name="title" required maxlength="160" placeholder="Жишээ: 10-р сарын ангийн цаг: Ногоон анги" /></label><label class="field-label">Тэмдэглэл<textarea name="body" rows="5" maxlength="4000" placeholder="Юу хийсэн, хэн оролцсон, ямар шийдвэр гарсан, дараа юу хийх вэ..."></textarea></label><div class="note-attach"><label class="button button-outline note-attach-pick">${icon("image", 16)} Зураг хавсаргах<input id="note-images" class="visually-hidden" type="file" accept="image/png,image/jpeg,image/webp" multiple /></label><small id="note-images-hint">${noteImagesHint(state.noteImages)}</small></div><div id="note-previews" class="note-previews">${notePreviews(state.noteImages)}</div><div class="privacy-hint">${icon("shield", 14)} Сурагчийн регистр, утас, эрүүл мэндийн мэдээлэл бүү бичээрэй. Сурагчтай зургийг зөвшөөрөлтэй оруулаарай; зургийг зөвхөн та харна.</div><button class="button button-primary" type="submit">${icon("plus", 16)} Тэмдэглэл хадгалах</button></form></section>
  <section class="panel class-panel"><div class="panel-heading"><div><span class="eyebrow">НИЙТ ${notes.length}</span><h3>Ангийн тэмдэглэлүүд</h3></div></div><div class="note-filters"><button type="button" class="${state.noteFilter ? "" : "active"}" data-note-filter="">Бүгд</button>${NOTE_CATEGORIES.map(([name, color]) => `<button type="button" class="${state.noteFilter === name ? "active" : ""}" data-note-filter="${name}"><i style="background:${color}"></i>${name}</button>`).join("")}</div>${shown.length ? `<ol class="note-list">${shown.map((note) => `<li class="note-card" style="--note:${noteColor(note.category)}"><div class="note-head"><span class="note-cat">${esc(note.category)}</span><time>${fmtDate(note.note_date)}</time><button class="icon-button" title="Устгах" data-delete-note="${note.id}">${icon("close", 14)}</button></div><strong>${esc(note.title)}</strong>${note.body ? `<p>${esc(note.body)}</p>` : ""}${noteGallery(note, "class", note.title)}</li>`).join("")}</ol>` : `<div class="empty-state compact"><span>${icon("book", 22)}</span><p>${state.noteFilter ? "Энэ ангилалд тэмдэглэл алга." : "Ангийн цаг, эцэг эхийн хурал, арга хэмжээгээ тэмдэглэж эхлээрэй."}</p></div>`}</section></div>
  ${studentsPanel()}
  <section class="panel class-panel"><div class="panel-heading"><div><span class="eyebrow">${esc(homeroom)} АНГИ</span><h3>Ангийн баримтууд</h3></div></div>${docs.length ? documentTable(docs, true) : `<div class="empty-state compact"><p>Баримт үүсгэхдээ «Анги / бүлэг» талбарт ${esc(homeroom)} гэж бичвэл энд харагдана.</p></div>`}</section>`;
}

function homeroomPage() {
  return `<section class="page-heading"><div><span class="eyebrow">АНГИ УДИРДСАН БАГШ</span><h1>Даасан анги</h1><p>Ангийн мэдээлэл, тэмдэглэл, ангитай холбоотой баримтууд нэг дор.</p></div><div class="heading-actions">${state.user.homeroom_class ? `<button class="button button-outline" type="button" data-homeroom-report>${icon("spark", 17)} Тэмдэглэлээс тайлан гаргах</button>` : ""}<button class="button button-outline" data-action="upload-plan">${icon("paper", 17)} Төлөвлөгөө файлаар оруулах</button><button class="button button-primary" data-action="new-doc">${icon("plus", 18)} Шинэ баримт үүсгэх</button></div></section>${homeroomSection()}`;
}

const NOTE_IMAGE_LIMIT = 6;
const noteImagesHint = (images) => `${images.length}/${NOTE_IMAGE_LIMIT} зураг · JPG, PNG, WEBP`;
const notePreviews = (images) => images.map((src, index) => `<span class="note-thumb"><img src="${src}" alt="Хавсаргах зураг ${index + 1}" /><button type="button" title="Хасах" aria-label="Зураг ${index + 1} хасах" data-drop-image="${index}">${icon("close", 12)}</button></span>`).join("");

// kind: "class" (ангийн тэмдэглэл) эсвэл "document" (баримтын тэмдэглэл)
function noteGallery(note, kind, title) {
  const images = note.images || [];
  const add = images.length < NOTE_IMAGE_LIMIT ? `<label class="note-add-image" title="Зураг нэмэх">${icon("image", 15)} Зураг нэмэх<input class="visually-hidden" type="file" accept="image/png,image/jpeg,image/webp" multiple data-note-add="${note.id}" /></label>` : "";
  return `<div class="note-gallery">${images.map((id, index) => `<span class="note-thumb"><button type="button" class="note-open" aria-label="Зураг ${index + 1} томруулах" data-open-image="/api/${kind}-note-images/${id}" data-image-title="${esc(title)}"><img src="/api/${kind}-note-images/${id}" alt="${esc(title)} · зураг ${index + 1}" loading="lazy" /></button><button type="button" title="Зураг устгах" aria-label="Зураг ${index + 1} устгах" data-delete-image="${id}">${icon("close", 12)}</button></span>`).join("")}${add}</div>`;
}

// Утасны том зургийг 1600px хүртэл багасгаж, JPG болгоно (байршлын EXIF мэдээлэл давхар арилна).
function resizeNoteImage(file) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const image = new Image();
    image.onerror = () => { URL.revokeObjectURL(url); reject(new Error(`«${file.name}» зургийг уншиж чадсангүй.`)); };
    image.onload = () => {
      const scale = Math.min(1, 1600 / Math.max(image.width, image.height));
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(image.width * scale)); canvas.height = Math.max(1, Math.round(image.height * scale));
      const context = canvas.getContext("2d");
      context.fillStyle = "#fff"; context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(image, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(url);
      let quality = 0.84, result = canvas.toDataURL("image/jpeg", quality);
      while (result.length > 2_000_000 && quality > 0.4) { quality -= 0.12; result = canvas.toDataURL("image/jpeg", quality); }
      resolve(result);
    };
    image.src = url;
  });
}

async function readNoteImages(files, room) {
  const picked = [...files], images = [];
  if (picked.length > room) toast(`Нэг тэмдэглэлд ${NOTE_IMAGE_LIMIT} хүртэл зураг хавсаргана.`, "error");
  for (const file of picked.slice(0, Math.max(0, room))) {
    if (!/^image\/(png|jpeg|webp)$/.test(file.type)) { toast(`«${file.name}»: JPG, PNG эсвэл WEBP зураг сонгоно уу.`, "error"); continue; }
    try { images.push(await resizeNoteImage(file)); } catch (error) { toast(error.message, "error"); }
  }
  return images;
}

async function uploadNoteImages(kind, noteId, images) {
  let failed = 0, message = "";
  for (const src of images) {
    try { await api(`/api/${kind}-notes/${noteId}/images`, jsonBody("POST", { data: src.split(",")[1] })); }
    catch (error) { failed += 1; message = error.message; }
  }
  if (failed) toast(`${failed} зураг хавсаргагдсангүй. ${message}`, "error");
  return images.length - failed;
}

// Шинэ тэмдэглэлд хавсаргах, хараахан илгээгээгүй зургууд
function bindPendingImages({ input, previews, hint, submit, images }) {
  const update = () => { previews.innerHTML = notePreviews(images()); hint.textContent = noteImagesHint(images()); };
  input.addEventListener("change", async () => {
    const list = images();
    input.disabled = submit.disabled = true;
    list.push(...await readNoteImages(input.files, NOTE_IMAGE_LIMIT - list.length));
    input.value = ""; input.disabled = submit.disabled = false;
    if (previews.isConnected) update();
  });
  previews.addEventListener("click", (event) => {
    const button = event.target.closest("[data-drop-image]");
    if (!button) return;
    images().splice(Number(button.dataset.dropImage), 1);
    update();
  });
}

// Хадгалсан тэмдэглэлийн зураг нэмэх, устгах, томруулах
function bindNoteGallery(root, kind, notes, changed) {
  root.querySelectorAll("[data-note-add]").forEach((input) => input.addEventListener("change", async () => {
    const id = Number(input.dataset.noteAdd), note = notes().find((item) => item.id === id);
    input.disabled = true;
    const images = await readNoteImages(input.files, NOTE_IMAGE_LIMIT - (note?.images || []).length);
    const saved = images.length ? await uploadNoteImages(kind, id, images) : 0;
    if (saved) toast(`${saved} зураг нэмэгдлээ.`);
    input.value = ""; input.disabled = false;
    if (saved) await changed();
  }));
  root.querySelectorAll("[data-delete-image]").forEach((button) => button.addEventListener("click", async () => {
    if (!confirm("Энэ зургийг устгах уу?")) return;
    try { await api(`/api/${kind}-note-images/${button.dataset.deleteImage}`, { method: "DELETE" }); toast("Зураг устгагдлаа."); await changed(); }
    catch (error) { toast(error.message, "error"); }
  }));
  root.querySelectorAll("[data-open-image]").forEach((button) => button.addEventListener("click", () => openLightbox(button)));
}

// Доорх цонх, бичиж буй тэмдэглэлийг хөндөхгүйгээр дээр нь томруулж харуулна.
function openLightbox(button) {
  const box = document.createElement("div");
  box.className = "modal-backdrop lightbox";
  box.innerHTML = `<section class="dialog image-dialog" role="dialog" aria-modal="true" aria-label="${esc(button.dataset.imageTitle)}"><header class="dialog-header"><div><span class="eyebrow">ТЭМДЭГЛЭЛИЙН ЗУРАГ</span><h2>${esc(button.dataset.imageTitle)}</h2></div><button type="button" class="icon-button" title="Хаах" data-lightbox-close>${icon("close")}</button></header><img src="${button.dataset.openImage}" alt="${esc(button.dataset.imageTitle)}" /></section>`;
  const close = () => { box.remove(); document.removeEventListener("keydown", onKey, true); button.focus?.(); };
  const onKey = (event) => { if (event.key === "Escape") { event.stopPropagation(); close(); } };
  box.addEventListener("click", (event) => { if (event.target === box || event.target.closest("[data-lightbox-close]")) close(); });
  document.addEventListener("keydown", onKey, true);
  document.body.append(box);
  box.querySelector("[data-lightbox-close]").focus();
}

function bindNoteImages() {
  if (!$("#note-form")) return;
  bindPendingImages({ input: $("#note-images"), previews: $("#note-previews"), hint: $("#note-images-hint"), submit: $('#note-form [type="submit"]'), images: () => state.noteImages });
  bindNoteGallery($("#app"), "class", () => state.classNotes, refresh);
}

/* Баримтын тэмдэглэл: баримтын агуулга, төлөвийг өөрчлөхгүй, зөвхөн багшид харагдана. */
const docNoteTime = (value) => new Date(value).toLocaleString("mn-MN", { year: "numeric", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });

function docNoteList() {
  const { notes, doc } = state.docNote;
  if (!notes.length) return `<div class="empty-state compact"><span>${icon("book", 22)}</span><p>Энэ баримтад тэмдэглэл алга. Хийсэн ажил, нотлох зургаа энд хадгалаарай.</p></div>`;
  return `<ol class="note-list doc-note-list">${notes.map((note) => `<li class="note-card" style="--note:#2a63c4"><div class="note-head"><time>${docNoteTime(note.created_at)}</time><button type="button" class="icon-button" title="Тэмдэглэл устгах" data-delete-doc-note="${note.id}">${icon("close", 14)}</button></div>${note.body ? `<p>${esc(note.body)}</p>` : ""}${noteGallery(note, "document", doc.title)}</li>`).join("")}</ol>`;
}

function docNotesModal() {
  const { doc, images, body } = state.docNote;
  return `<div class="modal-backdrop" data-action="backdrop-close"><section class="dialog doc-notes-dialog" role="dialog" aria-modal="true" aria-labelledby="doc-notes-title"><header class="dialog-header"><div><span class="eyebrow">БАРИМТЫН ТЭМДЭГЛЭЛ</span><h2 id="doc-notes-title">${esc(doc.title)}</h2></div><div class="dialog-head-meta">${statusBadge(doc.status)}<button type="button" class="icon-button" title="Хаах" data-action="close-modal">${icon("close")}</button></div></header><div class="doc-notes-body"><form id="doc-note-form" class="note-form"><label class="field-label">Шинэ тэмдэглэл<textarea name="body" rows="4" maxlength="4000" placeholder="Юу хийсэн, юуг анхаарах, дараа юу засах вэ...">${esc(body)}</textarea></label><div class="note-attach"><label class="button button-outline note-attach-pick">${icon("image", 16)} Зураг хавсаргах<input id="doc-note-images" class="visually-hidden" type="file" accept="image/png,image/jpeg,image/webp" multiple /></label><small id="doc-note-hint">${noteImagesHint(images)}</small></div><div id="doc-note-previews" class="note-previews">${notePreviews(images)}</div><div class="privacy-hint">${icon("shield", 14)} Тэмдэглэл, зургийг зөвхөн та харна; удирдлагад илгээгдэхгүй. Сурагчтай зургийг зөвшөөрөлтэй оруулаарай.</div><button class="button button-primary" type="submit">${icon("plus", 16)} Тэмдэглэл хадгалах</button></form><section><h3 class="doc-notes-heading">Хадгалсан тэмдэглэл <span id="doc-note-total">${state.docNote.notes.length}</span></h3><div id="doc-note-list">${docNoteList()}</div></section></div></section></div>`;
}

async function openDocNotes(id) {
  try {
    const doc = state.docs.find((item) => item.id === id) || await api(`/api/documents/${id}`);
    const notes = await api(`/api/documents/${id}/notes`);
    // Хадгалаагүй ноорог тэмдэглэл тухайн баримтдаа үлдэнэ.
    state.docNote = state.docNote.doc?.id === id ? { ...state.docNote, doc, notes } : { doc, notes, images: [], body: "" };
    setModal(docNotesModal());
    bindDocNotes();
  } catch (error) { toast(error.message, "error"); }
}

async function refreshDocNotes() {
  const { doc } = state.docNote;
  const notes = await api(`/api/documents/${doc.id}/notes`);
  if (state.docNote.doc?.id === doc.id) state.docNote.notes = notes;
  const item = state.docs.find((entry) => entry.id === doc.id);
  if (item) item.note_count = notes.length;
  document.querySelectorAll(`[data-doc-notes="${doc.id}"] .doc-note-count`).forEach((node) => { node.textContent = notes.length; node.hidden = !notes.length; });
  if (!$("#doc-note-list") || state.docNote.doc?.id !== doc.id) return;
  $("#doc-note-list").innerHTML = docNoteList();
  $("#doc-note-total").textContent = notes.length;
  bindDocNoteList();
}

function bindDocNoteList() {
  const root = $("#doc-note-list");
  bindNoteGallery(root, "document", () => state.docNote.notes, refreshDocNotes);
  root.querySelectorAll("[data-delete-doc-note]").forEach((button) => button.addEventListener("click", async () => {
    if (!confirm("Энэ тэмдэглэлийг зурагтай нь устгах уу?")) return;
    try { await api(`/api/document-notes/${button.dataset.deleteDocNote}`, { method: "DELETE" }); toast("Тэмдэглэл устгагдлаа."); await refreshDocNotes(); }
    catch (error) { toast(error.message, "error"); }
  }));
}

function bindDocNotes() {
  const form = $("#doc-note-form"), submit = form.querySelector('[type="submit"]');
  form.addEventListener("input", (event) => { if (event.target.name === "body") state.docNote.body = event.target.value; });
  form.addEventListener("submit", submitDocNote);
  bindPendingImages({ input: $("#doc-note-images"), previews: $("#doc-note-previews"), hint: $("#doc-note-hint"), submit, images: () => state.docNote.images });
  bindDocNoteList();
}

async function submitDocNote(event) {
  event.preventDefault();
  const form = event.currentTarget, button = form.querySelector('[type="submit"]');
  const { doc, images } = state.docNote, body = form.elements.body.value.trim();
  if (!body && !images.length) { toast("Тэмдэглэл бичих эсвэл зураг хавсаргана уу.", "error"); return; }
  button.disabled = true;
  try {
    const note = await api(`/api/documents/${doc.id}/notes`, jsonBody("POST", { body, with_images: images.length > 0 }));
    const saved = await uploadNoteImages("document", note.id, images);
    if (!body && !saved) { await api(`/api/document-notes/${note.id}`, { method: "DELETE" }); return; }
    state.docNote.images = []; state.docNote.body = "";
    form.reset(); form.elements.body.value = "";
    $("#doc-note-previews").innerHTML = ""; $("#doc-note-hint").textContent = noteImagesHint([]);
    toast(saved ? `Тэмдэглэл ${saved} зурагтай хадгалагдлаа.` : "Тэмдэглэл хадгалагдлаа.");
    await refreshDocNotes();
  } catch (error) { toast(error.message, "error"); }
  finally { button.disabled = false; }
}

document.addEventListener("click", (event) => {
  const button = event.target.closest?.("[data-doc-notes]");
  if (button) openDocNotes(Number(button.dataset.docNotes));
});

async function submitNote(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const values = Object.fromEntries(new FormData(form).entries());
  const button = form.querySelector('[type="submit"]');
  button.disabled = true;
  try {
    const note = await api("/api/class-notes", jsonBody("POST", values));
    const images = state.noteImages;
    state.noteImages = [];
    const saved = await uploadNoteImages("class", note.id, images);
    toast(saved ? `Ангийн тэмдэглэл ${saved} зурагтай хадгалагдлаа.` : "Ангийн тэмдэглэл хадгалагдлаа.");
    await refresh();
  }
  catch (error) { toast(error.message, "error"); }
  finally { button.disabled = false; }
}

const SCHOOL_VALUES = [
  ["heart", "Эрүүл", "Эрүүл мэндийг дэмжсэн орчин", "health"],
  ["shield", "Аюулгүй", "Хүүхэд хамгааллын баталгаат", "safe"],
  ["leaf", "Ногоон", "Байгальд ээлтэй сургууль", "green"],
  ["spark", "Ухаалаг", "AI Native School, ухаалаг цахим анги", "smart"],
  ["access", "Хүртээмжтэй", "Хүүхэд бүрт нээлттэй", "access"],
];
const VALUE_INFO = {
  award: { icon: "leaf", title: "Ногоон жишиг сургууль", text: "2026–2027 оны хичээлийн жилийн 9-р сарын 1-нд манай сургууль улсын хэмжээнд Ногоон жишиг сургууль боллоо. Нарны эрчим хүч, ногоон байгууламж, хог хаягдлын ангилалтаар бусдад үлгэр жишээ үзүүлнэ." },
  health: { icon: "heart", title: "Эрүүл", text: "Хүүхэд бүрт эрүүл зөв дадлыг хэвшүүлнэ: эрүүл хооллолт, хөдөлгөөн, ариун цэвэр, сэтгэл санааны сайн сайхныг дэмжинэ." },
  safe: { icon: "shield", title: "Аюулгүй", text: "Хүүхэд хамгааллын баталгаатай, гэмтэл осол, дарамт, хүчирхийллээс ангид, хүүхэд бүр өөрийгөө аюулгүй гэж мэдэрдэг орчныг бүрдүүлнэ." },
  green: { icon: "leaf", title: "Ногоон", text: "Хог хаягдлаа ангилж, нарны эрчим хүч ашиглаж, ногоон байгууламжаа арчилснаар байгальд ээлтэй сэтгэлгээг төлөвшүүлнэ." },
  smart: { icon: "spark", title: "Ухаалаг · AI Native School", text: "Манай сургууль 2026–2027 оны хичээлийн жилд «AI Native School» төсөлд улсын хэмжээнд хамрагдсан 4 сургуулийн нэг боллоо.", points: ["AI Asia Academy-ийн сургалтад 30 багш хамрагдаж, хиймэл оюуны мэдлэг, хэрэглээ, ёс зүй, аюулгүй байдлаар мэргэшсэн.", "Сурагчдад «Хиймэл оюун ухааны суурь мэдлэг, чадвар олгох нэгдсэн сургалт»-ыг хичээлээр дамжуулан хэрэгжүүлж байна.", "Сурагчид AI-г зөв зохистой, ёс зүйтэй, аюулгүй ашиглах суурь чадвар эзэмшинэ.", "Мобикомын хөрөнгө оруулалтаар Ухаалаг цахим ангитай."] },
  access: { icon: "access", title: "Хүртээмжтэй", text: "Хүүхэд бүрийн онцлог, хэрэгцээг харгалзан, бүх хүүхдэд суралцах тэгш боломжийг олгоно." },
};

function closeValueInfo() {
  $("#value-popover")?.remove();
  document.querySelectorAll("[data-value-info].open").forEach((item) => { item.classList.remove("open"); item.setAttribute("aria-expanded", "false"); });
}

function showValueInfo(target) {
  const wasOpen = target.classList.contains("open");
  closeValueInfo();
  const key = target.dataset.valueInfo;
  const info = VALUE_INFO[key];
  if (!info || wasOpen) return;
  const pop = document.createElement("div");
  pop.id = "value-popover"; pop.className = `value-popover value-${key}`; pop.setAttribute("role", "dialog"); pop.setAttribute("aria-label", info.title);
  pop.innerHTML = `<div class="value-popover-body"><div class="value-popover-head"><span class="value-icon">${icon(info.icon, 16)}</span><strong>${info.title}</strong><button type="button" class="icon-button" data-close-value title="Хаах">${icon("close", 14)}</button></div><p>${info.text}</p>${info.points ? `<ul>${info.points.map((point) => `<li>${point}</li>`).join("")}</ul>` : ""}</div>`;
  if (info.points) pop.classList.add("wide");
  document.body.appendChild(pop);
  const rect = target.getBoundingClientRect();
  const width = pop.offsetWidth, height = pop.offsetHeight;
  const left = Math.min(Math.max(12, rect.left + rect.width / 2 - width / 2), window.innerWidth - width - 12);
  const spaceBelow = window.innerHeight - rect.bottom - 22, spaceAbove = rect.top - 22;
  const below = height <= spaceBelow || spaceBelow >= spaceAbove;
  const room = Math.max(below ? spaceBelow : spaceAbove, 160);
  pop.querySelector(".value-popover-body").style.maxHeight = `${room - 30}px`;
  pop.style.left = `${left}px`;
  pop.style.top = `${below ? rect.bottom + 10 : Math.max(12, rect.top - Math.min(height, room) - 10)}px`;
  pop.style.setProperty("--arrow", `${rect.left + rect.width / 2 - left}px`);
  pop.classList.add(below ? "below" : "above");
  target.classList.add("open"); target.setAttribute("aria-expanded", "true");
}

document.addEventListener("click", (event) => {
  const trigger = event.target.closest("[data-value-info]");
  if (trigger) { event.preventDefault(); showValueInfo(trigger); return; }
  if (event.target.closest("[data-close-value]") || !event.target.closest("#value-popover")) closeValueInfo();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeValueInfo();
  const trigger = event.target.closest?.("[data-value-info]");
  if (trigger && (event.key === "Enter" || event.key === " ")) { event.preventDefault(); showValueInfo(trigger); }
});
window.addEventListener("resize", closeValueInfo);
window.addEventListener("scroll", closeValueInfo, true);

const GREEN_AWARD = { title: "Ногоон жишиг сургууль", detail: "2026–2027 оны хичээлийн жилийн 9-р сарын 1-нд улсын хэмжээнд Ногоон жишиг сургууль болов." };
const SCHOOL_IDENTITY = {
  motto: "Хүүхэд бүрийн хөгжлийн төлөө хамтдаа",
  vision: "Хүүхэд бүрийн хүсэл зорилгыг дэмжсэн, эрүүл зөв дадлыг хэвшүүлдэг, цахим орчинтой ногоон сургууль болно.",
  mission: "Эх хэл, үндэсний бичиг, монгол өв соёлоо дээдэлсэн, эх орныхоо төлөө сэтгэлтэй, хүнлэг иргэнийг бэлтгэнэ.",
};

function identityStrip() {
  return `<section class="identity-strip"><article class="identity-motto"><span class="eyebrow">БИДНИЙ УРИА</span><strong>«${SCHOOL_IDENTITY.motto}»</strong></article><article><span class="identity-icon vision">${icon("spark", 16)}</span><div><span class="eyebrow">АЛСЫН ХАРАА</span><p>${SCHOOL_IDENTITY.vision}</p></div></article><article><span class="identity-icon mission">${icon("heart", 16)}</span><div><span class="eyebrow">ЭРХЭМ ЗОРИЛГО</span><p>${SCHOOL_IDENTITY.mission}</p></div></article></section>`;
}

function aboutModal() {
  return `<div class="modal-backdrop" data-action="backdrop-close"><section class="dialog about-dialog" role="dialog" aria-modal="true" aria-labelledby="about-title"><header class="about-hero"><img src="/school-logo.jpg" alt="57-р сургуулийн лого" /><div><span class="eyebrow">НИЙСЛЭЛИЙН ЕРӨНХИЙ БОЛОВСРОЛЫН 57-Р СУРГУУЛЬ</span><h2 id="about-title">«${SCHOOL_IDENTITY.motto}»</h2><p>Бидний уриа</p></div><button class="icon-button" title="Хаах" data-action="close-modal">${icon("close")}</button></header><div class="about-body"><article class="about-card about-vision"><span class="about-icon">${icon("spark", 20)}</span><div><span class="eyebrow">АЛСЫН ХАРАА</span><p>${SCHOOL_IDENTITY.vision}</p></div></article><article class="about-card about-mission"><span class="about-icon">${icon("heart", 20)}</span><div><span class="eyebrow">ЭРХЭМ ЗОРИЛГО</span><p>${SCHOOL_IDENTITY.mission}</p></div></article><div class="about-values"><span class="eyebrow">ҮНЭТ ЗҮЙЛС</span><ul>${SCHOOL_VALUES.map(([symbol, name, hint, tone]) => `<li class="value-${tone}"><span class="value-icon">${icon(symbol, 16)}</span><span><strong>${name}</strong><small>${hint}</small></span></li>`).join("")}</ul></div><div class="about-award">${icon("leaf", 18)}<span><strong>${GREEN_AWARD.title}</strong> · ${GREEN_AWARD.detail}</span></div></div></section></div>`;
}

function valuesBanner(variant = "page") {
  const pillars = SCHOOL_VALUES.map(([symbol, name, hint, tone]) => `<li class="value-pillar value-${tone}" data-value-info="${tone}" role="button" tabindex="0" aria-expanded="false"><span class="value-icon">${icon(symbol, variant === "story" ? 18 : 20)}</span><span><strong>${name}</strong>${variant === "story" ? "" : `<small>${hint}</small>`}</span></li>`).join("");
  if (variant === "story") return `<div class="story-values"><div class="green-award-chip" data-value-info="award" role="button" tabindex="0" aria-expanded="false">${icon("award", 16)}<span><strong>${GREEN_AWARD.title}</strong><small>Улсын хэмжээнд · 2026.09.01</small></span></div><ul class="value-pillars compact">${pillars}</ul></div>`;
  return `<section class="values-banner"><div class="values-award"><span class="award-medal">${icon("leaf", 26)}</span><div><span class="eyebrow">УЛСЫН ХЭМЖЭЭНД · 2026.09.01</span><h2>${GREEN_AWARD.title}</h2><p>${GREEN_AWARD.detail}</p><span class="school-photo-tag">${icon("leaf", 13)} Нарны эрчим хүчтэй сургууль</span></div></div><ul class="value-pillars">${pillars}</ul></section>`;
}

// Сургуулийн ашигладаг гадаад систем: шинэ таб дээр нээгдэнэ, нэвтрэх мэдээлэл дамжуулахгүй.
const EXTERNAL_SYSTEMS = [
  { name: "eSchool", mark: "e", logo: "/eschool-logo.png", url: "https://lxp.eschool.mn/login" },
];

const EXTERNAL_AI = [
  { key: "claude", name: "Claude", by: "Anthropic", url: "https://claude.ai/new", prefill: (prompt) => `https://claude.ai/new?q=${encodeURIComponent(prompt)}` },
  { key: "gemini", name: "Gemini", by: "Google", url: "https://gemini.google.com/app", prefill: null },
];

function externalPrompt() {
  const notes = ($("#assistant-notes")?.value || "").trim();
  const action = $("#assistant-action")?.value || "Тайлан боловсруулах";
  if (!notes) return "";
  return `Чи Монголын ерөнхий боловсролын сургуулийн багшид туслах туслах. «${action}» ажлыг доорх тэмдэглэл дээр үндэслэн албан бичгийн найруулгатай, Зорилго / Хэрэгжүүлсэн ажил / Хүрсэн үр дүн / Нотлох баримт / Дараагийн арга хэмжээ гэсэн бүтэцтэй боловсруулж өгнө үү. Мэдээлэл дутуу бол зохиохгүй, юу тодруулахыг заа.

Тэмдэглэл:
${notes}`;
}

async function openExternalAI(key) {
  const tool = EXTERNAL_AI.find((item) => item.key === key);
  if (!tool) return;
  const prompt = externalPrompt();
  let url = tool.url;
  if (prompt) {
    try { await navigator.clipboard.writeText(prompt); } catch {}
    if (tool.prefill) url = tool.prefill(prompt);
    toast(tool.prefill ? `${tool.name} нээгдэж, тэмдэглэл асуулт болж орлоо. Мөн санах ойд хуулсан.` : `Асуултыг санах ойд хууллаа. ${tool.name} дээр Ctrl+V дарж оруулна уу.`, "info");
  }
  window.open(url, "_blank", "noopener,noreferrer");
}

function externalAIPanel() {
  return `<section class="panel external-ai"><div class="panel-heading"><div><span class="eyebrow">ГАДААД AI ҮЙЛЧИЛГЭЭ</span><h3>Claude болон Gemini руу шууд орох</h3></div></div><p class="external-ai-note">Доорх «Ажлын тэмдэглэл» талбарт бичсэн зүйлийг асуулт болгон хамт дамжуулна. Хоосон бол зөвхөн тухайн үйлчилгээг шинэ цонхонд нээнэ.</p><div class="external-ai-grid">${EXTERNAL_AI.map((tool) => `<button type="button" class="external-ai-card ext-${tool.key}" data-external-ai="${tool.key}"><span class="external-ai-mark">${tool.name.slice(0, 1)}</span><span><strong>${tool.name}</strong><small>${tool.by} · шинэ цонхонд нээгдэнэ</small></span>${icon("arrow", 16)}</button>`).join("")}</div><div class="privacy-hint">${icon("shield", 14)} Гадаад үйлчилгээ рүү сурагчийн нэр, хувийн мэдээлэл бүү оруулаарай. Хариултыг нягталж байж ашиглана.</div></section>`;
}

const INFO_TOPICS = {
  teacher: [
    ["due", "Хугацаа дөхсөн баримт", "clock"], ["overdue", "Хугацаа хэтэрсэн", "alert"], ["revision", "Засварт буцсан баримт", "alert"], ["review", "Хянагдаж буй баримт", "clock"],
    ["approved", "Баталгаажсан баримт", "check"], ["homeroom", "Даасан ангийн тойм", "users"], ["types", "Баримтын төрлөөр", "grid"], ["templates", "Баримтын бүтэц, зөвлөмж", "book"], ["howto", "Системийг ашиглах заавар", "spark"],
  ],
  director: [
    ["types", "Баримтын төрлөөр", "file"], ["departments", "Тэнхимийн гүйцэтгэл", "grid"], ["teachers", "Багш бүрийн явц", "users"], ["overdue", "Хугацаа хэтэрсэн", "alert"], ["howto", "Системийг ашиглах заавар", "spark"],
  ],
  admin: [
    ["queue", "Хянах дараалал", "clock"], ["overdue", "Хугацаа хэтэрсэн", "alert"], ["revision", "Засварт буцаасан", "alert"], ["teachers", "Багш бүрийн явц", "users"],
    ["types", "Баримтын төрлөөр", "file"], ["approved", "Баталгаажсан баримт", "check"], ["templates", "Баримтын бүтэц, зөвлөмж", "book"], ["howto", "Системийг ашиглах заавар", "spark"],
  ],
};
const INFO_KEYWORDS = [
  ["overdue", ["хэтэрсэн", "хоцорсон", "хоцорч"]], ["revision", ["засвар", "буцсан", "буцаасан", "санал"]], ["approved", ["баталгаажсан", "батлагдсан", "баталсан"]],
  ["queue", ["хянах", "дараалал", "хүлээгдэж"]], ["review", ["хянагдаж", "илгээсэн", "хүлээгдэж"]], ["due", ["дөхсөн", "хугацаа", "дуусах", "удахгүй", "хэзээ"]],
  ["homeroom", ["даасан", "анги", "сурагч"]], ["teachers", ["багш бүр", "багш нар", "багшийн явц"]], ["departments", ["тэнхим"]], ["types", ["төрөл", "статистик", "хэдэн", "тоо"]],
  ["templates", ["загвар", "бүтэц", "зөвлөмж", "яаж бичих", "агуулга"]], ["howto", ["заавар", "яаж", "хэрхэн", "оруулах", "илгээх", "ашиглах"]],
];
const DOC_GUIDES = [
  ["Багшийн үйл ажиллагааны төлөвлөгөө", "Зорилго, зорилт · Хэрэгжүүлэх ажил, хугацаа · Хариуцагч, хамтрагч · Хүлээгдэж буй үр дүн · Үнэлэх шалгуур"],
  ["Жилийн төлөвлөгөө", "Хөтөлбөр хэрэгжүүлэх төлөвлөгөө: хичээлийн жилийн бүх сэдэв, нэгж · Цагийн хуваарь · Үнэлгээний хугацаа"],
  ["Улирлын төлөвлөгөө", "Жилийн төлөвлөгөөг улирлаар задалсан хэлбэр: улирлын сэдэв, нэгж · Цагийн хуваарь · Үнэлгээний хугацаа"],
  ["Сарын төлөвлөгөө", "Сарын зорилго · Долоо хоног бүрийн ажил · Арга хэмжээ, хугацаа · Хяналт, тайлагнал"],
  ["Нэгж хичээлийн төлөвлөгөө", "Нэг бүлэг сэдвийн зорилго · Суралцахуйн үр дүн · Үнэлгээ · Цагийн хуваарилалт"],
  ["Ээлжит хичээлийн төлөвлөгөө", "Өдөр тутмын нэг цагийн хичээлийн зорилго · Үйл ажиллагаа · Арга зүй · Хэрэглэгдэхүүн · Үнэлгээ"],
  ["Ялгаатай / ганцаарчилсан сургалтын төлөвлөгөө", "Хоцрогдолтой, онцгой хэрэгцээтэй эсвэл авъяаслаг сурагчдад зориулна · Сурагчийн хэрэгцээ · Зорилго · Арга зүй · Ахицын үнэлгээ"],
  ["Дугуйлан, секцийн төлөвлөгөө", "Сонгон болон хичээлээс гадуурх сургалтад зориулна · Зорилго · Сэдэв, хуваарь · Оролцогчид · Хүлээгдэж буй үр дүн"],
  ["Улирлын тайлан", "Хөтөлбөрийн биелэлт · Сурагчдын амжилт · Сургалтын чанар"],
  ["Хагас жилийн тайлан", "Эхний хагас жилийн хөтөлбөрийн биелэлт · Сурагчдын амжилт · Чанар · Цаашдын арга хэмжээ"],
  ["Жилийн эцсийн тайлан", "Бүх ажлын нэгдсэн дүгнэлт · Хөтөлбөрийн биелэлт · Сурагчдын амжилт, чанар · Дараа жилийн зорилт"],
  ["Үйл ажиллагааны тайлан", "Зорилго · Хэрэгжүүлсэн ажил · Хүрсэн үр дүн (тоо баримттай) · Нотлох баримт · Дараагийн арга хэмжээ"],
  ["Ангийн ажлын тайлан", "Ангийн бүрэлдэхүүн · Хийсэн ажил · Сурагчдын ахиц · Эцэг эхтэй хамтарсан ажил · Цаашдын төлөвлөгөө"],
  ["Хурлын тэмдэглэл", "Огноо, байршил · Оролцогчдын тоо · Хэлэлцсэн асуудал · Гаргасан шийдвэр · Хариуцагч, хугацаа"],
];

function infoTopicFromQuestion(question) {
  const text = question.toLowerCase();
  const allowed = INFO_TOPICS[infoRole()].map(([key]) => key);
  return INFO_KEYWORDS.find(([key, words]) => allowed.includes(key) && words.some((word) => text.includes(word)))?.[0] || "";
}

function infoDocList(docs, empty, extra = () => "") {
  if (!docs.length) return `<p class="info-empty">${icon("check", 15)} ${empty}</p>`;
  const isTeacher = state.user.role === "teacher";
  return `<ul class="info-list">${docs.map((doc) => `<li><button class="table-title" data-open-doc="${doc.id}">${esc(doc.title)}</button><small>${isTeacher ? "" : `${esc(doc.teacher_name)} · `}${esc(doc.document_type)} · ${fmtDate(doc.deadline)}</small>${statusBadge(doc.status)}${extra(doc)}</li>`).join("")}</ul>`;
}

function infoCounts(rows) {
  return `<div class="info-bars">${rows.map(([label, total, done]) => { const percent = total ? Math.round(done / total * 100) : 0; return `<div class="type-row"><div><span>${esc(label)}</span><strong>${done}/${total} · ${percent}%</strong></div><div class="bar-track"><span style="width:${percent}%"></span></div></div>`; }).join("")}</div>`;
}

function groupCounts(docs, key) {
  const groups = new Map();
  docs.forEach((doc) => { const name = doc[key] || "Тодорхойгүй"; const item = groups.get(name) || [name, 0, 0]; item[1] += 1; if (doc.status === "Баталгаажсан") item[2] += 1; groups.set(name, item); });
  return [...groups.values()].sort((a, b) => b[1] - a[1]);
}

const infoRole = () => state.user.role === "teacher" ? "teacher" : isDirector() ? "director" : "admin";

function directorInfoAnswer(topic) {
  const stats = state.stats || { total: 0, overdue: 0, by_type: [], departments: [], teacher_progress: [] };
  const progress = stats.teacher_progress || [];
  const bars = (rows, empty = "Баримт алга.") => rows.length ? infoCounts(rows) : `<p class="info-empty">${empty}</p>`;
  const answers = {
    types: () => ["Баримтын төрлөөр", "Баталгаажсан / нийт", bars(stats.by_type.map((row) => [row.document_type, row.total, row.approved]))],
    departments: () => ["Тэнхимийн гүйцэтгэл", "Баталгаажсан / нийт", bars(stats.departments.map((row) => [row.department || "Тодорхойгүй", row.total, row.approved]))],
    teachers: () => ["Багш бүрийн явц", `${progress.length} багш`, bars(progress.map((row) => [row.teacher_name, row.total, row.done]))],
    overdue: () => ["Хугацаа хэтэрсэн баримт", `${stats.overdue} баримт`, bars(progress.filter((row) => row.late).map((row) => [`${row.teacher_name} · ${row.late} хоцорсон`, row.total, row.done]), "Хугацаа хэтэрсэн баримт алга.")],
    howto: () => ["Системийг ашиглах заавар", "Захиралд", `<ol class="info-steps">${["«Ерөнхий тойм» хуудаснаас сургуулийн нэгдсэн үзүүлэлт, багш бүрийн явцыг харна.", "«Баримтын сан» хэсэгт баримтын гүйцэтгэл төрөл, төлөв, тэнхимээр нэгдсэн тоогоор харагдана.", "Баримт тус бүрийг хянах, баталгаажуулах ажлыг сургалтын менежер гүйцэтгэнэ."].map((step) => `<li>${esc(step)}</li>`).join("")}</ol>`],
  };
  const [title, meta, body] = (answers[topic] || answers.howto)();
  return `<article class="info-answer"><header><strong>${esc(title)}</strong><span>${esc(meta)}</span></header>${body}<footer>${icon("shield", 13)} Системд бүртгэгдсэн өгөгдлөөс нэгтгэн тооцов.</footer></article>`;
}

function infoAnswer(topic) {
  if (isDirector()) return directorInfoAnswer(topic);
  const docs = state.docs;
  const today = new Date().toISOString().slice(0, 10);
  const week = new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10);
  const open = docs.filter((doc) => doc.status !== "Баталгаажсан");
  const byDeadline = (a, b) => (a.deadline || "9999").localeCompare(b.deadline || "9999");
  const isTeacher = state.user.role === "teacher";
  const answers = {
    due: () => { const list = open.filter((doc) => doc.deadline && doc.deadline >= today && doc.deadline <= week).sort(byDeadline); return ["Ойрын 7 хоногт хугацаа дуусах баримт", `${list.length} баримт`, infoDocList(list, "Ойрын 7 хоногт хугацаа дуусах баримт алга.")]; },
    overdue: () => { const list = open.filter((doc) => doc.deadline && doc.deadline < today).sort(byDeadline); return ["Хугацаа хэтэрсэн баримт", `${list.length} баримт`, infoDocList(list, "Хугацаа хэтэрсэн баримт алга.")]; },
    revision: () => { const list = docs.filter((doc) => doc.status === "Засвар шаардлагатай"); return ["Засвар шаардлагатай баримт", `${list.length} баримт`, infoDocList(list, "Засварт буцсан баримт алга.", (doc) => doc.feedback ? `<p class="info-feedback">${icon("alert", 13)} ${esc(doc.feedback)}</p>` : "")]; },
    review: () => { const list = docs.filter((doc) => ["Илгээсэн", "Хянаж байгаа"].includes(doc.status)); return ["Удирдлагын хяналтад байгаа баримт", `${list.length} баримт`, infoDocList(list, "Хяналтад байгаа баримт алга.")]; },
    queue: () => { const list = docs.filter((doc) => ["Илгээсэн", "Хянаж байгаа"].includes(doc.status)).sort(byDeadline); return ["Хянах дараалал", `${list.length} баримт шийдвэр хүлээж байна`, infoDocList(list, "Хянах баримт алга.")]; },
    approved: () => { const list = docs.filter((doc) => doc.status === "Баталгаажсан").sort((a, b) => (b.approved_at || "").localeCompare(a.approved_at || "")); return ["Баталгаажсан баримт", `${list.length} / ${docs.length} баримт`, infoDocList(list, "Баталгаажсан баримт хараахан алга.")]; },
    homeroom: () => {
      const homeroom = state.user.homeroom_class;
      if (!homeroom) return ["Даасан анги", "Бүртгэгдээгүй", `<p class="info-empty">Даасан анги бүртгэгдээгүй. Системийн администраторт хандана уу.</p>`];
      const list = docs.filter((doc) => (doc.class_name || "").trim().toLowerCase() === homeroom.trim().toLowerCase());
      return [`${homeroom} ангийн тойм`, `${state.user.student_count || 0} сурагч · ${list.length} баримт`, infoCounts([[`${homeroom} ангийн баримт`, list.length, list.filter((doc) => doc.status === "Баталгаажсан").length]]) + infoDocList(list, "Энэ ангитай холбоотой баримт алга.")];
    },
    types: () => ["Баримтын төрлөөр", "Баталгаажсан / нийт", docs.length ? infoCounts(groupCounts(docs, "document_type")) : `<p class="info-empty">Баримт алга.</p>`],
    teachers: () => ["Багш бүрийн явц", `${new Set(docs.map((doc) => doc.teacher_id)).size} багш`, docs.length ? infoCounts(groupCounts(docs, "teacher_name")) : `<p class="info-empty">Баримт алга.</p>`],
    departments: () => ["Тэнхимийн гүйцэтгэл", "Баталгаажсан / нийт", docs.length ? infoCounts(groupCounts(docs, "department")) : `<p class="info-empty">Баримт алга.</p>`],
    templates: () => ["Баримтын бүтэц, зөвлөмж", "Баримт бүрт байх ёстой хэсгүүд", `<dl class="info-guides">${docGuides().map(([type, parts]) => `<div><dt>${esc(type)}</dt><dd>${esc(parts)}</dd></div>`).join("")}</dl>`],
    howto: () => ["Системийг ашиглах заавар", isTeacher ? "Багшид" : "Удирдлагад", `<ol class="info-steps">${(isTeacher ? [
      "Бэлэн файлтай төлөвлөгөөг «Миний баримтууд» → «Төлөвлөгөө файлаар оруулах» хэсгээс нэрээ сонгож, файлаа хавсаргаад илгээнэ.",
      "Системд шууд бичих бол «Шинэ баримт үүсгэх» дарж, хэсэг бүрийг бөглөөд «Илгээх» товч дарна. Ноорог автоматаар хадгалагдана.",
      "Удирдлага засварт буцаавал баримтын дээд хэсэгт санал нь харагдана. Засаад дахин илгээнэ.",
      "Баталгаажсан баримтыг DOCX болон PDF хэлбэрээр татаж авна.",
      "Хавсралт тус бүр 2 МБ хүртэл байна. Сурагчийг таних мэдээлэл оруулахгүй.",
    ] : [
      "«Баримтын сан» эсвэл тойм хуудасны «Хянах» товчоор илгээсэн баримтыг нээнэ.",
      "Хавсаргасан файлыг татаж танилцаад «Баталгаажуулах» эсвэл «Засварт буцаах» (тайлбартай) товч дарна.",
      "«Үүрэгт баримт үүсгэх» товчоор багшид хугацаатай баримт оноож болно.",
      "Шүүлтүүрээр төлөв, төрлөөр нь ялгаж, «CSV татах» товчоор тайлан гаргана.",
    ]).map((step) => `<li>${esc(step)}</li>`).join("")}</ol>`],
  };
  const [title, meta, body] = (answers[topic] || answers.howto)();
  return `<article class="info-answer"><header><strong>${esc(title)}</strong><span>${esc(meta)}</span></header>${body}<footer>${icon("shield", 13)} Системд бүртгэгдсэн өгөгдлөөс тооцов.</footer></article>`;
}

function infoPanel() {
  const topics = INFO_TOPICS[infoRole()];
  return `<section class="panel info-panel"><div class="panel-heading"><div><span class="eyebrow">МЭДЭЭЛЛИЙН ТУСЛАХ</span><h3>Юуны талаар мэдээлэл авах вэ?</h3></div></div><form id="info-ask" class="info-ask"><input id="info-question" placeholder="Жишээ: Хугацаа дөхсөн баримт байна уу?" aria-label="Асуулт" /><button class="button button-primary" type="submit">${icon("search", 16)} Асуух</button></form><div class="info-topics">${topics.map(([key, label, symbol], index) => `<button type="button" class="${index ? "" : "active"}" data-info-topic="${key}">${icon(symbol, 15)} ${label}</button>`).join("")}</div><div id="info-result">${infoAnswer(topics[0][0])}</div></section>`;
}

function showInfo(topic) {
  const result = $("#info-result");
  if (!result) return;
  result.innerHTML = infoAnswer(topic);
  document.querySelectorAll("[data-info-topic]").forEach((item) => item.classList.toggle("active", item.dataset.infoTopic === topic));
  bindInfoLinks(result);
}

function bindInfoLinks(root) {
  root.querySelectorAll("[data-open-doc]").forEach((button) => button.addEventListener("click", async (event) => {
    event.stopPropagation();
    try { const doc = await api(`/api/documents/${button.dataset.openDoc}`); state.modal = { docId: doc.id }; setModal(state.user.role === "teacher" ? editorModal(doc) : reviewModal(doc)); }
    catch (error) { toast(error.message, "error"); }
  }));
}

/* Хадгалсан өгөгдлөөс боловсруулах */
const isoDay = (day) => `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, "0")}-${String(day.getDate()).padStart(2, "0")}`;
function composePresets() {
  const now = new Date(), year = now.getFullYear(), month = now.getMonth();
  const schoolYear = month >= 8 ? year : year - 1;
  const range = (from, to) => [isoDay(from), isoDay(to)];
  return [
    ["month", "Энэ сар", range(new Date(year, month, 1), new Date(year, month + 1, 0))],
    ["previous", "Өнгөрсөн сар", range(new Date(year, month - 1, 1), new Date(year, month, 0))],
    ["next", "Дараагийн сар", range(new Date(year, month + 1, 1), new Date(year, month + 2, 0))],
    ["quarter", "Сүүлийн 3 сар", range(new Date(year, month - 2, 1), new Date(year, month + 1, 0))],
    ["year", "Хичээлийн жил", range(new Date(schoolYear, 8, 1), new Date(schoolYear + 1, 5, 30))],
  ];
}
function monthRange(text) {
  const match = String(text || "").match(/(20\d{2})\D{0,8}?(\d{1,2})\s*-?\s*р?\s*сар/i);
  if (match && match[2] >= 1 && match[2] <= 12) return [isoDay(new Date(match[1], match[2] - 1, 1)), isoDay(new Date(match[1], match[2], 0))];
  const english = String(text || "").match(/^([A-Za-z]+) (20\d{2})$/), date = english && new Date(`${english[1]} 1, ${english[2]}`);
  return date && !Number.isNaN(date.getTime()) ? [isoDay(date), isoDay(new Date(date.getFullYear(), date.getMonth() + 1, 0))] : composePresets()[0][2];
}
function composeState() {
  if (!state.compose) { const [from, to] = composePresets()[0][2]; state.compose = { document_type: "Үйл ажиллагааны тайлан", date_from: from, date_to: to, class_name: "", notes: "", include_demo: false, result: null }; }
  return state.compose;
}

function composePanel() {
  const form = composeState(), teacher = state.user.role === "teacher";
  const usedClasses = [...new Set([state.user.homeroom_class, ...state.docs.map((doc) => doc.class_name)].filter(Boolean))];
  return `<section class="panel compose-panel"><div class="panel-heading"><div><span class="eyebrow">ХАДГАЛСАН ӨГӨГДӨЛД ТУЛГУУРЛАСАН</span><h3>${teacher ? "Тайлан, төлөвлөгөө дэлгэрэнгүй боловсруулах" : "Багш нарын баримтаас нэгдсэн тайлан боловсруулах"}</h3></div></div>
  <p class="compose-intro">${teacher ? "Таны баримт, ангийн болон баримтын тэмдэглэл, зураг, хавсаргасан Word, Excel файл, сурагчийн тоо, хог хаягдлын мэдээг нэгтгэнэ. Албан бичгийн стандартаар (MNS 5140-2:2026) Word, Excel болгоно. Зохиосон мэдээлэл нэмэхгүй." : "Багш нарын илгээсэн баримтыг нэгтгэнэ. Багшийн ноорог, хувийн тэмдэглэл, зураг орохгүй."}</p>
  <form id="compose-form" class="compose-form">${teacher ? `<label class="field-label">Баримтын төрөл<select name="document_type">${allTypes().map((type) => `<option ${type === form.document_type ? "selected" : ""}>${esc(type)}</option>`).join("")}</select></label><label class="field-label">Анги (заавал биш)<input name="class_name" list="compose-classes" maxlength="40" value="${esc(form.class_name)}" placeholder="Бүх анги" /><datalist id="compose-classes">${usedClasses.map((item) => `<option value="${esc(item)}"></option>`).join("")}</datalist></label>` : ""}<label class="field-label">Эхлэх огноо<input type="date" name="date_from" value="${form.date_from}" required /></label><label class="field-label">Дуусах огноо<input type="date" name="date_to" value="${form.date_to}" required /></label>
  <div class="compose-presets" role="group" aria-label="Хугацаа сонгох">${composePresets().map(([key, label, [from, to]]) => `<button type="button" class="${from === form.date_from && to === form.date_to ? "active" : ""}" data-compose-preset="${key}">${label}</button>`).join("")}</div>
  ${teacher ? `<label class="field-label compose-wide">Нэмэлт тэмдэглэл (заавал биш)<textarea name="notes" rows="2" maxlength="4000" placeholder="Санд бүртгээгүй боловч оруулах зүйлээ бичнэ">${esc(form.notes)}</textarea></label>` : ""}
  <label class="compose-demo"><input type="checkbox" name="include_demo" ${form.include_demo ? "checked" : ""} /> <span>Демо баримтыг оруулах <small>Зөвхөн танилцуулгад. Зохиомол мэдээлэл тул ноорог «демо» тэмдэгтэй болно.</small></span></label>
  <button class="button button-primary compose-submit" type="submit">${icon("spark", 17)} Боловсруулах</button></form><div id="compose-result">${composeResult()}</div></section>`;
}

function composeResult() {
  const result = state.compose?.result;
  if (!result) return "";
  const teacher = state.user.role === "teacher", report = result.kind === "report";
  const table = result.table.length ? `<div class="compose-table"><strong>1 дүгээр хүснэгт · ${result.table.length} ажил</strong><div class="table-wrap"><table class="data-table"><thead><tr>${(report ? ["Д/Д", "ТӨЛӨВЛӨСӨН АЖИЛ", "ХУГАЦАА", "ХАРИУЦАХ ЭЗЭН", "БИЕЛЭЛТ", "ХОЛБОГДОХ ТЭМДЭГЛЭЛ"] : ["Д/Д", "ХИЙХ АЖИЛ", "ХУГАЦАА", "ХАМРАХ ХҮРЭЭ", "ХАРИУЦАХ ЭЗЭН", "ХҮРЭХ ҮР ДҮН"]).map((text) => `<th>${text}</th>`).join("")}<th></th></tr></thead><tbody>${result.table.map((row, index) => `<tr><td>${index + 1}</td><td>${esc(row.text)}</td><td>${esc(row.when)}</td>${report ? `<td>${esc(row.owner)}</td><td><input data-compose-done="${index}" list="compose-done" maxlength="300" value="${esc(row.done || "")}" placeholder="Бөглөх" aria-label="${index + 1}-р ажлын биелэлт" /></td><td>${esc(row.match || "—")}</td>` : `<td>${esc(row.scope)}</td><td>${esc(row.owner)}</td><td>${esc(row.result)}</td>`}<td><button type="button" class="icon-button" title="Мөр хасах" data-compose-row="${index}">${icon("close", 13)}</button></td></tr>`).join("")}</tbody></table></div><datalist id="compose-done"><option value="Биелсэн"></option><option value="Хэрэгжиж байгаа"></option><option value="Биелээгүй"></option></datalist></div>` : "";
  const photos = result.images.length ? `<div class="compose-photos"><strong>Илрүүлсэн зураг · ${result.images.length}</strong><small>Сонгосон зураг Word, Excel-ийн хавсралтад орно. Зураг дээрх бичгийг нягталж засна уу.</small><div>${result.images.map((item, index) => `<article><label><input type="checkbox" data-compose-use="${index}" ${item.use ? "checked" : ""} /> ${index + 1}-р зураг</label><button type="button" class="note-open" data-open-image="/api/${item.kind}-note-images/${item.id}" data-image-title="${esc(item.caption)}"><img src="/api/${item.kind}-note-images/${item.id}" alt="${esc(item.caption)}" loading="lazy" /></button><small>${esc(item.caption)}</small><textarea rows="2" maxlength="1000" data-compose-ocr="${index}" aria-label="Зураг дээрх бичиг" placeholder="${item.status === "read" ? "Бичиг олдсонгүй" : "Бичгийг уншаагүй"}">${esc(item.text)}</textarea></article>`).join("")}</div></div>` : "";
  const field = (key, label) => `<label class="field-label">${label}<input data-compose-signer="${key}" maxlength="120" value="${esc(result.signers[key] || "")}" /></label>`;
  return `<div class="compose-output"><div class="compose-output-head"><div><span class="eyebrow">БОЛОВСРУУЛСАН НООРОГ · MNS 5140-2:2026</span><h4>${esc(result.title)}</h4></div><div class="compose-actions"><button type="button" class="button button-quiet" data-compose-copy>${icon("file", 15)} Хуулах</button><button type="button" class="button button-primary" data-compose-file="docx">${icon("download", 15)} Word татах</button><button type="button" class="button button-primary" data-compose-file="xlsx">${icon("download", 15)} Excel татах</button>${teacher ? `<button type="button" class="button button-outline" data-compose-doc>${icon("check", 15)} Ноорог баримт болгох</button>` : ""}</div></div>
  <p class="compose-notice">${icon("shield", 15)} ${esc(result.notice)}</p>
  ${result.warnings.length ? `<ul class="compose-warnings">${result.warnings.map((text) => `<li>${icon("alert", 14)} <span>${esc(text)}</span></li>`).join("")}</ul>` : ""}
  ${result.missing.length ? `<p class="compose-missing">${icon("alert", 14)} Мэдээлэл дутуу хэсэг: <b>${result.missing.map(esc).join(", ")}</b>. Багш нөхөж бичнэ.</p>` : ""}
  <label class="field-label compose-section">Тэргүү<input data-compose-subject maxlength="300" value="${esc(result.subject)}" /></label>
  ${SECTIONS.map(([key]) => `<label class="field-label compose-section">${esc(result.labels[key])}<textarea data-compose-section="${key}" rows="${Math.min(18, Math.max(3, Math.ceil(result.content[key].split("\n").reduce((sum, line) => sum + Math.max(1, line.length / 120), 0)) + 1))}" maxlength="12000" placeholder="Санд мэдээлэл алга. Өөрөө бичнэ үү.">${esc(result.content[key])}</textarea></label>${key === "activities" ? table : ""}`).join("")}
  ${photos}
  <div class="compose-signers"><strong>Гарын үсэг</strong><div>${field("author_title", "Боловсруулсан: албан тушаал")}${field("author_name", "Нэр")}${field("approver_title", ["plan", "lesson"].includes(result.kind) ? "Батлах: албан тушаал" : "Хянасан: албан тушаал")}${field("approver_name", "Нэр")}</div></div>
  <details class="compose-sources" open><summary>${icon("book", 15)} Эх сурвалж <span>${result.sources.length}</span></summary>${result.sources.length ? `<ol>${result.sources.map((item) => `<li value="${item.n}"><b>${esc(item.kind)}</b> ${esc(item.title)}<small>${[item.date, item.note].filter(Boolean).map(esc).join(" · ")}</small>${item.demo ? `<em>ДЕМО</em>` : ""}</li>`).join("")}</ol>` : `<p>Сонгосон хугацаанд ашиглах мэдээлэл олдсонгүй.</p>`}</details></div>`;
}

// Баримт, Word файлд [1] дугаарын тайлал хамт очно.
const sourceLines = (result) => result.sources.map((item) => `[${item.n}] ${item.kind}: ${item.title}${item.date ? ` (${item.date})` : ""}${item.demo ? " — ДЕМО" : ""}`);
const tableLines = (result) => result.table.map((row, index) => `${index + 1}) ${[row.text, row.when, row.owner, result.kind === "report" ? row.done && `биелэлт: ${row.done}` : row.result && `хүрэх үр дүн: ${row.result}`].filter(Boolean).join("; ")}`);
// Сайтад хадгалах баримтад хүснэгт, эх сурвалжийг бичвэр хэлбэрээр оруулна.
function contentWithSources(result) {
  const join = (text, title, lines) => (lines.length ? [text, title, ...lines].filter(Boolean).join("\n") : text).slice(0, 12000);
  return { ...result.content, activities: join(result.content.activities, "1 дүгээр хүснэгт:", tableLines(result).map((line) => `– ${line}`)), evidence: join(result.content.evidence, "Үндэслэл болгосон баримт:", sourceLines(result).map((line) => `– ${line}`)) };
}

function bindCompose() {
  const form = $("#compose-form");
  if (!form) return;
  const keep = () => {
    const values = new FormData(form), current = composeState();
    for (const key of ["document_type", "class_name", "date_from", "date_to", "notes"]) if (values.has(key)) current[key] = values.get(key);
    current.include_demo = values.has("include_demo");
    form.querySelectorAll("[data-compose-preset]").forEach((button) => { const [, , [from, to]] = composePresets().find(([key]) => key === button.dataset.composePreset); button.classList.toggle("active", from === current.date_from && to === current.date_to); });
  };
  form.addEventListener("input", keep);
  form.querySelectorAll("[data-compose-preset]").forEach((button) => button.addEventListener("click", () => {
    const [, , [from, to]] = composePresets().find(([key]) => key === button.dataset.composePreset);
    form.elements.date_from.value = from; form.elements.date_to.value = to; keep();
  }));
  form.addEventListener("submit", async (event) => {
    event.preventDefault(); keep();
    const button = form.querySelector(".compose-submit"), original = button.innerHTML, { result: old, ...payload } = composeState();
    if (old?.edited && !confirm("Өмнөх ноорогт хийсэн засвар арилна. Дахин боловсруулах уу?")) return;
    button.disabled = true; button.innerHTML = `<span class="button-spinner"></span> Боловсруулж байна...`;
    try {
      state.compose.result = await api("/api/ai/compose", jsonBody("POST", payload));
      $("#compose-result").innerHTML = composeResult(); bindComposeResult();
      $("#compose-result").scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (error) { toast(error.message, "error"); }
    finally { button.disabled = false; button.innerHTML = original; }
  });
  bindComposeResult();
}

function bindComposeResult() {
  const result = state.compose?.result, root = $("#compose-result");
  if (!result || !root) return;
  root.querySelectorAll("[data-compose-section]").forEach((field) => field.addEventListener("input", () => { result.content[field.dataset.composeSection] = field.value; result.edited = true; }));
  root.querySelector("[data-compose-copy]").addEventListener("click", async () => {
    const text = [result.title, ...SECTIONS.map(([key]) => `${result.labels[key]}\n${result.content[key] || "—"}${key === "activities" && result.table.length ? `\n${tableLines(result).join("\n")}` : ""}`), `Эх сурвалж\n${sourceLines(result).join("\n")}`].join("\n\n");
    try { await navigator.clipboard.writeText(text); toast("Ноорог хуулагдлаа."); } catch { toast("Хуулж чадсангүй. Word татах товчийг ашиглана уу.", "error"); }
  });
  const touch = (selector, apply) => root.querySelectorAll(selector).forEach((field) => field.addEventListener("input", () => { apply(field); result.edited = true; }));
  touch("[data-compose-subject]", (field) => { result.subject = field.value; });
  touch("[data-compose-done]", (field) => { result.table[field.dataset.composeDone].done = field.value; });
  touch("[data-compose-use]", (field) => { result.images[field.dataset.composeUse].use = field.checked; });
  touch("[data-compose-ocr]", (field) => { result.images[field.dataset.composeOcr].text = field.value; });
  touch("[data-compose-signer]", (field) => { result.signers[field.dataset.composeSigner] = field.value; });
  root.querySelectorAll("[data-open-image]").forEach((button) => button.addEventListener("click", () => openLightbox(button)));
  root.querySelectorAll("[data-compose-row]").forEach((button) => button.addEventListener("click", () => {
    result.table.splice(Number(button.dataset.composeRow), 1); result.edited = true;
    result.content.activities = result.content.activities.replace(/\d+( ажлыг 1 дүгээр хүснэгтэд| ажил хийхээр төлөвлөсөн)/, `${result.table.length}$1`);
    root.innerHTML = composeResult(); bindComposeResult();
  }));
  root.querySelectorAll("[data-compose-file]").forEach((button) => button.addEventListener("click", async () => {
    const type = button.dataset.composeFile;
    button.disabled = true;
    try {
      const { kind, document_type, department, subject, content, table, signers, notes, sources, contains_demo } = result;
      const images = result.images.filter((item) => item.use).map(({ kind: imageKind, id, caption, text }) => ({ kind: imageKind, id, caption, text }));
      const response = await fetch(`/api/ai/export/${type}`, { ...jsonBody("POST", { kind, document_type, department, subject, content, table, signers, notes, sources, contains_demo, images }), headers: { "Content-Type": "application/json", "X-CSRF-Token": state.csrf }, credentials: "same-origin" });
      if (!response.ok) throw new Error((await response.json()).error);
      const url = URL.createObjectURL(await response.blob()), link = document.createElement("a");
      link.href = url; link.download = `${result.title.replace(/[\\/:*?"<>|]/g, "-")}.${type}`; document.body.append(link); link.click(); link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 2000);
      const blank = result.kind === "report" ? result.table.filter((row) => !row.done).length : 0;
      toast(blank ? `Файл татагдлаа. ${blank} ажлын «Биелэлт» хоосон байна.` : "Файл татагдлаа.", blank ? "info" : "success");
    } catch (error) { toast(error.message || "Файл үүсгэж чадсангүй.", "error"); }
    finally { button.disabled = false; }
  }));
  root.querySelector("[data-compose-doc]")?.addEventListener("click", () => {
    state.modal = { docId: null, composed: true, fictional: result.contains_demo };
    setModal(editorModal({ id: null, title: result.title.slice(0, 180), document_type: result.document_type, class_name: result.class_name, reporting_period: result.reporting_period, deadline: "", status: "Ноорог", content: contentWithSources(result), attachments: [], versions: [], feedback: "", fictional: result.contains_demo }, { missing: result.missing, aiNotice: result.notice }));
  });
}

// Баримтын цонхон дотор: сонгосон төрөл, анги, хугацаагаар талбаруудыг бөглөнө.
async function composeIntoEditor(form) {
  const values = readEditorForm(form), button = form.querySelector("[data-editor-compose]");
  if (SECTIONS.some(([key]) => values.content[key].trim()) && !confirm("Одоо бичсэн агуулгыг хадгалсан өгөгдлөөс боловсруулсан нооргоор солих уу?")) return;
  const [date_from, date_to] = monthRange(values.reporting_period);
  clearTimeout(state.saveTimer); button.disabled = true;
  try {
    const result = await api("/api/ai/compose", jsonBody("POST", { document_type: values.document_type, class_name: values.class_name, date_from, date_to, notes: "", include_demo: false, exclude_id: Number(form.dataset.docId) || 0 }));
    const content = contentWithSources(result);
    for (const [key] of SECTIONS) { const field = form.querySelector(`[name="${key}"]`); field.value = content[key]; field.rows = Math.min(16, Math.max(2, content[key].split("\n").length + 1)); }
    state.modal = { ...state.modal, composed: true };
    $(".missing-fields")?.remove();
    const notes = [...result.missing.map((item) => `Дутуу: ${item}`), ...result.warnings];
    if (notes.length) $(".editor-assistant").insertAdjacentHTML("beforeend", `<div class="missing-fields"><strong>Анхаарах зүйл</strong>${notes.map((item) => `<span>${icon("alert", 13)} ${esc(item)}</span>`).join("")}</div>`);
    $(".ai-disclaimer").textContent = `${result.notice} Хугацаа: ${fmtDate(date_from)} – ${fmtDate(date_to)}.`;
    toast("Хадгалсан өгөгдлөөс ноорог бөглөгдлөө. Нягталж засна уу.");
    if (form.dataset.docId) await saveEditor(false);
  } catch (error) { toast(error.message, "error"); }
  finally { button.disabled = false; }
}

function assistantPage() {
  return `<section class="page-heading"><div><span class="eyebrow">БАГШИЙН АЖЛЫН ХАМТРАГЧ</span><h1>Ухаалаг туслах</h1><p>Хадгалсан баримт, тэмдэглэл, файлаас тайлан, төлөвлөгөөний дэлгэрэнгүй ноорог боловсруулна.</p></div></section>${isDirector() ? "" : composePanel()}${infoPanel()}${externalAIPanel()}<section class="assistant-layout"><div class="assistant-intro"><span class="assistant-large-icon">${icon("spark", 27)}</span><span class="eyebrow">AI ТУСЛАХ · ДЕМО ГОРИМ</span><h2>Таны өгсөн мэдээллээс эхэлнэ.</h2><p>Энэ демо хувилбар тэмдэглэлийг баримтын хэсгүүдэд хуваарилж, дутуу мэдээллийг заана. Гадаад AI үйлчилгээ ашиглахгүй, өгөгдөл зохиож нэмэхгүй.</p><div class="assistant-safeguard">${icon("shield", 18)}<span><strong>Багшийн хяналт заавал</strong><small>Үүссэн нооргийг нягталж, засварласны дараа илгээнэ.</small></span></div></div><div class="assistant-work"><div class="assistant-work-heading"><span><span class="live-dot"></span>Ухаалаг туслах</span><span class="demo-tag">ДЕМО</span></div><label class="field-label" for="assistant-action">Боловсруулах төрөл</label><select id="assistant-action" class="select-wide">${AI_ACTIONS.map((action) => `<option>${action}</option>`).join("")}</select><label class="field-label" for="assistant-notes">Ажлын тэмдэглэл</label><textarea id="assistant-notes" rows="7" placeholder="Хоосон орхиод товч дарвал санд хадгалсан бодит мэдээллээс жишээ харуулна."></textarea><div class="privacy-hint">${icon("shield", 15)} Сурагчийг таних мэдээлэл оруулахгүй байхыг анхаарна уу.</div><button class="button button-primary button-wide" data-action="assistant-generate">${icon("spark", 17)} Ноорог боловсруулах</button><div id="assistant-result"></div></div></section><section class="assistant-actions"><span class="eyebrow">ТУСЛАХЫН БОЛОМЖ</span><div>${AI_ACTIONS.map((action, index) => `<button data-assistant-action="${index + 1}"><span>${String(index + 1).padStart(2, "0")}</span>${esc(action)}</button>`).join("")}</div></section>`;
}

function usersPage() {
  const canManage = state.user.role === "system_admin";
  return `<section class="page-heading"><div><span class="eyebrow">ХАНДАЛТЫН УДИРДЛАГА</span><h1>${canManage ? "Хэрэглэгчид" : "Багш нар"}</h1><p>${canManage ? "Системийн бүртгэл болон хэрэглэгчийн эрх." : "Багш нар мэргэжлээрээ."}</p></div><div class="heading-actions">${canManage ? `<button class="button button-primary" data-action="new-user">${icon("plus", 17)} Хэрэглэгч нэмэх</button>` : ""}<span class="users-count">${state.users.filter((user) => user.role === "teacher").length} БАГШ</span></div></section><section class="panel users-panel"><div class="panel-heading"><div><span class="eyebrow">БҮРТГЭЛТЭЙ ХЭРЭГЛЭГЧИД</span><h3>Сургуулийн бүртгэл</h3></div></div><div class="table-wrap"><table class="data-table"><thead><tr><th>НЭР</th><th>НЭВТРЭХ НЭР</th><th>ХАНДАЛТЫН ЭРХ</th><th>МЭРГЭЖИЛ</th><th>ДААСАН АНГИ</th><th>БАРИМТ</th>${canManage ? "<th>ҮЙЛДЭЛ</th>" : ""}</tr></thead><tbody>${state.users.map((user) => { const count = state.docs.filter((doc) => doc.teacher_id === user.id).length; return `<tr><td><span class="teacher-cell">${avatarHtml(user, "avatar avatar-small")}<strong>${esc(user.name)}</strong></span></td><td>${esc(user.username)}</td><td>${ROLE_LABELS[user.role]}${user.role === "admin" ? levelsOf(user.level).map(levelTag).join("") : ""}</td><td>${esc(personTitle(user) || "—")}</td><td>${user.homeroom_class ? `${esc(user.homeroom_class)}${user.student_count ? ` · ${user.student_count} сурагч` : ""}` : "—"}</td><td>${count} баримт</td>${canManage ? `<td><button class="button button-outline button-small" data-edit-user="${user.id}">Засах</button></td>` : ""}</tr>`; }).join("")}</tbody></table></div></section>${canManage ? `<p class="repository-footnote">${icon("shield", 15)} Эрхийн өөрчлөлт бүр системийн аудитын бүртгэлд хадгалагдана.</p>` : ""}`;
}

function userModal(user = null) {
  const editing = Boolean(user);
  return `<div class="modal-backdrop" data-action="backdrop-close"><section class="dialog assign-dialog" role="dialog" aria-modal="true"><header class="dialog-header"><div><span class="eyebrow">СИСТЕМИЙН ТОХИРГОО</span><h2>${editing ? "Хэрэглэгчийн мэдээлэл" : "Хэрэглэгч нэмэх"}</h2></div><button class="icon-button" data-action="close-modal">${icon("close")}</button></header><form id="user-form" data-user-id="${user?.id || ""}" class="assign-form"><label class="field-label">Нэвтрэх нэр<input name="username" value="${esc(user?.username || "")}" ${editing ? "readonly" : "required"} placeholder="Багш: ner@moes.edu.mn" /></label><label class="field-label">Овог, нэр<input name="name" value="${esc(user?.name || "")}" required /></label><label class="field-label">Хандалтын эрх<select name="role">${Object.entries(ROLE_LABELS).map(([role, label]) => `<option value="${role}" ${user?.role === role || (!editing && role === "teacher") ? "selected" : ""}>${label}</option>`).join("")}</select></label><label class="field-label">Мэргэжил<input name="subject" value="${esc(user?.subject || "")}" placeholder="Жишээ: Англи хэлний багш" /></label><fieldset class="field-label level-choices"><legend>Менежерийн хариуцах түвшин</legend>${Object.entries(LEVEL_LABELS).map(([key, label]) => `<label class="level-choice"><input type="checkbox" name="level" value="${key}" ${levelsOf(user?.level).includes(key) ? "checked" : ""} /> ${label} <small>${LEVEL_RANGES[key]}</small></label>`).join("")}<small class="field-hint">Зөвхөн «Сургалтын удирдлага» эрхтэй хэрэглэгчид хамаарна. Нэг менежерт хэд хэдэн түвшин оноож болно. Юу ч сонгоогүй бол бүх түвшнийг хянана.</small></fieldset><label class="field-label">${editing ? "Шинэ нууц үг (заавал биш)" : "Нууц үг"}<input name="password" type="password" ${editing ? "" : "required"} minlength="8" autocomplete="new-password" placeholder="8-аас доошгүй тэмдэгт" /></label><button class="button button-primary button-wide" type="submit">${icon("check", 16)} ${editing ? "Өөрчлөлт хадгалах" : "Хэрэглэгч үүсгэх"}</button></form></section></div>`;
}

function auditPage() {
  return `<section class="page-heading"><div><span class="eyebrow">СИСТЕМИЙН АЮУЛГҮЙ БАЙДАЛ</span><h1>Үйл ажиллагааны бүртгэл</h1><p>Баримт үүсгэх, засварлах, хянах үйлдлүүдийн түүх.</p></div></section><section class="panel users-panel"><div class="panel-heading"><div><span class="eyebrow">СҮҮЛИЙН 100 ҮЙЛДЭЛ</span><h3>Аудитын мөр</h3></div></div><div class="table-wrap"><table class="data-table"><thead><tr><th>ХЭРЭГЛЭГЧ</th><th>ҮЙЛДЭЛ</th><th>ТАЙЛБАР</th><th>ОГНОО</th></tr></thead><tbody>${state.audit.length ? state.audit.map((row) => `<tr><td>${esc(row.actor_name)}</td><td>${esc(row.action)}</td><td>${esc(row.details || "—")}</td><td>${new Date(row.created_at).toLocaleString("mn-MN")}</td></tr>`).join("") : `<tr><td colspan="4">Үйл ажиллагаа бүртгэгдээгүй.</td></tr>`}</tbody></table></div></section>`;
}

function editorModal(doc = null, options = {}) {
  const data = doc || { id: null, title: "", document_type: "Үйл ажиллагааны тайлан", class_name: "", reporting_period: new Date().toLocaleDateString("mn-MN", { year: "numeric", month: "long" }), deadline: "", status: "Ноорог", content: Object.fromEntries(SECTIONS.map(([key]) => [key, ""])), attachments: [], versions: [], feedback: "", fictional: false };
  const readOnly = Boolean(options.readOnly);
  const approvedDocs = state.docs.filter((item) => item.status === "Баталгаажсан" && item.id !== data.id);
  const canSubmit = state.user.role === "teacher" && ["Ноорог", "Засвар шаардлагатай"].includes(data.status);
  const missing = options.missing || [];
  return `<div class="modal-backdrop" data-action="backdrop-close"><section class="dialog editor-dialog" role="dialog" aria-modal="true" aria-labelledby="editor-title"><header class="dialog-header"><div><span class="eyebrow">${readOnly ? "БАРИМТЫН ДЭЛГЭРЭНГҮЙ" : data.id ? "БАРИМТ ЗАСВАРЛАХ" : "ШИНЭ БАРИМТ"}</span><h2 id="editor-title">${readOnly ? esc(data.title) : data.id ? "Баримтын агуулга" : "Шинэ баримт үүсгэх"}</h2></div><div class="dialog-head-meta">${statusBadge(data.status)}<button class="icon-button" title="Хаах" data-action="close-modal">${icon("close")}</button></div></header>
    ${data.feedback ? `<div class="feedback-banner">${icon("alert", 18)}<span><strong>Удирдлагын санал</strong><small>${esc(data.feedback)}</small></span></div>` : ""}
    ${data.document_type.toLowerCase().includes("төлөвлөгөө") && data.attachments?.length ? `<div class="plan-file-banner">${icon("file", 20)}<span><strong>Төлөвлөгөөний файл</strong><small>${readOnly && state.user.role !== "teacher" ? "Файлыг нээж танилцаад баталгаажуулах эсвэл засварт буцаана уу." : "Удирдлагад илгээсэн файл."}</small></span><div>${data.attachments.map((file) => `<a class="button button-outline button-small" href="/api/attachments/${file.id}" target="_blank" rel="noreferrer">${icon("download", 14)} ${esc(file.filename)}</a>`).join("")}</div></div>` : ""}
    ${data.fictional ? `<div class="fictional-banner">Жишээ мэдээлэл · Зохиомол өгөгдөл</div>` : ""}
    <form id="editor-form" data-doc-id="${data.id || ""}" class="editor-form"><div class="editor-layout"><div class="editor-fields"><div class="editor-meta-grid"><label class="field-label">Баримтын нэр<input name="title" value="${esc(data.title)}" maxlength="180" ${readOnly ? "readonly" : "required"} placeholder="Баримтын нэр" /></label><label class="field-label">Баримтын төрөл<select name="document_type" ${readOnly ? "disabled" : ""}>${allTypes().map((type) => `<option ${data.document_type === type ? "selected" : ""}>${type}</option>`).join("")}</select></label><label class="field-label">Анги / бүлэг<input name="class_name" value="${esc(data.class_name)}" ${readOnly ? "readonly" : ""} placeholder="Жишээ: 6Б" /></label><label class="field-label">Тайлант хугацаа<input name="reporting_period" value="${esc(data.reporting_period)}" ${readOnly ? "readonly" : ""} placeholder="Жишээ: 2026 оны 10 сар" /></label><label class="field-label">Илгээх хугацаа<input name="deadline" type="date" value="${esc(data.deadline)}" ${readOnly ? "readonly" : ""} /></label></div>
    <div class="editor-section-title"><span class="eyebrow">БАРИМТЫН АГУУЛГА</span><span class="autosave-indicator" id="autosave-state">${readOnly ? "Зөвхөн унших" : data.id ? "Автоматаар хадгална" : "Ноорог хадгалсны дараа автоматаар хадгална"}</span></div>
    ${SECTIONS.map(([key, label, placeholder]) => `<label class="field-label content-field">${label}<textarea name="${key}" rows="${Math.min(16, Math.max(key === "activities" ? 4 : 2, String(data.content?.[key] || "").split("\n").length + 1))}" ${readOnly ? "readonly" : ""} placeholder="${placeholder}">${esc(data.content?.[key] || "")}</textarea></label>`).join("")}
    ${data.versions?.length ? `<details class="version-details"><summary>${icon("clock", 16)} Хувилбарын түүх <span>${data.versions.length}</span></summary><div>${data.versions.map((version) => `<p><strong>Хувилбар ${version.version}</strong><small>${shortDate(version.created_at)} · ${esc(version.note)}</small></p>`).join("")}</div></details>` : ""}
    ${data.attachments?.length ? `<div class="attachments-list"><strong>Хавсралтууд</strong>${data.attachments.map((file) => `<a href="/api/attachments/${file.id}" target="_blank" rel="noreferrer">${icon("file", 15)} ${esc(file.filename)}</a>`).join("")}</div>` : ""}
    ${!readOnly && data.id ? `<label class="attachment-picker">${icon("paper", 17)} Хавсралт нэмэх<input id="attachment-input" type="file" /><small>2 МБ хүртэл</small></label>` : ""}
    </div><aside class="editor-assistant"><div class="editor-ai-head"><span class="ai-badge">${icon("spark", 17)}</span><span><strong>Ухаалаг туслах</strong><small>ДЕМО ГОРИМ</small></span></div>${!readOnly && state.user.role === "teacher" ? `<button type="button" class="button button-primary button-wide editor-compose" data-editor-compose>${icon("spark", 16)} Хадгалсан өгөгдлөөс боловсруулах</button>` : ""}<p>Тэмдэглэлээс бүтэцтэй ноорог үүсгэж, дутуу мэдээллийг тэмдэглэнэ.</p><label class="field-label" for="editor-ai-action">Боловсруулах төрөл</label><select id="editor-ai-action">${AI_ACTIONS.map((action) => `<option>${action}</option>`).join("")}</select><label class="field-label" for="editor-ai-notes">Тэмдэглэл</label><textarea id="editor-ai-notes" rows="7" placeholder="Хоосон орхиод товч дарвал хадгалсан бодит мэдээлэл орно..."></textarea><div class="privacy-hint">${icon("shield", 14)} Сурагчийг таних мэдээлэл оруулахгүй.</div><button type="button" class="button button-ai button-wide" data-action="editor-ai">${icon("spark", 16)} Бүтэцтэй ноорог үүсгэх</button><p class="ai-disclaimer">${esc(options.aiNotice || "AI-аар боловсруулсан агуулгыг багш нягталж, засварласны дараа ашиглана.")}</p>${missing.length ? `<div class="missing-fields"><strong>Нэмж тодруулах хэсэг</strong>${missing.map((item) => `<span>${icon("alert", 13)} ${esc(item)}</span>`).join("")}</div>` : ""}</aside></div>
    <footer class="dialog-footer"><div class="dialog-footer-left">${readOnly ? `<a class="button button-quiet" href="/api/documents/${data.id}/export/docx">${icon("download", 16)} DOCX татах</a>${state.user.role !== "teacher" ? `<a class="button button-quiet" href="/api/documents/export/zip?ids=${data.id}">${icon("download", 16)} Хавсралттай ZIP</a>` : ""}<button type="button" class="button button-quiet" data-action="print">${icon("file", 16)} Хэвлэх / PDF</button>` : `<label class="reuse-control">${icon("book", 15)} Өмнөх баримтаас <select id="reuse-doc"><option value="">Сонгох</option>${approvedDocs.map((item) => `<option value="${item.id}">${esc(item.title)}</option>`).join("")}</select><button type="button" class="text-button" data-action="reuse">Агуулга авах</button></label>`}</div><div class="dialog-footer-actions">${!readOnly && data.id && data.status === "Ноорог" ? `<button type="button" class="button button-danger-quiet" data-action="delete-doc" data-id="${data.id}">Устгах</button>` : ""}${readOnly && canManage() && !canReviewDoc(data) ? `<span class="review-note">${icon("shield", 14)} Энэ баримтыг ${LEVEL_LABELS[data.level].toLowerCase()}ийн менежер хянана.</span>` : ""}${readOnly && canReviewDoc(data) ? `<button type="button" class="button button-outline" data-review-action="Хянаж байгаа" data-id="${data.id}">Хяналтад авах</button><button type="button" class="button button-outline button-warn" data-review-action="Засвар шаардлагатай" data-id="${data.id}">Засварт буцаах</button><button type="button" class="button button-primary" data-review-action="Баталгаажсан" data-id="${data.id}">${icon("check", 16)} Баталгаажуулах</button>` : readOnly ? `<button type="button" class="button button-quiet" data-action="close-modal">Хаах</button>` : `<button type="button" class="button button-outline" data-action="save-doc">${icon("check", 16)} Ноорог хадгалах</button>${canSubmit ? `<button type="button" class="button button-primary" data-action="submit-doc">Илгээх ${icon("arrow", 16)}</button>` : ""}`}</div></footer></form></section></div>`;
}

function assignModal() {
  const teachers = state.users.filter((user) => user.role === "teacher");
  return `<div class="modal-backdrop" data-action="backdrop-close"><section class="dialog assign-dialog" role="dialog" aria-modal="true"><header class="dialog-header"><div><span class="eyebrow">БАРИМТЫН УДИРДЛАГА</span><h2>Үүрэгт баримт үүсгэх</h2></div><button class="icon-button" data-action="close-modal">${icon("close")}</button></header><p class="dialog-intro">Багшид баримт оноож, хугацаа тогтооно. Багшийн ажлын орчинд ноорог байдлаар харагдана.</p><form id="assign-form" class="assign-form"><label class="field-label">Баримтын нэр<input name="title" required placeholder="Жишээ: 10-р сарын ажлын тайлан" /></label><label class="field-label">Баримтын төрөл<select name="document_type">${allTypes().map((type) => `<option>${type}</option>`).join("")}</select></label><label class="field-label">Хариуцсан багш<select name="teacher_id" required><option value="">Багш сонгох</option>${teachers.map((teacher) => `<option value="${teacher.id}">${esc(teacher.name)} · ${esc(teacher.department)}</option>`).join("")}</select></label><div class="two-fields"><label class="field-label">Анги / бүлэг<input name="class_name" placeholder="Жишээ: 6Б" /></label><label class="field-label">Илгээх хугацаа<input type="date" name="deadline" required /></label></div><label class="field-label">Тайлант хугацаа<input name="reporting_period" placeholder="Жишээ: 2026 оны 10 сар" /></label><button class="button button-primary button-wide" type="submit">${icon("plus", 17)} Үүрэг үүсгэх</button></form></section></div>`;
}

function planUploadModal() {
  const period = new Date().toLocaleDateString("mn-MN", { year: "numeric", month: "long" });
  return `<div class="modal-backdrop" data-action="backdrop-close"><section class="dialog assign-dialog" role="dialog" aria-modal="true" aria-labelledby="plan-title"><header class="dialog-header"><div><span class="eyebrow">ФАЙЛААР ОРУУЛАХ</span><h2 id="plan-title">Үйл ажиллагааны төлөвлөгөө</h2></div><button class="icon-button" title="Хаах" data-action="close-modal">${icon("close")}</button></header><p class="dialog-intro">Бэлэн болсон төлөвлөгөөний файлаа хавсаргаад удирдлагад илгээнэ. Менежер хянаж баталгаажуулна.</p>${state.templates.length ? `<div class="plan-templates"><strong>${icon("book", 15)} Удирдлагаас өгсөн загвар</strong>${state.templates.slice(0, 4).map((item) => `<a href="/api/templates/${item.id}">${icon("download", 13)} ${esc(item.title)} <small>${esc(fileBadge(item.filename))}</small></a>`).join("")}</div>` : ""}<form id="plan-form" class="assign-form"><label class="field-label">Төлөвлөгөөний нэр<select name="plan_name" required>${planNames().map((name) => `<option>${name}</option>`).join("")}<option value="other">Бусад (нэрийг бичих)</option></select></label><label class="field-label" id="plan-custom-field" hidden>Төлөвлөгөөний нэрийг бичнэ үү<input name="custom_title" maxlength="180" placeholder="Жишээ: Уншлагын клубын төлөвлөгөө" /></label><div class="two-fields"><label class="field-label">Анги / бүлэг<input name="class_name" placeholder="Жишээ: 6Б" /></label><label class="field-label">Хамрах хугацаа<input name="reporting_period" value="${esc(period)}" placeholder="Жишээ: 2026-2027 оны хичээлийн жил" /></label></div><label class="field-label">Тайлбар (заавал биш)<textarea name="goal" rows="2" placeholder="Төлөвлөгөөний товч зорилго, онцлох зүйл"></textarea></label><label class="plan-drop"><input name="file" type="file" accept="${PLAN_ACCEPT}" required />${icon("paper", 22)}<strong id="plan-file-name">Файл сонгох</strong><small>PDF, Word, Excel, PowerPoint, зураг · 2 МБ хүртэл</small></label><button class="button button-primary button-wide" type="submit">${icon("arrow", 16)} Удирдлагад илгээх</button></form></section></div>`;
}

async function submitPlan(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const values = Object.fromEntries(new FormData(form).entries());
  const file = form.elements.file.files[0];
  const planName = values.plan_name === "other" ? values.custom_title.trim() : values.plan_name;
  if (!planName) { toast("Төлөвлөгөөний нэрийг бичнэ үү.", "error"); form.elements.custom_title.focus(); return; }
  if (!file) { toast("Төлөвлөгөөний файлаа сонгоно уу.", "error"); return; }
  if (file.size > 2 * 1024 * 1024) { toast("Файл 2 МБ-аас ихгүй байна.", "error"); return; }
  const submitButton = form.querySelector('[type="submit"]');
  submitButton.disabled = true;
  let docId = null;
  try {
    const data = await new Promise((resolve, reject) => { const reader = new FileReader(); reader.onload = () => resolve(reader.result.split(",")[1]); reader.onerror = reject; reader.readAsDataURL(file); });
    const content = Object.fromEntries(SECTIONS.map(([key]) => [key, ""]));
    content.goal = values.goal || "";
    content.evidence = `Хавсралт: ${file.name}`;
    const created = await api("/api/documents", jsonBody("POST", { title: [planName, values.class_name, values.reporting_period].filter(Boolean).join(" · "), document_type: allTypes().includes(planName) ? planName : PLAN_TYPE, class_name: values.class_name, reporting_period: values.reporting_period, deadline: "", content }));
    docId = created.id;
    await api(`/api/documents/${docId}/attachments`, jsonBody("POST", { filename: file.name, media_type: file.type || "application/octet-stream", data }));
    await api(`/api/documents/${docId}/submit`, jsonBody("POST", {}));
    toast("Төлөвлөгөөг удирдлагад илгээлээ. Батлагдсаны дараа мэдэгдэнэ.");
    closeModal();
    await refresh();
  } catch (error) {
    toast(docId ? `${error.message} Баримт ноорог хэлбэрээр хадгалагдсан.` : error.message, "error");
    if (docId) { closeModal(); await refresh(); }
  } finally { submitButton.disabled = false; }
}

function reviewModal(doc) {
  return editorModal(doc, { readOnly: true });
}

function setModal(markup) {
  $("#modal-root").innerHTML = markup;
  document.body.classList.add("has-modal");
  $("#modal-root .modal-backdrop")?.addEventListener("click", async (event) => {
    const reviewButton = event.target.closest("[data-review-action]");
    if (reviewButton) { await reviewDocument(Number(reviewButton.dataset.id), reviewButton.dataset.reviewAction); return; }
    const button = event.target.closest("[data-action]");
    if (!button) return;
    const action = button.dataset.action;
    if (action === "backdrop-close" && event.target === button) closeModal();
    else if (action === "close-modal") closeModal();
    else if (action === "save-doc") { clearTimeout(state.saveTimer); await saveEditor(false); }
    else if (action === "submit-doc") { clearTimeout(state.saveTimer); await saveEditor(true); }
    else if (action === "editor-ai") await generateAI("editor");
    else if (action === "reuse") { const selected = $("#reuse-doc")?.value; const source = state.docs.find((item) => String(item.id) === selected); if (source) { for (const [key] of SECTIONS) { const field = $(`#editor-form [name="${key}"]`); if (field) field.value = source.content?.[key] || ""; } toast("Баталгаажсан баримтын агуулгыг хууллаа. Засварлан нягтална уу."); } }
    else if (action === "delete-doc") { const id = button.dataset.id; if (confirm("Ноорог баримтыг хавсралт, тэмдэглэл, зурагтай нь устгах уу?")) { try { await api(`/api/documents/${id}`, { method: "DELETE" }); closeModal(); toast("Ноорог устгагдлаа."); await refresh(); } catch (error) { toast(error.message, "error"); } } }
    else if (action === "print") window.print();
  });
  const editor = $("#editor-form");
  if (editor) bindEditor(editor);
  const assignForm = $("#assign-form");
  if (assignForm) assignForm.addEventListener("submit", submitAssignment);
  if ($("#avatar-input")) bindProfile();
  const userForm = $("#user-form");
  if (userForm) userForm.addEventListener("submit", submitUser);
  const planForm = $("#plan-form");
  if (planForm) {
    planForm.addEventListener("submit", submitPlan);
    planForm.elements.plan_name.addEventListener("change", (event) => { const custom = event.target.value === "other"; $("#plan-custom-field").hidden = !custom; planForm.elements.custom_title.required = custom; if (custom) planForm.elements.custom_title.focus(); });
    planForm.elements.file.addEventListener("change", (event) => { $("#plan-file-name").textContent = event.target.files[0]?.name || "Файл сонгох"; });
  }
}

function closeModal() {
  state.modal = null;
  $("#modal-root").innerHTML = "";
  document.body.classList.remove("has-modal");
}

function readEditorForm(form) {
  const values = new FormData(form);
  return { title: values.get("title"), document_type: values.get("document_type"), class_name: values.get("class_name"), reporting_period: values.get("reporting_period"), deadline: values.get("deadline"), content: Object.fromEntries(SECTIONS.map(([key]) => [key, values.get(key) || ""])) };
}

async function saveEditor(submit = false) {
  const form = $("#editor-form");
  if (!form || state.saving) return;
  state.saving = true;
  const saveState = $("#autosave-state");
  if (saveState) saveState.textContent = "Хадгалж байна...";
  try {
    const payload = { ...readEditorForm(form), composed: Boolean(state.modal?.composed), fictional: Boolean(state.modal?.fictional) };
    let docId = form.dataset.docId;
    if (docId) {
      await api(`/api/documents/${docId}`, jsonBody("PUT", payload));
    } else {
      const created = await api("/api/documents", jsonBody("POST", payload));
      docId = created.id;
      form.dataset.docId = String(docId);
      state.modal = { ...state.modal, docId };
    }
    if (submit) {
      await api(`/api/documents/${docId}/submit`, jsonBody("POST", {}));
      toast("Баримтыг удирдлагад илгээлээ.");
      closeModal();
      await refresh();
    } else {
      if (saveState) saveState.textContent = "Хадгалагдлаа · " + new Date().toLocaleTimeString("mn-MN", { hour: "2-digit", minute: "2-digit" });
      toast("Ноорог хадгалагдлаа.");
      await refreshKeepModal();
    }
  } catch (error) {
    if (saveState) saveState.textContent = "Хадгалж чадсангүй";
    toast(error.message, "error");
  } finally { state.saving = false; }
}

async function refreshKeepModal() {
  const form = $("#editor-form");
  const activeId = form?.dataset.docId;
  const docs = await api("/api/documents");
  state.docs = docs;
  if (activeId) state.modal.docId = Number(activeId);
}

function bindEditor(form) {
  form.addEventListener("input", (event) => {
    if (event.target.type === "file" || !form.dataset.docId) return;
    const indicator = $("#autosave-state");
    if (indicator) indicator.textContent = "Өөрчлөлтийг хадгалж байна...";
    clearTimeout(state.saveTimer);
    state.saveTimer = setTimeout(() => saveEditor(false), 1100);
  });
  $("[data-editor-compose]")?.addEventListener("click", () => composeIntoEditor(form));
  $("#attachment-input")?.addEventListener("change", async (event) => {
    const file = event.target.files[0];
    const docId = form.dataset.docId;
    if (!file || !docId) { toast("Эхлээд нооргоо хадгална уу.", "error"); return; }
    if (file.size > 2 * 1024 * 1024) { toast("Хавсралт 2 МБ-аас ихгүй байна.", "error"); return; }
    const base64 = await new Promise((resolve, reject) => { const reader = new FileReader(); reader.onload = () => resolve(reader.result.split(",")[1]); reader.onerror = reject; reader.readAsDataURL(file); });
    try { await api(`/api/documents/${docId}/attachments`, jsonBody("POST", { filename: file.name, media_type: file.type || "application/octet-stream", data: base64 })); toast("Хавсралт нэмэгдлээ."); const doc = await api(`/api/documents/${docId}`); setModal(editorModal(doc)); }
    catch (error) { toast(error.message, "error"); }
  });
}

const AI_TEMPLATES = {
  report: { type: "Үйл ажиллагааны тайлан", intro: "Тайлан нь хийсэн ажлаа тоо баримт, нотолгоотойгоор товч тодорхой харуулна.", parts: {
    goal: "Тухайн хугацаанд юунд хүрэхийг зорьсныг 1–2 өгүүлбэрээр бичнэ.",
    activities: "Хэзээ, ямар ажил, хэдэн удаа хийснийг жагсаана.",
    results: "Хүрсэн үр дүнг аль болох тоогоор илэрхийлнэ.",
    evidence: "Үр дүнг нотлох материалыг дурдана: зураг, ирц, сорил, хавсралт.",
    next_actions: "Дараагийн хугацаанд юуг үргэлжлүүлэх, сайжруулахыг бичнэ.",
  } },
  plan: { type: "Сарын төлөвлөгөө", intro: "Төлөвлөгөө нь зорилго, хийх ажил, хугацаа, хариуцагч, хэмжих үр дүнг тодорхой заана.", parts: {
    goal: "Төлөвлөгөөт хугацааны гол зорилго, зорилтыг бичнэ.",
    activities: "Хийх ажлыг хугацаа, хариуцагчтай нь жагсаана.",
    results: "Хүлээгдэж буй үр дүн, хэмжих шалгуурыг бичнэ.",
    evidence: "Хэрэгжилтийг юугаар нотлохыг заана.",
    next_actions: "Хяналт, дүгнэлтийг хэзээ хийхийг бичнэ.",
  } },
  lesson: { type: "Ээлжит хичээлийн төлөвлөгөө", intro: "Ээлжит хичээлийн төлөвлөгөө нь нэг хичээлийн зорилт, үе шат, үнэлгээг тодорхойлно.", parts: {
    goal: "Хичээлийн суралцахуйн зорилтыг сурагч төвтэйгээр бичнэ.",
    activities: "Хичээлийн үе шат, минут, багш болон сурагчийн үйл ажиллагаа.",
    results: "Хичээлийн төгсгөлд сурагч юу чадах ёстойг бичнэ.",
    evidence: "Үнэлгээний арга, хэрэглэгдэхүүнийг дурдана.",
    next_actions: "Гэрийн даалгавар, дараагийн хичээлтэй холбох.",
  } },
  class: { type: "Ангийн ажлын тайлан", intro: "Ангийн ажлын тайлан нь анги удирдсан багшийн хийсэн ажил, ангийн хамт олны ахицыг харуулна.", parts: {
    goal: "Ангийн хамт олны хүрэх зорилгыг бичнэ.",
    activities: "Ангийн цаг, арга хэмжээ, эцэг эхтэй хийсэн ажлыг жагсаана.",
    results: "Ирц, сурлага, хамт олны өөрчлөлтийг тоогоор.",
    evidence: "Ирцийн бүртгэл, зураг, хурлын тэмдэглэл.",
    next_actions: "Дараагийн сард хийх ажил.",
  } },
  meeting: { type: "Хурлын тэмдэглэл", intro: "Хурлын тэмдэглэл нь хэн оролцож, юу хэлэлцэж, ямар шийдвэр гарсныг үнэн зөв бүртгэнэ.", parts: {
    goal: "Хурлын зорилго, огноо, байршлыг бичнэ.",
    activities: "Хэлэлцсэн асуудлуудыг дарааллаар нь.",
    results: "Гаргасан шийдвэр, оролцогчдын тоо.",
    evidence: "Ирцийн хуудас, танилцуулга.",
    next_actions: "Шийдвэрийн хэрэгжилт: хариуцагч, хугацаа.",
  } },
};

function aiTemplateFor(action) {
  const text = action.toLowerCase();
  if (text.includes("ээлжит")) return AI_TEMPLATES.lesson;
  if (text.includes("төлөвлөгөө")) return AI_TEMPLATES.plan;
  if (text.includes("ангийн")) return AI_TEMPLATES.class;
  if (text.includes("хурлын")) return AI_TEMPLATES.meeting;
  return AI_TEMPLATES.report;
}

function noteTopic(notes) {
  const first = notes.split(/\n|\.\s/).map((line) => line.replace(/^[^:]{1,25}:\s*/, "").trim()).find(Boolean) || "";
  return first.replace(/[.。]+$/, "").slice(0, 70);
}

function sectionSuggestions(key, topic, action) {
  const t = topic ? `«${topic}»` : "Энэ";
  const pool = {
    goal: [
      `${t} арга хэмжээгээр дамжуулан сурагчдын бүтээлч сэтгэлгээ, бичих чадварыг хөгжүүлэх.`,
      `${t} үйл ажиллагаагаар сурагчдын идэвх оролцоо, хамтын ажиллагааг нэмэгдүүлэх.`,
      `${t} ажлыг зохион байгуулж, сурагчдын суралцах сонирхол, өөртөө итгэх итгэлийг дэмжих.`,
    ],
    activities: [
      `${t} арга хэмжээг __ (огноо)-нд __ ангийн хэмжээнд зохион байгуулсан.`,
      `${t} арга хэмжээний удирдамж боловсруулж, сурагчдад танилцуулан, бүтээлийг хүлээн авч, шүүсэн.`,
      `${t} арга хэмжээний бэлтгэл ажлыг эцэг эх, тэнхимийн багш нартай хамтран хангасан.`,
    ],
    results: [
      `${t} арга хэмжээнд нийт __ сурагч оролцож, __ шилдэг бүтээл шалгарсан.`,
      `Оролцсон сурагчдын __% нь даалгаврыг бүрэн гүйцэтгэсэн, өмнөх үетэй харьцуулахад __-аар ахисан.`,
      `Шалгарсан бүтээлүүдийг ангийн самбар / сургуулийн цахим хуудсанд байршуулсан.`,
    ],
    evidence: [
      `${t} арга хэмжээний зураг, оролцогчдын бүртгэл (хавсралтаар).`,
      `Сурагчдын бүтээл, шүүгчдийн үнэлгээний хуудас.`,
      `Удирдамж, шагналын жагсаалт, эцэг эхийн санал асуулга.`,
    ],
    next_actions: [
      `${t} арга хэмжээний үр дүнг ангийн цагаар дүгнэж, дараагийн улиралд давтан зохион байгуулна.`,
      `Шалгарсан сурагчдыг сургууль, дүүргийн уралдаанд оролцуулахаар бэлтгэнэ.`,
      `Оролцоо бага байсан сурагчидтай ганцаарчлан ажиллаж, дэмжлэг үзүүлнэ.`,
    ],
  };
  return pool[key];
}

function suggestionBlock(key, topic, action, target) {
  return `<div class="suggestions"><span>${icon("spark", 12)} Жишээ санал — сонгоод, __ хэсгийг өөрийн мэдээллээр нөхнө үү</span>${sectionSuggestions(key, topic, action).map((text) => `<button type="button" data-suggest-key="${key}" data-suggest-target="${target}" data-suggest-text="${esc(text.replace(/^Загварын жишээ: /, ""))}">${esc(text)}</button>`).join("")}</div>`;
}

function bindSuggestions(root) {
  root.querySelectorAll("[data-suggest-key]").forEach((button) => button.addEventListener("click", () => {
    const { suggestKey: key, suggestTarget: target, suggestText: text } = button.dataset;
    if (target === "editor") {
      const field = $(`#editor-form [name="${key}"]`);
      if (field) { field.value = text; field.dispatchEvent(new Event("input", { bubbles: true })); }
    } else {
      state.assistantContent = { ...(state.assistantContent || {}), [key]: text };
      state.assistantMissing = (state.assistantMissing || []).filter((label) => label !== SECTIONS.find(([item]) => item === key)?.[1]);
      const paragraph = button.closest("section")?.querySelector("p");
      if (paragraph) paragraph.textContent = text;
    }
    button.parentElement.querySelectorAll("button").forEach((item) => item.classList.toggle("chosen", item === button));
    toast("Жишээ санал орлоо. __ хэсгийг өөрийн мэдээллээр нөхнө үү.", "info");
  }));
}

const EXAMPLE_HINTS = {
  goal: "Баримтын «Зорилго» хэсэгт бичвэл энд гарна.",
  activities: "«Даасан анги» эсвэл «Миний баримтууд»-ын тэмдэглэлд хийсэн ажлаа бүртгэвэл энд гарна.",
  results: "Тэмдэглэлээ «Амжилт» ангиллаар, тоотой бичвэл энд гарна.",
  evidence: "Тэмдэглэлд зураг, баримтад файл хавсаргавал энд гарна.",
  next_actions: "Баримтын «Дараагийн арга хэмжээ» хэсэгт бичвэл энд гарна.",
};

// Жишээг санд хадгалсан бодит мэдээллээс гаргана (демо баримт орохгүй).
async function realExample(template, options = {}) {
  const now = new Date(), [, , schoolYear] = composePresets().find(([key]) => key === "year");
  const toDate = [schoolYear[0], isoDay(now)];
  const latest = state.classNotes.map((note) => note.note_date).sort().at(-1);
  const month = latest ? monthRange(`${latest.slice(0, 4)} оны ${Number(latest.slice(5, 7))} сар`) : composePresets()[0][2];
  const ranges = options.range ? [options.range] : template === AI_TEMPLATES.plan ? [composePresets().find(([key]) => key === "next")[2]] : template === AI_TEMPLATES.lesson ? [toDate] : [month, toDate];
  let example = null;
  for (const [date_from, date_to] of ranges) {
    const result = await api("/api/ai/compose", jsonBody("POST", { document_type: options.type || template.type, class_name: options.className || "", date_from, date_to, notes: "", include_demo: false, exclude_id: options.excludeId || 0 }));
    const clean = (text) => text.split("\n").map((line) => line.replace(/^–\s*/, "").replace(/(\s*\[\d+\])+$/, "").trim()).filter(Boolean);
    const sections = Object.fromEntries(SECTIONS.map(([key]) => [key, clean(result.content[key])]));
    // Тайланд төлөвлөсөн ажлыг «хэрэгжүүлсэн» мэт харуулахгүй.
    if (result.kind === "report") sections.activities = sections.activities.filter((line) => !line.includes("1 дүгээр хүснэгтэд жагсаав"));
    else if (result.table.length) sections.activities.push(...tableLines(result).map((line) => line.replace(/^\d+\)\s*/, "")));
    example = { result, sections, date_from, date_to };
    // Сүүлийн сард тэмдэглэл, баримт байхгүй бол хичээлийн жилийн мэдээлэл рүү өргөжинө.
    if (!result.missing.includes(result.labels.activities) && sections.activities.length) break;
  }
  return example;
}

const exampleNotes = (example) => SECTIONS.filter(([key]) => example.sections[key].length).map(([key, label]) => `${label}: ${example.sections[key].map((line) => line.replace(/[.;:]+$/, "")).join("; ")}`).join("\n");

async function showTemplate(target) {
  const action = target === "editor" ? $("#editor-ai-action").value : $("#assistant-action").value;
  const template = aiTemplateFor(action);
  const notesInput = target === "editor" ? $("#editor-ai-notes") : $("#assistant-notes");
  if (target === "editor") {
    const form = $("#editor-form"), values = readEditorForm(form);
    const example = await realExample(template, { range: values.reporting_period ? monthRange(values.reporting_period) : null, className: values.class_name, excludeId: Number(form.dataset.docId) || 0 });
    if (!notesInput.isConnected || notesInput.value.trim()) return;
    notesInput.value = exampleNotes(example);
    notesInput.focus();
    toast(notesInput.value ? "Санд хадгалсан бодит мэдээлэл орлоо. Засаад «Бүтэцтэй ноорог үүсгэх» дарна уу." : "Энэ хугацаанд санд мэдээлэл алга.", "info");
    return;
  }
  const example = await realExample(template);
  const resultBox = $("#assistant-result");
  if (!resultBox) return;
  const { result, sections, date_from, date_to } = example, visible = 5;
  resultBox.innerHTML = `<div class="assistant-output template-output"><div><span class="eyebrow">БОДИТ МЭДЭЭЛЭЛТЭЙ ЖИШЭЭ · ${esc(result.document_type.toUpperCase())}</span><button type="button" class="text-button" data-template-fill>Энэ мэдээллээр тэмдэглэл бөглөх ${icon("arrow", 14)}</button></div><p class="template-intro">${esc(template.intro)} <b>${fmtDate(date_from)} – ${fmtDate(date_to)}</b></p>${SECTIONS.map(([key]) => {
    const lines = sections[key], rest = lines.slice(visible), lacking = !lines.length || result.missing.includes(result.labels[key]);
    const list = (items) => `<ul class="example-lines">${items.map((line) => `<li>${esc(line)}</li>`).join("")}</ul>`;
    return `<section><strong>${esc(result.labels[key])}</strong><small class="template-hint">${icon("book", 12)} ${esc(template.parts[key])}</small>${lines.length ? list(lines.slice(0, visible)) : ""}${rest.length ? `<details class="example-more"><summary>Бусад ${rest.length} мөр</summary>${list(rest)}</details>` : ""}${lacking ? `<p class="example-empty">${icon("alert", 13)} ${lines.length ? "Мэдээлэл дутуу" : "Санд мэдээлэл алга"}. ${EXAMPLE_HINTS[key]}</p>` : ""}</section>`;
  }).join("")}${result.sources.length ? `<p class="example-sources"><em>Эх сурвалж:</em> ${result.sources.map((item) => esc(`${item.kind} «${item.title}»${item.date ? `, ${item.date}` : ""}`)).join("; ")}</p>` : ""}<p class="output-notice">Энэ бол санд хадгалсан бодит мэдээлэл. Демо болон зохиомол мэдээлэл ороогүй. Сурагчийг таних мэдээлэл оруулахгүй.</p><button type="button" class="button button-primary button-wide" data-example-official>${icon("download", 16)} Энэ мэдээллээр Word, Excel бэлтгэх</button></div>`;
  $("[data-template-fill]", resultBox).addEventListener("click", () => {
    notesInput.value = exampleNotes(example);
    notesInput.focus(); notesInput.scrollIntoView({ behavior: "smooth", block: "center" });
    toast(notesInput.value ? "Бодит мэдээлэл орлоо. Нягталж засна уу." : "Бөглөх мэдээлэл санд алга.", "info");
  });
  $("[data-example-official]", resultBox).addEventListener("click", () => {
    if (state.compose?.result?.edited && !confirm("Өмнөх ноорогт хийсэн засвар арилна. Үргэлжлүүлэх үү?")) return;
    state.compose = { ...composeState(), document_type: result.document_type, class_name: "", date_from, date_to, notes: "", include_demo: false, result };
    render(); $("#compose-result")?.scrollIntoView({ behavior: "smooth", block: "start" });
  });
}

async function generateAI(target) {
  const notesInput = target === "editor" ? $("#editor-ai-notes") : $("#assistant-notes");
  const notes = notesInput?.value.trim();
  const button = target === "editor" ? $("[data-action=editor-ai]") : $("[data-action=assistant-generate]");
  if (!notes) {
    const label = button.innerHTML;
    button.disabled = true; button.innerHTML = `<span class="button-spinner"></span> Мэдээлэл уншиж байна...`;
    try { await showTemplate(target); }
    catch (error) { toast(error.message, "error"); }
    finally { button.disabled = false; button.innerHTML = label; }
    return;
  }
  button.disabled = true;
  const original = button.innerHTML;
  button.innerHTML = `<span class="button-spinner"></span> Боловсруулж байна...`;
  try {
    const action = target === "editor" ? $("#editor-ai-action").value : $("#assistant-action").value;
    const topic = noteTopic(notes);
    const result = await api("/api/ai/generate", jsonBody("POST", { notes, action }));
    if (target === "editor") {
      for (const [key, value] of Object.entries(result.content)) {
        const field = $(`#editor-form [name="${key}"]`);
        if (field && value) field.value = value;
      }
      let missingBox = $(".missing-fields");
      if (missingBox) missingBox.remove();
      if (result.missing.length) $(".editor-assistant").insertAdjacentHTML("beforeend", `<div class="missing-fields"><strong>Нэмж тодруулах хэсэг</strong>${result.missing.map((item) => `<span>${icon("alert", 13)} ${esc(item)}</span>${suggestionBlock(SECTIONS.find(([, label]) => label === item)[0], topic, action, "editor")}`).join("")}</div>`);
      bindSuggestions($(".editor-assistant"));
      $(".ai-disclaimer").textContent = result.notice;
      if (formHasId()) saveEditor(false);
      else toast("Ноорог бүтэцлэгдлээ. Хадгалсны дараа дахин нээж үргэлжлүүлнэ үү.");
    } else {
      const resultBox = $("#assistant-result");
      resultBox.innerHTML = `<div class="assistant-output"><div><span class="eyebrow">БОЛОВСРУУЛСАН НООРОГ</span><button class="text-button" data-action="create-from-assistant">Ноорог болгон хадгалах ${icon("arrow", 14)}</button></div>${SECTIONS.map(([key, label]) => `<section><strong>${label}</strong><p>${esc(result.content[key] || "Мэдээлэл ирүүлээгүй.")}</p>${result.content[key] ? "" : suggestionBlock(key, topic, action, "assistant")}</section>`).join("")}<p class="output-notice">${esc(result.notice)}${result.missing.length ? `<br>Нэмж тодруулах: ${result.missing.map(esc).join(", ")}.` : ""}</p></div>`;
      state.assistantContent = result.content;
      bindSuggestions(resultBox);
      state.assistantMissing = result.missing;
      state.assistantNotice = result.notice;
      $("[data-action=create-from-assistant]", resultBox)?.addEventListener("click", () => {
        const content = state.assistantContent || {};
        state.modal = { docId: null };
        setModal(editorModal({ title: "", document_type: "Үйл ажиллагааны тайлан", class_name: "", reporting_period: "", deadline: "", status: "Ноорог", content, attachments: [], versions: [] }, { missing: state.assistantMissing, aiNotice: state.assistantNotice }));
      });
    }
  } catch (error) { toast(error.message, "error"); }
  finally { button.disabled = false; button.innerHTML = original; }
}

function formHasId() { return Boolean($("#editor-form")?.dataset.docId); }

async function submitAssignment(event) {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  const payload = Object.fromEntries(form.entries());
  try { await api("/api/requirements", jsonBody("POST", payload)); toast("Үүрэгт баримт багшид оноогдлоо."); closeModal(); await refresh(); }
  catch (error) { toast(error.message, "error"); }
}

async function submitUser(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const values = Object.fromEntries(new FormData(form).entries());
  values.level = new FormData(form).getAll("level").join(",");
  const userId = form.dataset.userId;
  try {
    if (userId) await api(`/api/users/${userId}`, jsonBody("PUT", values));
    else await api("/api/users", jsonBody("POST", values));
    toast(userId ? "Хэрэглэгчийн мэдээлэл шинэчлэгдлээ." : "Шинэ хэрэглэгч үүслээ.");
    closeModal();
    await refresh();
  } catch (error) { toast(error.message, "error"); }
}

async function reviewDocument(id, status) {
  let feedback = "";
  if (status === "Засвар шаардлагатай") {
    feedback = prompt("Багшид өгөх засварын тайлбарыг бичнэ үү:") || "";
    if (!feedback.trim()) { toast("Засварын тайлбар шаардлагатай.", "error"); return; }
  } else if (status === "Баталгаажсан" && !confirm("Энэ баримтыг баталгаажуулах уу?")) return;
  try { await api(`/api/documents/${id}/review`, jsonBody("POST", { status, feedback })); toast(status === "Баталгаажсан" ? "Баримт баталгаажлаа." : status === "Засвар шаардлагатай" ? "Баримтыг засварт буцаалаа." : "Баримтыг хяналтад авлаа."); closeModal(); await refresh(); }
  catch (error) { toast(error.message, "error"); }
}

function downloadZip(ids) {
  if (!ids.length) { toast("Татах баримтаа сонгоно уу.", "error"); return; }
  const link = document.createElement("a");
  link.href = `/api/documents/export/zip?ids=${ids.join(",")}`;
  document.body.appendChild(link); link.click(); link.remove();
  toast(`${ids.length} баримтыг хавсралтын хамт ZIP-ээр татаж байна.`, "info");
}

function refreshDocResults() {
  const box = $("#doc-results");
  if (!box) return;
  box.innerHTML = documentTable(filteredDocs(), state.user.role === "teacher");
  bindDocResults(true);
}

function bindDocResults(rebindRows = false) {
  const box = $("#doc-results");
  if (!box || state.view !== "documents") return;
  if (rebindRows) box.querySelectorAll("[data-open-doc], [data-review-doc]").forEach((button) => button.addEventListener("click", async (event) => {
    event.stopPropagation(); const id = Number(button.dataset.openDoc || button.dataset.reviewDoc);
    try { const doc = await api(`/api/documents/${id}`); state.modal = { docId: id }; setModal(state.user.role === "teacher" ? editorModal(doc) : reviewModal(doc)); }
    catch (error) { toast(error.message, "error"); }
  }));
  const updateCount = () => { const count = $("#selected-count"); if (count) count.textContent = state.selected.size; };
  box.querySelectorAll("[data-select-doc]").forEach((input) => input.addEventListener("change", () => { const id = Number(input.dataset.selectDoc); if (input.checked) state.selected.add(id); else state.selected.delete(id); updateCount(); }));
  box.querySelector("[data-select-all]")?.addEventListener("change", (event) => { filteredDocs().forEach((doc) => event.target.checked ? state.selected.add(doc.id) : state.selected.delete(doc.id)); box.querySelectorAll("[data-select-doc]").forEach((input) => { input.checked = event.target.checked; }); updateCount(); });
}

function exportCsv() {
  const docs = filteredDocs();
  const columns = [["Баримтын нэр", "title"], ["Баримтын төрөл", "document_type"], ["Багшийн нэр", "teacher_name"], ["Тэнхим", "department"], ["Анги", "class_name"], ["Тайлант хугацаа", "reporting_period"], ["Эцсийн хугацаа", "deadline"], ["Төлөв", "status"], ["Сүүлийн шинэчлэлт", "updated_at"]];
  const csv = [columns.map(([label]) => `"${label}"`).join(","), ...docs.map((doc) => columns.map(([, key]) => `"${String(doc[key] || "").replaceAll('"', '""')}"`).join(","))].join("\r\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob(["\uFEFF", csv], { type: "text/csv;charset=utf-8" })); link.download = "57-surguuliin-barimtiin-tailan.csv"; link.click(); URL.revokeObjectURL(link.href);
}

function bindGlobalEvents() {
  document.querySelectorAll("[data-view]").forEach((button) => button.addEventListener("click", (event) => { event.preventDefault(); state.view = button.dataset.view; state.noticesOpen = false; document.body.classList.remove("sidebar-open"); render(); }));
  document.querySelectorAll("[data-action]").forEach((button) => button.addEventListener("click", async (event) => {
    const action = button.dataset.action;
    if (action === "new-doc") { state.modal = { docId: null }; setModal(editorModal()); }
    else if (action === "profile") { state.pendingAvatar = ""; setModal(profileModal()); }
    else if (action === "about") setModal(aboutModal());
    else if (action === "close-import") { state.studentImport = null; render(); }
    else if (action === "close-avatar-hint") { state.avatarHintClosed = true; render(); }
    else if (action === "upload-plan") setModal(planUploadModal());
    else if (action === "toggle-sidebar") document.body.classList.toggle("sidebar-open");
    else if (action === "open-ai") { state.view = "assistant"; render(); $("#assistant-notes")?.focus(); }
    else if (action === "assign") setModal(assignModal());
    else if (action === "new-user") setModal(userModal());
    else if (action === "export") exportCsv();
    else if (action === "zip-filtered") downloadZip(filteredDocs().map((doc) => doc.id));
    else if (action === "zip-selected") downloadZip([...state.selected]);
    else if (action === "toggle-notices") { state.noticesOpen = !state.noticesOpen; render(); }
    else if (action === "logout") { try { await api("/api/logout", jsonBody("POST", {})); } catch {} state.user = null; state.csrf = ""; state.docs = []; state.compose = null; state.noteImages = []; state.docNote = { doc: null, notes: [], images: [], body: "" }; state.view = "dashboard"; loginView(); }
    else if (action === "close-modal" || (action === "backdrop-close" && event.target === button)) closeModal();
    else if (action === "save-doc") { clearTimeout(state.saveTimer); await saveEditor(false); }
    else if (action === "submit-doc") { clearTimeout(state.saveTimer); await saveEditor(true); }
    else if (action === "editor-ai") await generateAI("editor");
    else if (action === "assistant-generate") await generateAI("assistant");
    else if (action === "create-from-assistant") { const content = state.assistantContent || {}; state.modal = { docId: null }; setModal(editorModal({ title: "", document_type: "Үйл ажиллагааны тайлан", class_name: "", reporting_period: "", deadline: "", status: "Ноорог", content, attachments: [], versions: [] }, { missing: state.assistantMissing, aiNotice: state.assistantNotice })); }
    else if (action === "reuse") { const selected = $("#reuse-doc")?.value; const doc = state.docs.find((item) => String(item.id) === selected); if (doc) { for (const [key] of SECTIONS) { const field = $(`#editor-form [name="${key}"]`); if (field) field.value = doc.content?.[key] || ""; } toast("Баталгаажсан баримтын агуулгыг хууллаа. Засварлан нягтална уу."); } }
    else if (action === "delete-doc") { const id = button.dataset.id; if (confirm("Ноорог баримтыг хавсралт, тэмдэглэл, зурагтай нь устгах уу?")) { try { await api(`/api/documents/${id}`, { method: "DELETE" }); closeModal(); toast("Ноорог устгагдлаа."); await refresh(); } catch (error) { toast(error.message, "error"); } } }
    else if (action === "print") window.print();
    else if (action === "demo-info") toast("Демо статистик нь зөвхөн энэ SQLite мэдээллийн сангийн зохиомол жишээ мөрүүдээр тооцогдоно.", "info");
  }));
  document.querySelectorAll("[data-open-doc], [data-review-doc]").forEach((button) => button.addEventListener("click", async (event) => {
    event.stopPropagation(); const id = Number(button.dataset.openDoc || button.dataset.reviewDoc);
    try { const doc = await api(`/api/documents/${id}`); state.modal = { docId: id }; setModal(state.user.role === "teacher" ? editorModal(doc) : reviewModal(doc)); }
    catch (error) { toast(error.message, "error"); }
  }));
  document.querySelectorAll("[data-edit-user]").forEach((button) => button.addEventListener("click", () => {
    const user = state.users.find((item) => item.id === Number(button.dataset.editUser));
    if (user) setModal(userModal(user));
  }));
  document.querySelectorAll("[data-review-action]").forEach((button) => button.addEventListener("click", () => reviewDocument(Number(button.dataset.id), button.dataset.reviewAction)));
  $("#doc-search")?.addEventListener("input", (event) => { state.search = event.target.value; refreshDocResults(); });
  $("#status-filter")?.addEventListener("change", (event) => { state.statusFilter = event.target.value; refreshDocResults(); });
  $("#type-filter")?.addEventListener("change", (event) => { state.typeFilter = event.target.value; refreshDocResults(); });
  $("#level-scope")?.addEventListener("change", (event) => { state.levelScope = event.target.value; render(); });
  bindDocResults();
  $("#global-search")?.addEventListener("input", (event) => { if (state.view !== "documents") { state.view = "documents"; state.search = event.target.value; render(); $("#doc-search").focus(); $("#doc-search").setSelectionRange(state.search.length, state.search.length); } });
  document.querySelectorAll("[data-info-topic]").forEach((button) => button.addEventListener("click", () => showInfo(button.dataset.infoTopic)));
  document.querySelectorAll("[data-doc-tab]").forEach((button) => button.addEventListener("click", () => { state.docTab = button.dataset.docTab; render(); }));
  document.querySelectorAll("[data-note-filter]").forEach((button) => button.addEventListener("click", () => { state.noteFilter = button.dataset.noteFilter; render(); }));
  $("#note-form")?.addEventListener("submit", submitNote);
  bindNoteImages();
  bindCompose();
  // Даасан ангийн тэмдэглэлээс: төрөл, анги, хугацааг автоматаар сонгож боловсруулна.
  $("[data-homeroom-report]")?.addEventListener("click", () => {
    const latest = state.classNotes.map((note) => note.note_date).sort().at(-1);
    const [from, to] = latest ? monthRange(`${latest.slice(0, 4)} оны ${Number(latest.slice(5, 7))} сар`) : composePresets()[0][2];
    if (state.compose?.result?.edited && !confirm("Өмнөх ноорогт хийсэн засвар арилна. Шинээр боловсруулах уу?")) return;
    state.compose = { ...composeState(), document_type: "Ангийн ажлын тайлан", class_name: "", date_from: from, date_to: to, notes: "", include_demo: false, result: null };
    state.view = "assistant"; render(); window.scrollTo(0, 0);
    $("#compose-form").requestSubmit();
  });
  $("#class-form")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget).entries());
    try { const created = await api("/api/classes", jsonBody("POST", values)); toast(`${created.name} анги нэмэгдлээ.`); await refresh(); }
    catch (error) { toast(error.message, "error"); }
  });
  document.querySelectorAll("[data-class-teacher]").forEach((select) => select.addEventListener("change", async () => {
    try { const updated = await api(`/api/classes/${select.dataset.classTeacher}`, jsonBody("PUT", { teacher_id: select.value })); toast(`${updated.name} ангийн багш шинэчлэгдлээ.`); await refresh(); }
    catch (error) { toast(error.message, "error"); await refresh(); }
  }));
  document.querySelectorAll("[data-delete-class]").forEach((button) => button.addEventListener("click", async () => {
    if (!confirm(`${button.dataset.className} ангийг устгах уу?`)) return;
    try { await api(`/api/classes/${button.dataset.deleteClass}`, { method: "DELETE" }); toast("Анги устгагдлаа."); await refresh(); }
    catch (error) { toast(error.message, "error"); }
  }));
  $("#student-form")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form).entries());
    try { await api(`/api/classes/${state.classes[0].id}/students`, jsonBody("POST", values)); toast(`${values.first_name} бүртгэгдлээ.`); await refresh(); $("#student-form [name=last_name]")?.focus(); }
    catch (error) { toast(error.message, "error"); }
  });
  $("#student-import")?.addEventListener("change", async (event) => {
    const file = event.target.files[0];
    if (!file) return;
    if (file.size > 2 * 1024 * 1024) { toast("Файл 2 МБ-аас бага байх ёстой.", "error"); event.target.value = ""; return; }
    try {
      const data = await new Promise((resolve, reject) => { const reader = new FileReader(); reader.onload = () => resolve(reader.result.split(",")[1]); reader.onerror = reject; reader.readAsDataURL(file); });
      const result = await api(`/api/classes/${state.classes[0].id}/students/import`, jsonBody("POST", { filename: file.name, data }));
      state.studentImport = { ...result, filename: file.name };
      toast(result.added ? `${result.added} сурагч нэмэгдлээ.` : "Шинээр нэмэгдсэн сурагч алга.", result.added ? "success" : "error");
      await refresh();
    } catch (error) { toast(error.message, "error"); event.target.value = ""; }
  });
  document.querySelectorAll("[data-delete-student]").forEach((button) => button.addEventListener("click", async () => {
    if (!confirm("Энэ сурагчийг ангиас хасах уу?")) return;
    try { await api(`/api/students/${button.dataset.deleteStudent}`, { method: "DELETE" }); toast("Сурагч хасагдлаа."); await refresh(); }
    catch (error) { toast(error.message, "error"); }
  }));
  document.querySelectorAll("[data-delete-note]").forEach((button) => button.addEventListener("click", async () => {
    if (!confirm("Энэ тэмдэглэлийг устгах уу?")) return;
    try { await api(`/api/class-notes/${button.dataset.deleteNote}`, { method: "DELETE" }); toast("Тэмдэглэл устгагдлаа."); await refresh(); }
    catch (error) { toast(error.message, "error"); }
  }));
  const wasteForm = $("#waste-form");
  if (wasteForm) {
    wasteForm.addEventListener("submit", submitWaste);
    wasteForm.addEventListener("input", () => { const total = WASTE_KINDS.reduce((sum, [key]) => sum + (Number(wasteForm.elements[key].value) || 0), 0); $("#waste-form-total").textContent = `Нийт: ${kg(total)}`; });
  }
  $("#waste-month")?.addEventListener("change", (event) => { if (event.target.value) { state.wasteMonth = event.target.value; render(); } });
  document.querySelectorAll("[data-delete-waste]").forEach((button) => button.addEventListener("click", async () => {
    if (!confirm("Энэ бүртгэлийг устгах уу?")) return;
    try { await api(`/api/waste/${button.dataset.deleteWaste}`, { method: "DELETE" }); toast("Бүртгэл устгагдлаа."); await refresh(); }
    catch (error) { toast(error.message, "error"); }
  }));
  const typeForm = $("#type-form");
  if (typeForm) {
    typeForm.addEventListener("submit", submitDocType);
    typeForm.elements.file.addEventListener("change", (event) => { $("#type-file-name").textContent = event.target.files[0]?.name || "Загвар файл хавсаргах (заавал биш)"; });
  }
  document.querySelectorAll("[data-delete-type]").forEach((button) => button.addEventListener("click", async () => {
    if (!confirm(`«${button.dataset.typeName}» төрөл болон түүний загваруудыг устгах уу?`)) return;
    try { await api(`/api/document-types/${button.dataset.deleteType}`, { method: "DELETE" }); toast("Баримтын төрөл устгагдлаа."); await refresh(); }
    catch (error) { toast(error.message, "error"); }
  }));
  const templateForm = $("#template-form");
  if (templateForm) {
    templateForm.addEventListener("submit", submitTemplate);
    templateForm.elements.file.addEventListener("change", (event) => { $("#template-file-name").textContent = event.target.files[0]?.name || "Загвар файл сонгох"; });
  }
  document.querySelectorAll("[data-delete-template]").forEach((button) => button.addEventListener("click", async () => {
    if (!confirm("Энэ загварыг устгах уу? Багш нар цаашид татах боломжгүй болно.")) return;
    try { await api(`/api/templates/${button.dataset.deleteTemplate}`, { method: "DELETE" }); toast("Загвар устгагдлаа."); await refresh(); }
    catch (error) { toast(error.message, "error"); }
  }));
  document.querySelectorAll("[data-external-ai]").forEach((button) => button.addEventListener("click", () => openExternalAI(button.dataset.externalAi)));
  $("#info-ask")?.addEventListener("submit", (event) => {
    event.preventDefault();
    const question = $("#info-question").value.trim();
    if (!question) return;
    const topic = infoTopicFromQuestion(question);
    if (topic) showInfo(topic);
    else $("#info-result").innerHTML = `<article class="info-answer"><header><strong>Асуултыг ойлгосонгүй</strong><span>Дээрх сэдвээс сонгоно уу</span></header><p class="info-empty">Хугацаа, засвар, баталгаажсан баримт, даасан анги, төрөл, тэнхим, загвар, заавар гэх мэт үгээр асууж болно.</p></article>`;
  });
  document.querySelectorAll("[data-assistant-action]").forEach((button) => button.addEventListener("click", () => { $("#assistant-action").selectedIndex = Number(button.dataset.assistantAction) - 1; $("#assistant-notes").focus(); }));
  document.addEventListener("keydown", keyboardShortcuts, { once: true });
}

function keyboardShortcuts(event) {
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") { event.preventDefault(); $("#global-search")?.focus(); }
  document.addEventListener("keydown", keyboardShortcuts, { once: true });
}

async function start() {
  try {
    const session = await api("/api/session");
    if (!session.authenticated) return loginView();
    state.user = session.user; state.csrf = session.csrf;
    await refresh();
  } catch (error) {
    $("#app").innerHTML = `<main class="offline-state"><span>${icon("alert", 26)}</span><h1>Системд холбогдож чадсангүй</h1><p>${esc(error.message)}</p><button class="button button-primary" onclick="location.reload()">Дахин оролдох</button></main>`;
  }
}

start();