import { exportToSvg, getSceneVersion, loadFromBlob } from "@excalidraw/excalidraw";
import { AutoSaver } from "./autosaver.js";

/** The Markdown of a note. */
export class TextDocument {
  name = "note.md";

  constructor(api, { id, text, version }, onStatus) {
    this.api = api;
    this.id = id;
    this.text = text;
    this.saver = new AutoSaver({
      version,
      write: (base) => api.saveText(id, this.text, base),
      onStatus,
    });
  }

  update(text) {
    this.text = text;
    this.saver.touch();
  }

  async reload() {
    const { text, version } = await this.api.readNote(this.id);
    this.text = text;
    this.saver.accept(version);
  }
}

/** The drawing of a note. It stays in memory while it is not shown. */
export class CanvasDocument {
  scene = null;
  saver = null;
  #savedMark = "";
  #showReloaded = () => {};

  constructor(api, id, name, onStatus) {
    this.api = api;
    this.id = id;
    this.name = name;
    this.onStatus = onStatus;
  }

  async load() {
    if (this.scene) return;
    const version = await this.#read();
    this.saver = new AutoSaver({
      version,
      write: async (base) =>
        this.api.saveCanvas(this.id, this.name, await this.#toSvg(), base),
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
    const mark = CanvasDocument.#markOf(elements, appState);
    this.scene = { elements, appState, files };
    if (mark === this.#savedMark) return;
    this.#savedMark = mark;
    this.saver.touch();
  }

  async #read() {
    const { blob, version } = await this.api.readDrawing(this.id, this.name);
    const { elements, appState, files } = await loadFromBlob(blob, null, null);
    this.scene = { elements, appState, files };
    this.#savedMark = CanvasDocument.#markOf(elements, appState);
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
