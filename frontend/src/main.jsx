import "./assets.js";
import "@excalidraw/excalidraw/index.css";
import "./style.css";
import { createRoot } from "react-dom/client";
import { Api } from "./api.js";
import { App } from "./App.jsx";

const api = new Api(window.location.hash.slice(1));
createRoot(document.getElementById("root")).render(<App api={api} />);
