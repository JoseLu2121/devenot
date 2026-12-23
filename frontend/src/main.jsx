import "./assets.js";
import "@excalidraw/excalidraw/index.css";
import "./style.css";
import { createRoot } from "react-dom/client";
import { Api } from "./api.js";
import { App } from "./App.jsx";

// The address ends in "#<token>" or "#<token>/<note>".
const [token, noteId] = window.location.hash.slice(1).split("/");
createRoot(document.getElementById("root")).render(
  <App api={new Api(token)} initialNoteId={noteId} />,
);
