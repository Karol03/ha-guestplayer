import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./styles/tokens.css";
import "./styles/player.css";
import "./styles/responsive.css";
createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
