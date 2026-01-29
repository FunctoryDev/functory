// frontend/renderer/+onRenderClient.jsx

import React from "react";
import { hydrateRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import App, { ToastProvider, AuthProvider } from "../src/App.jsx";
import { SettingsProvider } from "../src/settings.jsx";

export async function onRenderClient(pageContext) {
  const { pageProps } = pageContext;
  const container = document.getElementById("root");

  hydrateRoot(
    container,
    <React.StrictMode>
      <BrowserRouter>
        <ToastProvider>
          <AuthProvider>
            <SettingsProvider>
              <App pageProps={pageProps} />
            </SettingsProvider>
          </AuthProvider>
        </ToastProvider>
      </BrowserRouter>
    </React.StrictMode>
  );
}
