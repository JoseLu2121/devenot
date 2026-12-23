/** The file changed on disk since this page read it. */
export class ConflictError extends Error {}

/** Talks to the local devenot server. */
export class Api {
  constructor(token) {
    this.token = token;
  }

  state() {
    return this.#json("GET", "state");
  }

  createNote(title) {
    return this.#json("POST", "note", { title });
  }

  async saveText(text, version) {
    return (await this.#json("PUT", "note", { text, version })).version;
  }

  async createBoard() {
    return (await this.#json("POST", "drawings", {})).name;
  }

  async readDrawing(name) {
    const response = await this.#request("GET", `drawings/${encodeURIComponent(name)}`);
    return { blob: await response.blob(), version: response.headers.get("X-Version") };
  }

  async saveBoard(name, svg, version) {
    const path = `drawings/${encodeURIComponent(name)}`;
    return (await this.#json("PUT", path, { svg, version })).version;
  }

  /** Report the state of the note until the server stops. The server stops with us. */
  async followPresence(onStatus) {
    const response = await this.#request("GET", "presence");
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

  async #request(method, path, body) {
    const response = await fetch(`/api/${path}`, {
      method,
      headers: { "X-Devenot-Token": this.token },
      body: body && JSON.stringify(body),
    });
    if (response.ok) return response;
    const { error } = await response.json();
    throw response.status === 409 ? new ConflictError(error) : new Error(error);
  }
}
