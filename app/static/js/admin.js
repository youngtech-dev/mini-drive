document.addEventListener('DOMContentLoaded', () => {
  document.getElementById('theme-toggle')?.addEventListener('click', themeToggle.toggle);

  /* Sidebar mobile */
  document.getElementById('mobile-menu-btn')?.addEventListener('click', () => {
    document.getElementById('sidebar').classList.toggle('open');
    document.getElementById('sidebar-overlay').classList.toggle('active');
  });
  document.getElementById('sidebar-overlay')?.addEventListener('click', () => {
    document.getElementById('sidebar').classList.remove('open');
    document.getElementById('sidebar-overlay').classList.remove('active');
  });

  /* Users */
  async function loadUsers() {
    const tbody = document.getElementById('users-body');
    try {
      const users = await API.get('/api/users');
      tbody.innerHTML = users.map(u => `<tr><td>${u.id}</td><td>${u.email}</td></tr>`).join('');
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="2" style="color:var(--danger)">${err.message}</td></tr>`;
    }
  }

  /* Logs */
  async function loadLogs() {
    const container = document.getElementById('logs-container');
    try {
      const logs = await API.get('/api/logs');
      container.innerHTML = logs.map(l => `<div class="log-line">${escapeHtml(l)}</div>`).join('');
      container.scrollTop = container.scrollHeight;
    } catch (err) {
      container.innerHTML = `<div style="color:var(--danger)">${err.message}</div>`;
    }
  }

  function escapeHtml(t) { const d = document.createElement('div'); d.textContent = t; return d.innerHTML; }

  /* Create user */
  const createModal = UI.modal('create-user-modal');
  document.getElementById('btn-create-user')?.addEventListener('click', () => createModal.open());
  document.getElementById('form-create-user')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
      await API.post('/api/user/create', {
        email: document.getElementById('new-user-email').value.trim(),
        password: document.getElementById('new-user-password').value
      });
      UI.toast('User created', 'success');
      createModal.close();
      e.target.reset();
      loadUsers();
    } catch (err) { UI.toast(err.message, 'error'); }
  });

  /* Logout */
  document.getElementById('btn-logout')?.addEventListener('click', async () => {
    try { const res = await API.post('/api/logout'); window.location.href = res?.redirect_url || '/login'; }
    catch (err) { UI.toast(err.message, 'error'); }
  });

  loadUsers();
  loadLogs();
});