// Plays the versions of a note that `devenot record --replay` kept.
"use strict";

class Replay {
  static FRAME_MS = 400;

  constructor(section) {
    this.frames = JSON.parse(section.querySelector("script").textContent);
    this.stage = section.querySelector(".stage");
    this.button = section.querySelector("button");
    this.slider = section.querySelector("input");
    this.label = section.querySelector("output");
    this.timer = null;

    this.slider.max = this.frames.length - 1;
    this.slider.addEventListener("input", () => {
      this.pause();
      this.show();
    });
    this.button.addEventListener("click", () => (this.timer ? this.pause() : this.play()));
    this.show();
    section.hidden = false;
  }

  get position() {
    return Number(this.slider.value);
  }

  play() {
    if (this.position === this.frames.length - 1) this.slider.value = 0;
    this.show();
    this.button.textContent = "Pause";
    this.timer = setInterval(() => {
      this.slider.value = this.position + 1;
      this.show();
      if (this.position === this.frames.length - 1) this.pause();
    }, Replay.FRAME_MS);
  }

  pause() {
    clearInterval(this.timer);
    this.timer = null;
    this.button.textContent = "Play";
  }

  // Each file looks as it did in its latest version up to this moment.
  show() {
    const latest = new Map();
    for (const frame of this.frames.slice(0, this.position + 1)) latest.set(frame.file, frame);
    this.stage.replaceChildren(...[...latest.values()].map(Replay.draw).filter(Boolean));

    const { session, t } = this.frames[this.position];
    const seconds = String(t % 60).padStart(2, "0");
    this.label.textContent = `Session ${session}, ${Math.floor(t / 60)}:${seconds}`;
  }

  static draw(frame) {
    if (frame.text !== null) {
      const text = document.createElement("pre");
      text.textContent = frame.text;
      return text;
    }
    if (frame.src === null) return null;
    const image = document.createElement("img");
    image.src = frame.src;
    image.alt = frame.file;
    return image;
  }
}

new Replay(document.getElementById("replay"));
