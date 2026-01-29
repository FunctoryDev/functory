// frontend/src/main.jsx

// 0) Sync token/apiKey depuis le hash AVANT React
(function syncAuthFromHash() {
  const hash = window.location.hash || '';
  if (!hash || hash.length < 2) return;
  const params = new URLSearchParams(hash.slice(1));
  const token = params.get('token');
  const apiKey = params.get('apiKey');
  try {
    if (token) localStorage.setItem('jwt', JSON.stringify(token));
    if (token && !apiKey) localStorage.removeItem('apiKey');
    if (apiKey) localStorage.setItem('apiKey', JSON.stringify(apiKey));
  } catch {}
  if (token || apiKey) {
    window.history.replaceState(null, '', window.location.pathname + window.location.search);
  }
})();

import React from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';

import './index.css';
import './css/landing.css';
import './css/components.css';

import App, { ToastProvider, AuthProvider } from './App.jsx';
import { SettingsProvider, ThemeInitializer } from './settings.jsx'; // ⬅️ provider des paramètres + thème
import makeDroppable from './lib/makeDroppable';

import hljs from 'highlight.js/lib/core';
import 'highlight.js/styles/atom-one-dark.css'

const rootEl = document.getElementById('root');
if (rootEl) {
  createRoot(rootEl).render(
    <React.StrictMode>
      <BrowserRouter>
        <ToastProvider>
          <AuthProvider>
            {/* ⚠️ SettingsProvider DOIT être sous AuthProvider (il consomme useAuth/useApi) */}
            <SettingsProvider>
              <ThemeInitializer>
                <App />
              </ThemeInitializer>
            </SettingsProvider>
          </AuthProvider>
        </ToastProvider>
      </BrowserRouter>
    </React.StrictMode>
  );
}

// === DnD global (après rendu React)
function attachFileDnD() {
  document.querySelectorAll('input[type="file"]').forEach((el) => {
    if (!el.__dndInstalled) makeDroppable(el);
  });
}
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', () => setTimeout(attachFileDnD, 0), { once: true });
} else {
  setTimeout(attachFileDnD, 0);
}
const mo = new MutationObserver(() => attachFileDnD());
mo.observe(document.body, { childList: true, subtree: true });
const isFileDrag = (e) => {
  const types = e?.dataTransfer?.types;
  return types && (types.includes ? types.includes('Files') : types.indexOf('Files') >= 0);
};
window.addEventListener('dragover', (e) => { if (isFileDrag(e)) e.preventDefault(); });
window.addEventListener('drop', (e) => {
  if (isFileDrag(e)) {
    const onInput = e.target?.closest && e.target.closest('input[type="file"]');
    if (!onInput) e.preventDefault();
  }
});
