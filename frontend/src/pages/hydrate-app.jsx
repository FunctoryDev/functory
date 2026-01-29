// frontend/src/hydrate-app.jsx
import React from "react";
import { hydrateRoot, createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import "./index.css";
import "./css/landing.css";
import "./css/components.css";
import App, { ToastProvider, AuthProvider } from "./App.jsx";
import { SettingsProvider } from "./settings.jsx";

export function runHydration() {
  const container = document.getElementById("root");
  const app = (
    <React.StrictMode>
      <BrowserRouter>
        <ToastProvider>
          <AuthProvider>
            <SettingsProvider>
              <App />
            </SettingsProvider>
          </AuthProvider>
        </ToastProvider>
      </BrowserRouter>
    </React.StrictMode>
  );
  if (container && container.hasChildNodes()) {
    hydrateRoot(container, app);
  } else if (container) {
    createRoot(container).render(app);
  }
}