/** Something that React components can follow with `useObservable`. */
export class Observable {
  #listeners = new Set();
  #revision = 0;

  subscribe = (listener) => {
    this.#listeners.add(listener);
    return () => this.#listeners.delete(listener);
  };

  revision = () => this.#revision;

  notify() {
    this.#revision += 1;
    for (const listener of this.#listeners) listener();
  }
}
