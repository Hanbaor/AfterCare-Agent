import { createRoot } from "react-dom/client";
import "@fontsource-variable/inter/wght.css";
import "./styles/index.css";
import { App } from "./app/App";
import { initNativeBridge } from "./lib/nativeBridge";

initNativeBridge();

createRoot(document.querySelector("#root")!).render(<App />);

if ("serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "localhost")) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  });
}
