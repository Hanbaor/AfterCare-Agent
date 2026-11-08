import { createRoot } from "react-dom/client";
import "@fontsource-variable/inter/wght.css";
import "./styles/index.css";
import { App } from "./app/App";

createRoot(document.querySelector("#root")!).render(<App />);
