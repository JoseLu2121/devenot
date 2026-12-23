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
  { document, isNew, isHidden },
  ref,
) {
  const container = useRef(null);
  const view = useRef(null);

  useEffect(() => {
    view.current = new EditorView({
      doc: document.text,
      selection: { anchor: isNew ? firstBlank(document.text) : document.text.length },
      parent: container.current,
      extensions: [
        minimalSetup,
        markdown(),
        syntaxHighlighting(HIGHLIGHT),
        EditorView.lineWrapping,
        EditorView.contentAttributes.of({ "aria-label": "Markdown", spellcheck: "true" }),
        EditorView.updateListener.of((update) => {
          if (update.docChanged) document.update(update.state.doc.toString());
        }),
      ],
    });
    view.current.focus();
    return () => view.current.destroy();
  }, [document, isNew]);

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
