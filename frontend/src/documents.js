import { exportToSvg, getSceneVersion, loadFromBlob } from "@excalidraw/excalidraw";
import { AutoSaver } from "./autosaver.js";

const BOARD_EXTENSION = ".excalidraw.svg";

/** The Markdown of the note. */
class TextDocument {
  name = "note.md";

  constructor(api, { text, version }, onStatus) {
    this.api = api;
    this.text = text;
    this.saver = new AutoSaver({
      version,
      write: (base) => api.saveText(this.text, base),
      onStatus,
    });
  }

  update(text) {
    if (text === this.text) return;
    this.text = text;
    this.saver.touch();
  }

  async reload() {
    const { note } = await this.api.state();
    this.text = note.text;
    this.saver.accept(note.version);
  }
}

/** A whiteboard. It stays in memory when another one is shown. */
class BoardDocument {
  scene = null;
  saver = null;
  #savedMark = "";
  #showReloaded = () => {};

  constructor(api, name, onStatus) {
    this.api = api;
    this.name = name;
    this.onStatus = onStatus;
  }

  get title() {
    return this.name.slice(0, -BOARD_EXTENSION.length).replaceAll("-", " ");
  }

  async load() {
    if (this.scene) return;
    const version = await this.#read();
    this.saver = new AutoSaver({
      version,
      write: async (base) => this.api.saveBoard(this.name, await this.#toSvg(), base),
      onStatus: this.onStatus,
    });
  }

  async reload() {
    this.saver.accept(await this.#read());
    this.#showReloaded(this.scene);
  }

  /** Set what to do when the drawing is read again from the disk. */
  onReload(listener) {
    this.#showReloaded = listener;
    return () => (this.#showReloaded = () => {});
  }

  /** Excalidraw also calls this when only the zoom or the selection changes. */
  update(elements, appState, files) {
    if (appState.isLoading) return;
    const mark = BoardDocument.#markOf(elements, appState);
    this.scene = { elements, appState, files };
    if (mark === this.#savedMark) return;
    this.#savedMark = mark;
    this.saver.touch();
  }

  async #read() {
    const { blob, version } = await this.api.readDrawing(this.name);
    const { elements, appState, files } = await loadFromBlob(blob, null, null);
    this.scene = { elements, appState, files };
    this.#savedMark = BoardDocument.#markOf(elements, appState);
    return version;
  }

  /** The same format as the VS Code extension: an image with its scene inside. */
  async #toSvg() {
    const { elements, appState, files } = this.scene;
    const svg = await exportToSvg({
      elements: elements.filter((element) => !element.isDeleted),
      appState: {
        viewBackgroundColor: appState.viewBackgroundColor,
        exportBackground: true,
        exportEmbedScene: true,
        exportWithDarkMode: false,
      },
      files,
    });
    return svg.outerHTML;
  }

  static #markOf(elements, appState) {
    return `${getSceneVersion(elements)}:${elements.length}:${appState.viewBackgroundColor}`;
  }
}

/** Everything that is open in the page. */
export class NoteSession {
  #listeners = new Set();
  #revision = 0;

  constructor(api, note) {
    this.api = api;
    this.id = note.id;
    this.drawings = new Set(note.drawings);
    const onStatus = () => this.#notify();
    this.text = new TextDocument(api, note, onStatus);
    this.boards = note.drawings
      .filter((name) => name.endsWith(BOARD_EXTENSION))
      .map((name) => new BoardDocument(api, name, onStatus));
  }

  get documents() {
    return [this.text, ...this.boards].filter((document) => document.saver);
  }

  /** The most serious status of all the files. */
  get status() {
    const present = new Set(this.documents.map((document) => document.saver.status));
    return ["conflict", "error", "pending"].find((status) => present.has(status)) ?? "saved";
  }

  async createBoard() {
    const name = await this.api.createBoard();
    const board = new BoardDocument(this.api, name, () => this.#notify());
    this.drawings.add(name);
    this.boards = [...this.boards, board];
    this.#notify();
    return board;
  }

  async flush() {
    await Promise.all(this.documents.map((document) => document.saver.flush()));
  }

  // The two functions that React needs to follow the changes.
  subscribe = (listener) => {
    this.#listeners.add(listener);
    return () => this.#listeners.delete(listener);
  };
  revision = () => this.#revision;

  #notify() {
    this.#revision += 1;
    for (const listener of this.#listeners) listener();
  }
}
