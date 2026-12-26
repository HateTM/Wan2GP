import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { AppProviders } from "./app/providers";
import { App } from "./app/App";
import { followHostVisibility } from "./app/visiblePolling";
import "./styles/tokens.css";
import "./styles/app.css";

followHostVisibility();

const container = document.getElementById("root");
if (!container) {
  throw new Error("Cockpit SPA root container #root is missing");
}

createRoot(container).render(
  <StrictMode>
    <AppProviders>
      <App />
    </AppProviders>
  </StrictMode>,
);
