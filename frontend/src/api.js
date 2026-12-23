/** The file changed on disk since this page read it. */
export class ConflictError extends Error {}

/** Talks to the local devenot server. */
export class Api {
  constructor(token) {
    this.token = token;
  }

  createNote(title) {
    return this.#json("POST", "notes", { title });
  }

  readNote(id) {
    return this.#json("GET", noteUrl(id));
  }

  async saveText(id, text, version) {
    return (await this.#json("PUT", noteUrl(id), { text, version })).version;
  }

  async createCanvas(id) {
    return (await this.#json("POST", `${noteUrl(id)}/drawings`, {})).name;
  }

  async readDrawing(id, name) {
    const response = await this.#request("GET", drawingUrl(id, name));
    return { blob: await response.blob(), version: response.headers.get("X-Version") };
  }

  async saveCanvas(id, name, svg, version) {
    return (await this.#json("PUT", drawingUrl(id, name), { svg, version })).version;
  }

  /** Move a drawing to the trash of devenot, inside the Git directory. */
  removeDrawing(id, name) {
    return this.#json("DELETE", drawingUrl(id, name));
  }

  restoreDrawing(id, name) {
    return this.#json("POST", `${drawingUrl(id, name)}/restore`);
  }

  /**
   * Report the state of a note until the server stops or `signal` is aborted.
   * The server stops when no page is following it.
   */
  async followPresence(id, onStatus, signal) {
    const path = id ? `${noteUrl(id)}/presence` : "presence";
    const response = await this.#request("GET", path, undefined, signal);
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let rest = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) return;
      const lines = (rest + value).split("\n");
      rest = lines.pop();
      for (const line of lines) onStatus(JSON.parse(line));
    }
  }

  async #json(method, path, body) {
    return (await this.#request(method, path, body)).json();
  }

  async #request(method, path, body, signal) {
    const response = await fetch(`/api/${path}`, {
      method,
      signal,
      headers: { "X-Devenot-Token": this.token },
      body: body && JSON.stringify(body),
    });
    if (response.ok) return response;
    const { error } = await response.json();
    throw response.status === 409 ? new ConflictError(error) : new Error(error);
  }
}

const noteUrl = (id) => `notes/${encodeURIComponent(id)}`;
const drawingUrl = (id, name) => `${noteUrl(id)}/drawings/${encodeURIComponent(name)}`;
