import { createRoot } from "react-dom/client";
import "@fontsource-variable/inter/wght.css";
import "./styles/index.css";
import { installSandbox } from "./lib/sandbox";
import { App } from "./app/App";

installSandbox();

createRoot(document.querySelector("#root")!).render(<App />);
