document.addEventListener('DOMContentLoaded', () => {
  const form = document.getElementById('login-form');
  const errorEl = document.getElementById('login-error');
  const submitBtn = document.getElementById('login-submit');

  document.getElementById('theme-toggle')?.addEventListener('click', themeToggle.toggle);

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    errorEl.textContent = '';
    UI.loading(submitBtn, true);

    try {
      const res = await API.post('/api/login', {
        email: form.email.value.trim(),
        password: form.password.value
      });
      if (res && res.redirect_url) window.location.href = res.redirect_url;
    } catch (err) {
      errorEl.textContent = err.message;
    } finally {
      UI.loading(submitBtn, false);
    }
  });
});