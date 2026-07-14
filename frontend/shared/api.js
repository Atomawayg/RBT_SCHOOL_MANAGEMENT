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

function renderTopbar(activePage) {
  const el = document.getElementById("topbar");
  if (!el) return;
  const isAdmin = Auth.getRole() === "admin";
  el.innerHTML = `
    <div class="brand">🍡 ระบบขายขนม</div>
    <nav>
      ${isAdmin ? `<a href="/dashboard.html" class="${activePage === "dashboard" ? "active" : ""}">แดชบอร์ด</a>` : ""}
      <a href="/pos.html" class="${activePage === "pos" ? "active" : ""}">ขายหน้าร้าน</a>
      <a href="/topup.html" class="${activePage === "topup" ? "active" : ""}">เติมเงิน</a>
      ${isAdmin ? `<a href="/products.html" class="${activePage === "products" ? "active" : ""}">จัดการสินค้า</a>` : ""}
      ${isAdmin ? `<a href="/students.html" class="${activePage === "students" ? "active" : ""}">ทะเบียนนักเรียน</a>` : ""}
      ${isAdmin ? `<a href="/finance.html" class="${activePage === "finance" ? "active" : ""}">การเงิน/ใบเสร็จ</a>` : ""}
      ${isAdmin ? `<a href="/reports.html" class="${activePage === "reports" ? "active" : ""}">รายงาน</a>` : ""}
      ${isAdmin ? `<a href="/users.html" class="${activePage === "users" ? "active" : ""}">ผู้ใช้งาน</a>` : ""}
    </nav>
    <div class="user-info">
      <span>${Auth.getFullName() || ""} (${Auth.getRole() || ""})</span>
      <button class="secondary" onclick="Auth.logout()">ออกจากระบบ</button>
    </div>
  `;
}

function formatMoney(value) {
  return Number(value).toLocaleString("th-TH", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
