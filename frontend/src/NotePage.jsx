import { useEffect, useRef, useState } from "react";
import { Canvas } from "./Canvas.jsx";
import { Header } from "./Header.jsx";
import { MarkdownEditor } from "./MarkdownEditor.jsx";
import { Preview } from "./Preview.jsx";
import { useObservable } from "./useObservable.js";

const STATUS_TEXT = {
  saved: "Saved",
  pending: "Saving…",
  error: "Not saved, trying again",
  conflict: "Not saved",
};

export function NotePage({ session, isNew, isCommitted, problem, onStartAnother }) {
  const { canvas, removed, status } = useObservable(session);
  const [isPreview, setIsPreview] = useState(false);
  const [canvasProblem, setCanvasProblem] = useState("");
  const editor = useRef(null);
  useSaveBeforeLeaving(session);

  const link = (name) => {
    editor.current.insertParagraph(`![Canvas](${name})`);
    return session.followLinks();
  };
  const createCanvas = async () => {
    try {
      await link(await session.createCanvas());
      setCanvasProblem("");
    } catch (error) {
      setCanvasProblem(error.message);
    }
  };
  const deleteCanvas = () => {
    editor.current.removeImage(canvas.name);
    session.followLinks();
  };

  const problems = [problem, session.problem, canvasProblem].filter(Boolean);
  return (
    <div className="page">
      <Header>
        <span className="note-id">{session.id}</span>
        <span className={`status ${status}`} role="status">
          {STATUS_TEXT[status]}
        </span>
        {canvas ? (
          <button onClick={deleteCanvas}>Delete canvas</button>
        ) : (
          <button onClick={createCanvas}>New canvas</button>
        )}
        <button aria-pressed={isPreview} onClick={() => setIsPreview(!isPreview)}>
          Preview
        </button>
      </Header>
      {problems.map((text) => (
        <p key={text} className="banner problem">
          {text}
        </p>
      ))}
      {isCommitted && (
        <p className="banner">
          This note is linked to a commit. Changes you make now need another one.
          <button onClick={onStartAnother}>Start another note</button>
        </p>
      )}
      {removed && (
        <p className="banner">
          Canvas deleted.
          <button onClick={() => link(removed)}>Undo</button>
        </p>
      )}
      <Conflicts session={session} editor={editor} />
      <main className={canvas ? "panes" : "panes only-text"}>
        <section className="writing" aria-label="Note">
          <MarkdownEditor ref={editor} session={session} isNew={isNew} isHidden={isPreview} />
          {isPreview && <Preview key={canvas?.name} session={session} />}
        </section>
        {canvas && <Canvas key={canvas.name} document={canvas} />}
      </main>
    </div>
  );
}

/** Never choose for the user which version survives. */
function Conflicts({ session, editor }) {
  const takeFromDisk = async (document) => {
    if (document !== session.text) return document.reload();
    await session.reloadText();
    return editor.current.replace(session.text.text);
  };
  const conflicts = session.documents.filter(({ saver }) => saver.status === "conflict");
  return conflicts.map((document) => (
    <p key={document.name} className="banner problem">
      {document.name} was changed by another program.
      <button onClick={() => takeFromDisk(document)}>Use that version</button>
      <button onClick={() => document.saver.overwrite()}>Keep mine</button>
    </p>
  ));
}

function useSaveBeforeLeaving(session) {
  useEffect(() => {
    const onHide = () => session.flush();
    const onLeave = (event) => {
      if (session.status === "saved") return;
      session.flush();
      event.preventDefault();
    };
    document.addEventListener("visibilitychange", onHide);
    window.addEventListener("beforeunload", onLeave);
    return () => {
      document.removeEventListener("visibilitychange", onHide);
      window.removeEventListener("beforeunload", onLeave);
    };
  }, [session]);
}
