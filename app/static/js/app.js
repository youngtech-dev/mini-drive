document.addEventListener('DOMContentLoaded', () => {
  /* ---------- DOM refs ---------- */
  const els = {
    grid: document.getElementById('items-grid'),
    breadcrumbs: document.getElementById('breadcrumbs'),
    emptyState: document.getElementById('empty-state'),
    uploadInput: document.getElementById('upload-input'),
    uploadProgress: document.getElementById('upload-progress'),
    progressBar: document.querySelector('#upload-progress .progress-bar'),
    sidebar: document.getElementById('sidebar'),
    overlay: document.getElementById('sidebar-overlay'),
    dragOverlay: document.getElementById('drag-overlay'),
    contextMenu: document.getElementById('context-menu'),
  };

  const modals = {
    newFolder: UI.modal('new-folder-modal'),
    rename: UI.modal('rename-modal'),
    move: UI.modal('move-modal'),
    preview: UI.modal('preview-modal'),
    settings: UI.modal('settings-modal'),
  };

  let state = {
    currentFolder: null,
    folderCache: new Map(),
    contextTarget: null,
    renameTarget: null,
    moveTarget: null,
  };

  /* ---------- Sidebar & Theme ---------- */
  document.getElementById('mobile-menu-btn')?.addEventListener('click', toggleSidebar);
  els.overlay?.addEventListener('click', toggleSidebar);
  document.getElementById('theme-toggle')?.addEventListener('click', themeToggle.toggle);

  function toggleSidebar() {
    els.sidebar.classList.toggle('open');
    els.overlay.classList.toggle('active');
  }

  /* ---------- Navigation ---------- */
  async function loadFolder(folderId) {
    try {
      els.grid.innerHTML = '<div class="empty-state"><span class="spinner icon-lg"></span><p>Loading...</p></div>';
      els.emptyState.style.display = 'none';
      const endpoint = folderId ? `/api/folder/${folderId}` : '/api/root';
      const data = await API.get(endpoint);
      if (!data) return;
      state.currentFolder = data;
      state.folderCache.set(data.id, data);
      render();
    } catch (err) {
      UI.toast(err.message, 'error');
      els.grid.innerHTML = `<div class="empty-state"><p>${err.message}</p></div>`;
    }
  }

  function render() {
    const f = state.currentFolder;
    if (!f) return;

    /* Breadcrumbs */
    els.breadcrumbs.innerHTML = f.breadcrumbs.map((crumb, i) => {
      const isLast = i === f.breadcrumbs.length - 1;
      return `<div class="breadcrumb-item">
        ${i > 0 ? '<span class="breadcrumb-sep">/</span>' : ''}
        ${isLast ? `<span>${crumb[1]}</span>` : `<a href="#" data-folder="${crumb[0]}">${crumb[1]}</a>`}
      </div>`;
    }).join('');

    /* Items */
    const items = [
      ...f.sub_folders.map(x => ({ ...x, type: 'folder' })),
      ...f.files.map(x => ({ ...x, type: 'file', ext: x.file_name.split('.').pop() }))
    ];

    if (items.length === 0) {
      els.grid.style.display = 'none';
      els.emptyState.style.display = 'block';
    } else {
      els.grid.style.display = '';
      els.emptyState.style.display = 'none';
      els.grid.innerHTML = items.map(item => `
        <div class="item-card" data-id="${item.id}" data-type="${item.type}"
             data-name="${item.file_name || item.folder_name}" data-ext="${item.ext || ''}">
          <div class="item-icon icon-lg">${item.type === 'folder' ? '📁' : UI.getFileIcon(item.ext)}</div>
          <div class="item-name">${item.folder_name || item.file_name}</div>
          ${item.type === 'file' ? `<div class="item-meta">${UI.formatDate(item.created_at)}</div>` : ''}
          <div class="item-actions">
            <button class="btn btn-ghost btn-sm action-menu" aria-label="Actions">⋮</button>
          </div>
        </div>
      `).join('');
      attachItemListeners();
    }
  }

  function attachItemListeners() {
    document.querySelectorAll('.item-card').forEach(card => {
      card.addEventListener('click', (e) => {
        if (e.target.closest('.action-menu')) return;
        if (card.dataset.type === 'folder') loadFolder(card.dataset.id);
        else openPreview(card.dataset);
      });
      card.addEventListener('contextmenu', (e) => { e.preventDefault(); showContextMenu(e, card.dataset); });
      card.querySelector('.action-menu')?.addEventListener('click', (e) => {
        e.stopPropagation();
        const rect = e.currentTarget.getBoundingClientRect();
        showContextMenu({ clientX: rect.left, clientY: rect.bottom }, card.dataset);
      });
    });
  }

  els.breadcrumbs.addEventListener('click', (e) => {
    if (e.target.dataset.folder) { e.preventDefault(); loadFolder(e.target.dataset.folder); }
  });

  /* ---------- Context Menu ---------- */
  function showContextMenu(e, data) {
    state.contextTarget = data;
    const isFolder = data.type === 'folder';
    const html = [
      !isFolder ? `<button data-action="view">👁️ View</button>` : '',
      !isFolder ? `<button data-action="download">⬇️ Download</button>` : '',
      `<button data-action="rename">✏️ Rename</button>`,
      `<button data-action="move">📂 Move</button>`,
      `<button data-action="delete" class="danger">🗑️ Delete</button>`
    ].filter(Boolean).join('');
    els.contextMenu.innerHTML = html;
    els.contextMenu.style.display = 'flex';
    els.contextMenu.style.left = `${Math.min(e.clientX, window.innerWidth - 170)}px`;
    els.contextMenu.style.top = `${Math.min(e.clientY, window.innerHeight - 160)}px`;
  }

  els.contextMenu.addEventListener('click', (e) => {
    const btn = e.target.closest('button[data-action]');
    if (!btn) return;
    els.contextMenu.style.display = 'none';
    const action = btn.dataset.action;
    const t = state.contextTarget;
    if (!t) return;
    if (action === 'view') openPreview(t);
    if (action === 'download') downloadFile(t);
    if (action === 'rename') openRename(t);
    if (action === 'move') openMove(t);
    if (action === 'delete') confirmDelete(t);
  });
  document.addEventListener('click', () => els.contextMenu.style.display = 'none');

  /* ---------- Preview ---------- */
  function openPreview(data) {
    const file = state.currentFolder.files.find(f => f.id === data.id);
    if (!file) return;
    const type = UI.getFileType(data.ext);
    document.getElementById('preview-title').textContent = data.name;
    document.getElementById('preview-download').href = file.download_url;
    const body = document.getElementById('preview-body');
    body.innerHTML = '';

    if (type === 'image') body.innerHTML = `<img src="${file.view_url}" alt="${data.name}">`;
    else if (type === 'video') body.innerHTML = `<video src="${file.view_url}" controls></video>`;
    else if (type === 'audio') body.innerHTML = `<audio src="${file.view_url}" controls></audio>`;
    else if (type === 'pdf') body.innerHTML = `<iframe src="${file.view_url}"></iframe>`;
    else if (type === 'text') {
      fetch(file.view_url, { credentials: 'same-origin' })
        .then(r => r.text())
        .then(text => { body.innerHTML = `<pre>${escapeHtml(text)}</pre>`; })
        .catch(() => { body.innerHTML = '<p>Unable to load preview.</p>'; });
    } else {
      body.innerHTML = `<div class="empty-state"><div class="icon-lg">📎</div><p>Preview not available.</p><a class="btn btn-primary" href="${file.download_url}">Download</a></div>`;
    }
    modals.preview.open();
  }

  function escapeHtml(text) {
    const d = document.createElement('div'); d.textContent = text; return d.innerHTML;
  }

  function downloadFile(data) {
    const file = state.currentFolder.files.find(f => f.id === data.id);
    if (file) window.open(file.download_url, '_blank');
  }

  /* ---------- Create Folder ---------- */
  document.getElementById('btn-new-folder')?.addEventListener('click', () => {
    document.getElementById('new-folder-name').value = '';
    modals.newFolder.open();
  });
  document.getElementById('form-new-folder')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const name = document.getElementById('new-folder-name').value.trim();
    if (!name) return;
    try {
      await API.post('/api/folder/create', { folder_name: name, parent_id: state.currentFolder.id });
      UI.toast('Folder created', 'success');
      modals.newFolder.close();
      loadFolder(state.currentFolder.id);
    } catch (err) { UI.toast(err.message, 'error'); }
  });

  /* ---------- Upload ---------- */
  document.getElementById('btn-upload')?.addEventListener('click', () => els.uploadInput.click());
  els.uploadInput?.addEventListener('change', async () => {
    const file = els.uploadInput.files[0];
    if (!file) return;
    await doUpload(file);
    els.uploadInput.value = '';
  });

  async function doUpload(file) {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('parent_id', state.currentFolder.id);
    try {
      els.uploadProgress.style.display = 'block';
      els.progressBar.style.width = '0%';
      await API.upload('/api/file/upload', formData, (p) => { els.progressBar.style.width = `${p * 100}%`; });
      els.uploadProgress.style.display = 'none';
      UI.toast('Upload complete', 'success');
      loadFolder(state.currentFolder.id);
    } catch (err) {
      els.uploadProgress.style.display = 'none';
      UI.toast(err.message, 'error');
    }
  }

  /* ---------- Drag & Drop ---------- */
  ['dragenter','dragover','dragleave','drop'].forEach(ev => document.body.addEventListener(ev, preventDefaults, false));
  function preventDefaults(e) { e.preventDefault(); e.stopPropagation(); }
  document.body.addEventListener('dragenter', () => els.dragOverlay.classList.add('active'));
  els.dragOverlay.addEventListener('dragleave', () => els.dragOverlay.classList.remove('active'));
  els.dragOverlay.addEventListener('drop', (e) => {
    els.dragOverlay.classList.remove('active');
    if (e.dataTransfer.files.length) doUpload(e.dataTransfer.files[0]);
  });

  /* ---------- Rename ---------- */
  function openRename(data) {
    state.renameTarget = data;
    document.getElementById('rename-input').value = data.type === 'folder' ? data.name : data.name.replace(/\.[^.]+$/, '');
    modals.rename.open();
  }
  document.getElementById('form-rename')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const newName = document.getElementById('rename-input').value.trim();
    if (!newName || !state.renameTarget) return;
    try {
      const t = state.renameTarget;
      if (t.type === 'folder') await API.patch(`/api/folder/rename/${t.id}`, { new_folder_name: newName });
      else await API.patch(`/api/file/rename/${t.id}`, { new_file_name: newName });
      UI.toast('Renamed', 'success');
      modals.rename.close();
      loadFolder(state.currentFolder.id);
    } catch (err) { UI.toast(err.message, 'error'); }
  });

  /* ---------- Move ---------- */
  function openMove(data) {
    state.moveTarget = data;
    renderMoveTree(state.currentFolder.breadcrumbs[0][0]);
    modals.move.open();
  }

  async function renderMoveTree(folderId) {
    const container = document.getElementById('move-tree');
    container.innerHTML = '<p>Loading...</p>';
    try {
      let folder = state.folderCache.get(folderId);
      if (!folder) {
        const endpoint = folderId === state.currentFolder.breadcrumbs[0][0] ? '/api/root' : `/api/folder/${folderId}`;
        folder = await API.get(endpoint);
        if (folder) state.folderCache.set(folderId, folder);
      }
      if (!folder) return;

      let html = `<div style="margin-bottom:0.5rem;font-size:0.875rem;">`;
      folder.breadcrumbs.forEach((c, i) => {
        html += `${i > 0 ? ' / ' : ''}<a href="#" class="move-crumb" data-folder="${c[0]}">${c[1]}</a>`;
      });
      html += `</div><div style="display:flex;flex-direction:column;gap:0.25rem;">`;
      folder.sub_folders.forEach(sub => {
        html += `<button class="btn btn-ghost" style="justify-content:flex-start;" data-folder="${sub.id}">📁 ${sub.folder_name}</button>`;
      });
      html += `</div>
        <div style="margin-top:1rem;display:flex;justify-content:space-between;">
          <button class="btn btn-ghost" id="move-up-btn" ${folder.is_root ? 'disabled' : ''}>⬆️ Up</button>
          <button class="btn btn-primary" id="move-select-btn">✅ Select "${folder.folder_name}"</button>
        </div>`;
      container.innerHTML = html;

      container.querySelectorAll('.move-crumb').forEach(a => a.addEventListener('click', (e) => { e.preventDefault(); renderMoveTree(a.dataset.folder); }));
      container.querySelectorAll('[data-folder]').forEach(btn => {
        if (!btn.id) btn.addEventListener('click', () => renderMoveTree(btn.dataset.folder));
      });
      document.getElementById('move-up-btn')?.addEventListener('click', () => {
        if (!folder.is_root) renderMoveTree(folder.breadcrumbs[folder.breadcrumbs.length - 2][0]);
      });
      document.getElementById('move-select-btn')?.addEventListener('click', async () => {
        if (!state.moveTarget) return;
        try {
          const t = state.moveTarget;
          if (t.type === 'folder') await API.patch(`/api/folder/move/${t.id}`, { new_parent_id: folder.id });
          else await API.patch(`/api/file/move/${t.id}`, { new_parent_id: folder.id });
          UI.toast('Moved', 'success');
          modals.move.close();
          loadFolder(state.currentFolder.id);
        } catch (err) { UI.toast(err.message, 'error'); }
      });
    } catch (err) { container.innerHTML = `<p style="color:var(--danger)">${err.message}</p>`; }
  }

  /* ---------- Delete ---------- */
  function confirmDelete(data) {
    UI.confirm({
      title: `Delete ${data.type}?`,
      message: `Permanently delete "${data.name}"?`,
      danger: true, confirmText: 'Delete',
      onConfirm: async () => {
        try {
          if (data.type === 'folder') await API.delete(`/api/folder/delete/${data.id}`);
          else await API.delete(`/api/file/delete/${data.id}`);
          UI.toast('Deleted', 'success');
          loadFolder(state.currentFolder.id);
        } catch (err) { UI.toast(err.message, 'error'); }
      }
    });
  }

  /* ---------- View Toggle ---------- */
  document.getElementById('btn-view-grid')?.addEventListener('click', () => {
    els.grid.classList.remove('items-list'); els.grid.classList.add('items-grid');
  });
  document.getElementById('btn-view-list')?.addEventListener('click', () => {
    els.grid.classList.remove('items-grid'); els.grid.classList.add('items-list');
  });

  /* ---------- Settings ---------- */
  document.getElementById('btn-settings')?.addEventListener('click', () => modals.settings.open());
  document.getElementById('form-email')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
      await API.patch('/api/user/email', { new_email: document.getElementById('settings-email').value.trim() });
      UI.toast('Email updated', 'success');
    } catch (err) { UI.toast(err.message, 'error'); }
  });
  document.getElementById('form-password')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const oldPw = document.getElementById('settings-old-password').value;
    const newPw = document.getElementById('settings-new-password').value;
    const confirmPw = document.getElementById('settings-confirm-password').value;
    if (newPw !== confirmPw) { UI.toast('Passwords do not match', 'error'); return; }
    try {
      await API.patch('/api/user/password', { old_password: oldPw, new_password: newPw });
      UI.toast('Password updated', 'success');
      e.target.reset();
    } catch (err) { UI.toast(err.message, 'error'); }
  });
  document.getElementById('btn-delete-account')?.addEventListener('click', () => {
    UI.confirm({ title: 'Delete Account', message: 'This will erase everything. Are you sure?', danger: true, confirmText: 'Delete Account',
      onConfirm: async () => {
        try { const res = await API.delete('/api/user/delete'); if (res?.redirect_url) window.location.href = res.redirect_url; }
        catch (err) { UI.toast(err.message, 'error'); }
      }
    });
  });

  /* ---------- Logout ---------- */
  document.getElementById('btn-logout')?.addEventListener('click', async () => {
    try { const res = await API.post('/api/logout'); window.location.href = res?.redirect_url || '/login'; }
    catch (err) { UI.toast(err.message, 'error'); }
  });

  /* ---------- Init ---------- */
  loadFolder(null);
});