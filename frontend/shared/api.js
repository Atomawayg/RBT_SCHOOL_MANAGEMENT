const Auth = {
  getToken() {
    return localStorage.getItem("token");
  },
  getRole() {
    return localStorage.getItem("role");
  },
  getFullName() {
    return localStorage.getItem("full_name");
  },
  getUserId() {
    return Number(localStorage.getItem("user_id"));
  },
  setSession({ access_token, role, full_name, user_id }) {
    localStorage.setItem("token", access_token);
    localStorage.setItem("role", role);
    localStorage.setItem("full_name", full_name);
    localStorage.setItem("user_id", user_id);
  },
  clearSession() {
    localStorage.removeItem("token");
    localStorage.removeItem("role");
    localStorage.removeItem("full_name");
    localStorage.removeItem("user_id");
  },
  requireLogin() {
    if (!this.getToken()) {
      window.location.href = "/login.html";
    }
  },
  logout() {
    this.clearSession();
    window.location.href = "/login.html";
  },
};

async function fetchOrThrow(path, options) {
  try {
    return await fetch(path, options);
  } catch {
    throw new Error("เชื่อมต่อเซิร์ฟเวอร์ไม่ได้ กรุณาตรวจสอบอินเทอร์เน็ต/เซิร์ฟเวอร์แล้วลองใหม่อีกครั้ง");
  }
}

function friendlyErrorMessage(data, status) {
  const detail = data.detail;
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail) && detail.length) {
    return "ข้อมูลไม่ถูกต้อง กรุณาตรวจสอบฟิลด์ที่กรอก";
  }
  return `เกิดข้อผิดพลาด (${status})`;
}

