import { ConflictError } from "./api.js";

const PAUSE_MS = 800; // Save when the user stops for a moment...
const MAX_WAIT_MS = 5000; // ...and also if they never do.
const RETRY_MS = 3000;

/**
 * Saves one file by itself.
 *
 * `write(version)` saves the current content over that version and returns the new
 * one. The status is "saved", "pending", "error" or "conflict".
 */
export class AutoSaver {
  status = "saved";
  error = "";
  #write;
  #onStatus;
  #version;
  #timer = null;
  #waitingSince = null;
  #isDirty = false;
  #running = null;

  constructor({ version, write, onStatus }) {
    this.#version = version;
    this.#write = write;
    this.#onStatus = onStatus;
  }

  /** The content changed. */
  touch() {
    this.#isDirty = true;
    if (this.status === "conflict") return; // The user has to choose first.
    this.#waitingSince ??= Date.now();
    const left = this.#waitingSince + MAX_WAIT_MS - Date.now();
    this.#schedule(Math.max(0, Math.min(PAUSE_MS, left)));
    if (this.status !== "error") this.#report("pending");
  }

  /** Save now what is not saved yet. */
  async flush() {
    clearTimeout(this.#timer);
    while (this.#running || (this.#isDirty && this.status !== "conflict")) {
      this.#running ??= this.#save().finally(() => (this.#running = null));
      await this.#running;
      if (this.status === "error") return;
    }
  }

  /** Solve a conflict by replacing what is on disk. */
  overwrite() {
    this.#version = null;
    this.#isDirty = true;
    this.#report("pending");
    return this.flush();
  }

  /** Solve a conflict by taking what is on disk. */
  accept(version) {
    this.#version = version;
    this.#isDirty = false;
    this.#report("saved");
  }

  async #save() {
    this.#isDirty = false;
    this.#waitingSince = null;
    try {
      this.#version = await this.#write(this.#version);
      this.#report(this.#isDirty ? "pending" : "saved");
    } catch (error) {
      this.#isDirty = true;
      if (error instanceof ConflictError) {
        this.#report("conflict", error.message);
      } else {
        this.#report("error", error.message);
        this.#schedule(RETRY_MS);
      }
    }
  }

  #schedule(delay) {
    clearTimeout(this.#timer);
    this.#timer = setTimeout(() => this.flush(), delay);
  }

  #report(status, error = "") {
    this.status = status;
    this.error = error;
    this.#onStatus();
  }
}
