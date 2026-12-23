import { CanvasDocument, TextDocument } from "./documents.js";
import { linkedCanvases } from "./markdown.js";
import { Observable } from "./observable.js";

const PAUSE_MS = 600;
const UNDO_MS = 15000;

/**
 * A note that is open in the page.
 *
 * The text decides which canvas there is: the first one that it links to. Removing
 * the link moves the drawing to the trash, and writing it again (also with Ctrl+Z)
 * brings it back.
 */
export class NoteSession extends Observable {
  /** The canvas that was removed last, while it can still be undone. */
  removed = null;
  problem = "";
  #drawings;
  #linked;
  #trash = new Set();
  #documents = new Map();
  #timer = null;
  #working = Promise.resolve();

  constructor(api, note) {
    super();
    this.api = api;
    this.id = note.id;
    this.text = new TextDocument(api, note, () => this.notify());
    this.#drawings = new Set(note.drawings);
    this.#linked = new Set(linkedCanvases(note.text));
  }

  get canvas() {
    const name = [...this.#linked].find((linked) => this.#drawings.has(linked));
    if (!name) return null;
    if (!this.#documents.has(name)) {
      const document = new CanvasDocument(this.api, this.id, name, () => this.notify());
      this.#documents.set(name, document);
    }
    return this.#documents.get(name);
  }

  /** The files that this page may have to save. */
  get documents() {
    const canvases = [...this.#documents.values()].filter(({ name }) => this.#drawings.has(name));
    return [this.text, ...canvases].filter((document) => document.saver);
  }

  /** The most serious status of all the files. */
  get status() {
    const present = new Set(this.documents.map((document) => document.saver.status));
    return ["conflict", "error", "pending"].find((status) => present.has(status)) ?? "saved";
  }

  updateText(text) {
    if (text === this.text.text) return;
    this.text.update(text);
    clearTimeout(this.#timer);
    // Wait, because a link is broken for a moment while someone edits it.
    this.#timer = setTimeout(() => this.followLinks(), PAUSE_MS);
  }

  /** Create the file. The caller writes its link in the note. */
  async createCanvas() {
    const name = await this.api.createCanvas(this.id);
    this.#drawings.add(name);
    this.removed = null;
    return name;
  }

  /** Take the version of the disk, without removing the canvases it does not link. */
  async reloadText() {
    await this.text.reload();
    this.#linked = new Set(linkedCanvases(this.text.text));
    this.notify();
  }

  /** Make the canvases match the links of the text. */
  followLinks() {
    clearTimeout(this.#timer);
    this.#working = this.#working.then(() => this.#followLinks()).catch((error) => {
      this.problem = error.message;
      this.notify();
    });
    return this.#working;
  }

  async #followLinks() {
    const linked = new Set(linkedCanvases(this.text.text));
    for (const name of this.#linked) {
      if (linked.has(name) || !this.#drawings.has(name)) continue;
      await this.#documents.get(name)?.saver?.flush();
      await this.api.removeDrawing(this.id, name);
      this.#drawings.delete(name);
      this.#trash.add(name);
      this.#offerUndo(name);
    }
    for (const name of linked) {
      if (!this.#trash.has(name)) continue;
      await this.api.restoreDrawing(this.id, name);
      this.#trash.delete(name);
      this.#drawings.add(name);
      if (this.removed === name) this.removed = null;
    }
    this.#linked = linked;
    this.problem = "";
    this.notify();
  }

  #offerUndo(name) {
    this.removed = name;
    setTimeout(() => {
      if (this.removed !== name) return;
      this.removed = null; // Ctrl+Z in the text still works.
      this.notify();
    }, UNDO_MS);
  }

  async flush() {
    await this.followLinks();
    await Promise.all(this.documents.map((document) => document.saver.flush()));
  }

  /** The URL of each drawing, for the preview. The caller has to revoke them. */
  async imageUrls() {
    const urls = new Map();
    for (const name of this.#drawings) {
      const { blob } = await this.api.readDrawing(this.id, name);
      urls.set(name, URL.createObjectURL(blob));
    }
    return urls;
  }
}
