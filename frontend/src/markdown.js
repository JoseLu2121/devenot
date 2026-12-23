import MarkdownIt from "markdown-it";

const CANVAS_EXTENSION = ".excalidraw.svg";

// Without `html`, the tags inside a note are shown as text.
const markdown = new MarkdownIt("commonmark", { html: false }).enable(["table", "strikethrough"]);

function parse(text) {
  return markdown.parse(text.replace(/<!--[\s\S]*?(?:-->|$)/g, ""), {});
}

function* children(tokens, type) {
  for (const token of tokens) {
    for (const child of token.children ?? []) if (child.type === type) yield child;
  }
}

function sourceOf(image) {
  const source = image.attrGet("src");
  try {
    return decodeURIComponent(source);
  } catch {
    return source;
  }
}

/** The names of the canvases that a note shows, in order. */
export function linkedCanvases(text) {
  const names = [...children(parse(text), "image")].map(sourceOf);
  return names.filter((name) => name.endsWith(CANVAS_EXTENSION) && !name.includes("/"));
}

/** Turn a note into HTML. `images` has the URL of each drawing. */
export function render(text, images) {
  const tokens = parse(text);
  for (const image of children(tokens, "image")) {
    image.attrSet("src", images.get(sourceOf(image)) ?? image.attrGet("src"));
  }
  for (const link of children(tokens, "link_open")) {
    link.attrSet("target", "_blank");
    link.attrSet("rel", "noreferrer");
  }
  return markdown.renderer.render(tokens, markdown.options, {});
}
