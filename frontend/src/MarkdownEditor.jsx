import { markdown } from "@codemirror/lang-markdown";
import { HighlightStyle, syntaxHighlighting } from "@codemirror/language";
import { tags } from "@lezer/highlight";
import { EditorView, minimalSetup } from "codemirror";
import { forwardRef, useEffect, useImperativeHandle, useRef } from "react";

const HIGHLIGHT = HighlightStyle.define([
  { tag: tags.heading1, class: "md-title" },
  { tag: tags.heading, class: "md-heading" },
  { tag: tags.strong, fontWeight: "700" },
  { tag: tags.emphasis, fontStyle: "italic" },
  { tag: [tags.comment, tags.processingInstruction], class: "md-quiet" },
  { tag: tags.monospace, class: "md-code" },
  { tag: [tags.link, tags.url], class: "md-link" },
]);

export const MarkdownEditor = forwardRef(function MarkdownEditor(
  { session, isNew, isHidden },
  ref,
) {
  const container = useRef(null);
  const view = useRef(null);

  useEffect(() => {
    const { text } = session.text;
    view.current = new EditorView({
      doc: text,
      selection: { anchor: isNew ? firstBlank(text) : text.length },
      parent: container.current,
      extensions: [
        minimalSetup,
        markdown(),
        syntaxHighlighting(HIGHLIGHT),
        EditorView.lineWrapping,
        EditorView.contentAttributes.of({ "aria-label": "Markdown", spellcheck: "true" }),
        EditorView.updateListener.of((update) => {
          if (update.docChanged) session.updateText(update.state.doc.toString());
        }),
      ],
    });
    view.current.focus();
    return () => view.current.destroy();
  }, [session, isNew]);

  useImperativeHandle(ref, () => ({
    insertParagraph(text) {
      const { doc, selection } = view.current.state;
      const line = doc.lineAt(selection.main.head);
      const before = line.text.trim() ? "\n\n" : "\n";
      const insert = `${before}${text}\n`;
      view.current.dispatch({
        changes: { from: line.to, insert },
        selection: { anchor: line.to + insert.length }, // Keep writing below it.
      });
    },
    /** Remove every image with this source, and its line if nothing else is there. */
    removeImage(source) {
      const { doc } = view.current.state;
      const escaped = source.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      const image = `!\\[[^\\]]*\\]\\(\\s*<?${escaped}>?[^)]*\\)`;
      const pattern = new RegExp(`^[ \\t]*${image}[ \\t]*(?:\\n(?:[ \\t]*\\n)?|$)|${image}`, "gm");
      const changes = [...doc.toString().matchAll(pattern)].map((match) => ({
        from: match.index,
        to: match.index + match[0].length,
      }));
      view.current.dispatch({ changes });
    },
    replace(text) {
      const { doc } = view.current.state;
      view.current.dispatch({ changes: { from: 0, to: doc.length, insert: text } });
    },
  }));

  return <div ref={container} className="markdown" hidden={isHidden} />;
});

/** The line under the first question of the template. */
function firstBlank(text) {
  const end = text.indexOf("-->\n");
  return end < 0 ? text.length : end + 4;
}