async function apiRequest(method, path, body) {
  const headers = { "Content-Type": "application/json" };
  const token = Auth.getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetchOrThrow(path, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  // A 401 on a normal request means the token expired — bounce to login.
  // But the login endpoint itself returns 401 for wrong credentials; in that
  // case let the caller show the error instead of silently reloading login.
  if (res.status === 401 && path !== "/auth/login") {
    Auth.clearSession();
    window.location.href = "/login.html";
    throw new Error("Unauthorized");
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(friendlyErrorMessage(data, res.status));
  }
  return data;
}

async function apiDownload(path, fallbackFilename) {
  const token = Auth.getToken();
  const res = await fetchOrThrow(path, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (res.status === 401) {
    Auth.clearSession();
    window.location.href = "/login.html";
    throw new Error("Unauthorized");
  }
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(friendlyErrorMessage(data, res.status));
  }
  const disposition = res.headers.get("Content-Disposition") || "";
  const utf8Match = disposition.match(/filename\*=UTF-8''([^;]+)/i);
  const plainMatch = disposition.match(/filename="?([^"]+)"?/);
  const filename = utf8Match
    ? decodeURIComponent(utf8Match[1])
    : plainMatch
      ? plainMatch[1]
      : fallbackFilename;

  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

async function apiUploadFile(path, file) {
  const headers = {};
  const token = Auth.getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const formData = new FormData();
  formData.append("file", file);

  const res = await fetchOrThrow(path, { method: "POST", headers, body: formData });
  if (res.status === 401) {
    Auth.clearSession();
    window.location.href = "/login.html";
    throw new Error("Unauthorized");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(friendlyErrorMessage(data, res.status));
  }
  return data;
}

const Api = {
  get: (path) => apiRequest("GET", path),
  post: (path, body) => apiRequest("POST", path, body),
  put: (path, body) => apiRequest("PUT", path, body),
  del: (path) => apiRequest("DELETE", path),
  download: (path, fallbackFilename) => apiDownload(path, fallbackFilename),
  uploadFile: (path, file) => apiUploadFile(path, file),
};

const NAV_ICONS = {
  dashboard: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  pos: '<circle cx="9" cy="20" r="1.4"/><circle cx="17" cy="20" r="1.4"/><path d="M3 4h2l2.4 11.2a2 2 0 0 0 2 1.6h7.4a2 2 0 0 0 2-1.6L21 8H6.2"/>',
  topup: '<rect x="3" y="6" width="18" height="13" rx="2.5"/><path d="M3 9.5h18"/><circle cx="16.5" cy="14" r="1.4"/>',
  products: '<path d="M3 8.5 12 4l9 4.5-9 4.5-9-4.5Z"/><path d="M3 8.5v7L12 20l9-4.5v-7"/><path d="M12 13v7"/>',
  students: '<path d="M2 8 12 3l10 5-10 5L2 8Z"/><path d="M6 10.5V16c0 1.5 2.7 3 6 3s6-1.5 6-3v-5.5"/><path d="M22 8v6"/>',
  finance: '<path d="M6 2h12v19l-3-2-3 2-3-2-3 2V2Z"/><path d="M9 7h6M9 11h6M9 15h3"/>',
  reports: '<path d="M4 20V10M11 20V4M18 20v-7"/><path d="M2 20h20"/>',
  users: '<circle cx="9" cy="8" r="3"/><path d="M3.5 20c0-3.6 2.5-6.5 5.5-6.5s5.5 2.9 5.5 6.5"/><circle cx="17" cy="9" r="2.3"/><path d="M15 20c.3-2.6 1.8-4.5 3.8-4.9"/>',
};

function navIcon(name) {
  return `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${NAV_ICONS[name] || ""}</svg>`;
}

function brandHtml() {
  return `<img src="/shared/logo.png" alt="โลโก้โรงเรียนอนุบาลรัตนบัณฑิต" class="brand-logo" /><span class="brand-text"><span class="brand-name">รัตนบัณฑิต</span><span class="brand-sub">โรงเรียนอนุบาล</span></span>`;
}

function navLinksHtml(activePage) {
  const isAdmin = Auth.getRole() === "admin";
  return `
    ${isAdmin ? `<a href="/dashboard.html" class="${activePage === "dashboard" ? "active" : ""}">${navIcon("dashboard")}แดชบอร์ด</a>` : ""}
    <a href="/pos.html" class="${activePage === "pos" ? "active" : ""}">${navIcon("pos")}ขายหน้าร้าน</a>
    <a href="/topup.html" class="${activePage === "topup" ? "active" : ""}">${navIcon("topup")}เติมเงิน</a>
    ${isAdmin ? `<a href="/products.html" class="${activePage === "products" ? "active" : ""}">${navIcon("products")}จัดการสินค้า</a>` : ""}
    ${isAdmin ? `<a href="/students.html" class="${activePage === "students" ? "active" : ""}">${navIcon("students")}ทะเบียนนักเรียน</a>` : ""}
    ${isAdmin ? `<a href="/finance.html" class="${activePage === "finance" ? "active" : ""}">${navIcon("finance")}การเงิน/ใบเสร็จ</a>` : ""}
    ${isAdmin ? `<a href="/reports.html" class="${activePage === "reports" ? "active" : ""}">${navIcon("reports")}รายงาน</a>` : ""}
    ${isAdmin ? `<a href="/users.html" class="${activePage === "users" ? "active" : ""}">${navIcon("users")}ผู้ใช้งาน</a>` : ""}
  `;
}

function userInfoHtml() {
  return `
    <span>${Auth.getFullName() || ""} (${Auth.getRole() || ""})</span>
    <button class="secondary" onclick="Auth.logout()">ออกจากระบบ</button>
  `;
}

function renderTopbar(activePage) {
  const el = document.getElementById("topbar");
  if (!el) return;
  el.innerHTML = `
    <div class="brand">${brandHtml()}</div>
    <nav>${navLinksHtml(activePage)}</nav>
    <div class="user-info">${userInfoHtml()}</div>
  `;
}

function renderSidebar(activePage) {
  const el = document.getElementById("sidebar");
  if (!el) return;
  el.innerHTML = `
    <div class="brand">${brandHtml()}</div>
    <nav>${navLinksHtml(activePage)}</nav>
    <div class="user-info">${userInfoHtml()}</div>
  `;
}

function renderPageHeader(target, { eyebrow, title, subtitle, actionHtml }) {
  const el = typeof target === "string" ? document.getElementById(target) : target;
  if (!el) return;
  el.innerHTML = `
    <div class="heading">
      ${eyebrow ? `<span class="eyebrow">${eyebrow}</span>` : ""}
      <h1>${title}</h1>
      ${subtitle ? `<p class="subtitle">${subtitle}</p>` : ""}
    </div>
    ${actionHtml ? `<div class="actions">${actionHtml}</div>` : ""}
  `;
  el.className = "page-header";
}

function emptyStateHtml(title, hint) {
  return `<div class="empty-state">
    <svg class="empty-icon" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M3 10 6 4h12l3 6"/><path d="M3 10v8a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-8"/><path d="M3 10h6a3 3 0 0 0 6 0h6"/></svg>
    <div class="empty-title">${title}</div>
    ${hint ? `<div class="empty-hint">${hint}</div>` : ""}
  </div>`;
}

function formatMoney(value) {
  return Number(value).toLocaleString("th-TH", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
