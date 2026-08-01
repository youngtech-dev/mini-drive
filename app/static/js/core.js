/* ---------- Theme ---------- */
const themeToggle = {
  init() {
    const saved = localStorage.getItem('theme');
    const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
    const theme = saved || (prefersDark ? 'dark' : 'light');
    document.documentElement.setAttribute('data-theme', theme);
  },
  toggle() {
    const current = document.documentElement.getAttribute('data-theme');
    const next = current === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    localStorage.setItem('theme', next);
  }
};
themeToggle.init();

/* ---------- API Layer ---------- */
const API = {
  getCookie(name) {
    const v = `; ${document.cookie}`;
    const parts = v.split(`; ${name}=`);
    if (parts.length === 2) return parts.pop().split(';').shift();
  },
  async request(method, endpoint, data = null, isFormData = false) {
    const headers = {};
    if (!isFormData && data) headers['Content-Type'] = 'application/json';
    const csrf = this.getCookie('csrf_access_token');
    if (csrf && ['POST','PATCH','DELETE','PUT'].includes(method)) {
      headers['X-CSRF-TOKEN'] = csrf;
    }
    const opts = { method, headers, credentials: 'same-origin' };
    if (data) opts.body = isFormData ? data : JSON.stringify(data);
    try {
      const res = await fetch(endpoint, opts);
      if (res.status === 401) {
        const json = await res.json().catch(() => ({}));
        window.location.href = json.redirect_url || '/login';
        return null;
      }
      if (!res.ok) {
        const json = await res.json().catch(() => ({ message: `HTTP ${res.status}` }));
        throw new Error(json.message || `HTTP ${res.status}`);
      }
      if (res.status === 204) return null;
      const ct = res.headers.get('content-type');
      if (ct && ct.includes('application/json')) return await res.json();
      return await res.text();
    } catch (err) {
      if (err.message === 'Failed to fetch') throw new Error('Network error. Check your connection.');
      throw err;
    }
  },
  get(endpoint) { return this.request('GET', endpoint); },
  post(endpoint, data) { return this.request('POST', endpoint, data); },
  patch(endpoint, data) { return this.request('PATCH', endpoint, data); },
  delete(endpoint) { return this.request('DELETE', endpoint); },
  upload(endpoint, formData, onProgress) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      const csrf = this.getCookie('csrf_access_token');
      xhr.open('POST', endpoint);
      if (csrf) xhr.setRequestHeader('X-CSRF-TOKEN', csrf);
      xhr.withCredentials = true;
      xhr.upload.addEventListener('progress', (e) => {
        if (e.lengthComputable) onProgress?.(e.loaded / e.total);
      });
      xhr.addEventListener('load', () => {
        if (xhr.status === 401) {
          try { const j = JSON.parse(xhr.responseText); window.location.href = j.redirect_url || '/login'; } catch {}
          resolve(null); return;
        }
        if (xhr.status >= 200 && xhr.status < 300) {
          try { resolve(JSON.parse(xhr.responseText)); } catch { resolve(xhr.responseText); }
        } else {
          try { const j = JSON.parse(xhr.responseText); reject(new Error(j.message || `HTTP ${xhr.status}`)); }
          catch { reject(new Error(`HTTP ${xhr.status}`)); }
        }
      });
      xhr.addEventListener('error', () => reject(new Error('Upload failed')));
      xhr.send(formData);
    });
  }
};

/* ---------- UI Utilities ---------- */
const UI = {
  toast(message, type = 'info', duration = 4000) {
    let container = document.getElementById('toast-container');
    if (!container) {
      container = document.createElement('div');
      container.id = 'toast-container';
      container.className = 'toast-container';
      document.body.appendChild(container);
    }
    const el = document.createElement('div');
    el.className = `toast toast-${type}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => el.remove(), duration);
  },
  modal(id) {
    const el = document.getElementById(id);
    return {
      open() { el.classList.add('active'); document.body.style.overflow = 'hidden'; },
      close() { el.classList.remove('active'); document.body.style.overflow = ''; }
    };
  },
  confirm({ title, message, onConfirm, confirmText = 'Confirm', danger = false }) {
    const id = 'confirm-modal';
    let el = document.getElementById(id);
    if (!el) {
      el = document.createElement('div');
      el.id = id; el.className = 'modal-overlay';
      el.innerHTML = `
        <div class="modal">
          <div class="modal-header"><h3 class="modal-title">${title}</h3><button class="btn btn-ghost btn-sm close-btn">&times;</button></div>
          <div class="modal-body"><p class="message"></p></div>
          <div class="modal-footer">
            <button class="btn btn-ghost cancel-btn">Cancel</button>
            <button class="btn confirm-btn">${confirmText}</button>
          </div>
        </div>`;
      document.body.appendChild(el);
    }
    el.querySelector('.modal-title').textContent = title;
    el.querySelector('.message').textContent = message;
    const confirmBtn = el.querySelector('.confirm-btn');
    confirmBtn.textContent = confirmText;
    confirmBtn.className = `btn confirm-btn ${danger ? 'btn-danger' : 'btn-primary'}`;
    const m = this.modal(id);
    const close = () => m.close();
    el.querySelector('.close-btn').onclick = close;
    el.querySelector('.cancel-btn').onclick = close;
    confirmBtn.onclick = () => { close(); onConfirm(); };
    m.open();
  },
  formatDate(str) { return str ? new Date(str).toLocaleString() : ''; },
  getFileIcon(ext) {
    const map = { pdf:'📄', txt:'📝', md:'📝', json:'📋', csv:'📊', jpg:'🖼️', jpeg:'🖼️', png:'🖼️', gif:'🖼️', svg:'🎨', mp3:'🎵', mp4:'🎬', zip:'📦', py:'🐍', html:'🌐', css:'🎨', js:'⚡', gitignore:'🔧' };
    return map[ext] || '📎';
  },
  getFileType(ext) {
    if (['jpg','jpeg','png','gif','svg'].includes(ext)) return 'image';
    if (['mp4'].includes(ext)) return 'video';
    if (['mp3'].includes(ext)) return 'audio';
    if (ext === 'pdf') return 'pdf';
    if (['txt','md','json','csv','py','html','css','js','gitignore'].includes(ext)) return 'text';
    return 'unknown';
  },
  loading(btn, isLoading) {
    btn.disabled = isLoading;
    const spinner = btn.querySelector('.spinner');
    if (spinner) spinner.style.display = isLoading ? 'inline-block' : 'none';
  }
};

/* ---------- Global Modal Close ---------- */
document.addEventListener('click', (e) => {
  if (e.target.classList.contains('modal-overlay')) {
    e.target.classList.remove('active');
    document.body.style.overflow = '';
  }
  const close = e.target.closest('.close-btn, .cancel-btn');
  if (close) {
    const modal = close.closest('.modal-overlay');
    if (modal) { modal.classList.remove('active'); document.body.style.overflow = ''; }
  }
});