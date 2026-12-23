import { Observable } from "./observable.js";

const COOKIE = "devenot-theme";
const ONE_YEAR = 365 * 24 * 60 * 60;

/** Light or dark: what the user chose or, until then, what the system says. */
class Theme extends Observable {
  #system = window.matchMedia("(prefers-color-scheme: dark)");
  // The port changes each time, and cookies are the only storage that ignores it.
  #choice = document.cookie.match(new RegExp(`${COOKIE}=(light|dark)`))?.[1];

  constructor() {
    super();
    this.#system.addEventListener("change", () => this.#apply());
    this.#apply();
  }

  get name() {
    return this.#choice ?? (this.#system.matches ? "dark" : "light");
  }

  get opposite() {
    return this.name === "dark" ? "light" : "dark";
  }

  toggle() {
    this.#choice = this.opposite;
    document.cookie = `${COOKIE}=${this.#choice}; max-age=${ONE_YEAR}; path=/; samesite=strict`;
    this.#apply();
  }

  #apply() {
    document.documentElement.dataset.theme = this.name;
    this.notify();
  }
}

export const theme = new Theme();
