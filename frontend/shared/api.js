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
  setSession({ access_token, role, full_name }) {
    localStorage.setItem("token", access_token);
    localStorage.setItem("role", role);
    localStorage.setItem("full_name", full_name);
  },
  clearSession() {
    localStorage.removeItem("token");
    localStorage.removeItem("role");
    localStorage.removeItem("full_name");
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

async function apiRequest(method, path, body) {
  const headers = { "Content-Type": "application/json" };
  const token = Auth.getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(path, {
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
    const message = data.detail || `เกิดข้อผิดพลาด (${res.status})`;
    throw new Error(typeof message === "string" ? message : JSON.stringify(message));
  }
  return data;
}

const Api = {
  get: (path) => apiRequest("GET", path),
  post: (path, body) => apiRequest("POST", path, body),
  put: (path, body) => apiRequest("PUT", path, body),
  del: (path) => apiRequest("DELETE", path),
};

function renderTopbar(activePage) {
  const el = document.getElementById("topbar");
  if (!el) return;
  const isAdmin = Auth.getRole() === "admin";
  el.innerHTML = `
    <div class="brand">🍡 ระบบขายขนม</div>
    <nav>
      <a href="/pos.html" class="${activePage === "pos" ? "active" : ""}">ขายหน้าร้าน</a>
      <a href="/topup.html" class="${activePage === "topup" ? "active" : ""}">เติมเงิน</a>
      ${isAdmin ? `<a href="/products.html" class="${activePage === "products" ? "active" : ""}">จัดการสินค้า</a>` : ""}
      ${isAdmin ? `<a href="/students.html" class="${activePage === "students" ? "active" : ""}">ทะเบียนนักเรียน</a>` : ""}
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
