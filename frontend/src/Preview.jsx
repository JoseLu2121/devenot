import MarkdownIt from "markdown-it";
import { useEffect, useState } from "react";

// Without `html`, the tags inside a note are shown as text.
const markdown = new MarkdownIt("commonmark", { html: false }).enable(["table", "strikethrough"]);

export function Preview({ session }) {
  const [html, setHtml] = useState("");

  useEffect(() => {
    let isCurrent = true;
    const urls = [];
    const show = async () => {
      await session.flush();
      const images = new Map();
      for (const name of session.drawings) {
        const { blob } = await session.api.readDrawing(name);
        urls.push(URL.createObjectURL(blob));
        images.set(name, urls.at(-1));
      }
      if (isCurrent) setHtml(render(session.text.text, images));
    };
    show();
    return () => {
      isCurrent = false;
      urls.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [session]);

  return <article className="preview" dangerouslySetInnerHTML={{ __html: html }} />;
}

function render(text, images) {
  const tokens = markdown.parse(text.replace(/<!--[\s\S]*?(?:-->|$)/g, ""), {});
  for (const token of tokens) {
    for (const child of token.children ?? []) {
      if (child.type === "image") {
        const source = child.attrGet("src");
        child.attrSet("src", images.get(decodeURIComponent(source)) ?? source);
      } else if (child.type === "link_open") {
        child.attrSet("target", "_blank");
        child.attrSet("rel", "noreferrer");
      }
    }
  }
  return markdown.renderer.render(tokens, markdown.options, {});
}
