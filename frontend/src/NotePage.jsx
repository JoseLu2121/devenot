import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { BoardPane } from "./BoardPane.jsx";
import { Header } from "./Header.jsx";
import { MarkdownEditor } from "./MarkdownEditor.jsx";
import { Preview } from "./Preview.jsx";

const STATUS_TEXT = {
  saved: "Saved",
  pending: "Saving…",
  error: "Not saved, trying again",
  conflict: "Not saved",
};

export function NotePage({ session, isNew, isCommitted, problem, onStartAnother }) {
  useSyncExternalStore(session.subscribe, session.revision);
  const [isPreview, setIsPreview] = useState(false);
  const editor = useRef(null);
  useSaveBeforeLeaving(session);

  const createBoard = async () => {
    const board = await session.createBoard();
    const title = board.title[0].toUpperCase() + board.title.slice(1);
    editor.current.insertParagraph(`![${title}](${board.name})`);
    return board;
  };

  return (
    <div className="page">
      <Header>
        <span className="note-id">{session.id}</span>
        <span className={`status ${session.status}`} role="status">
          {STATUS_TEXT[session.status]}
        </span>
        <button aria-pressed={isPreview} onClick={() => setIsPreview(!isPreview)}>
          Preview
        </button>
      </Header>
      {problem && <p className="banner problem">{problem}</p>}
      {isCommitted && (
        <p className="banner">
          This note is linked to a commit. Changes you make now need another one.
          <button onClick={onStartAnother}>Start another note</button>
        </p>
      )}
      <Conflicts session={session} editor={editor} />
      <main className="panes">
        <section className="writing" aria-label="Note">
          <MarkdownEditor ref={editor} document={session.text} isNew={isNew} isHidden={isPreview} />
          {isPreview && <Preview session={session} />}
        </section>
        <BoardPane session={session} onCreate={createBoard} />
      </main>
    </div>
  );
}

/** Never choose for the user which version survives. */
function Conflicts({ session, editor }) {
  const conflicts = session.documents.filter(({ saver }) => saver.status === "conflict");
  return conflicts.map((document) => (
    <p key={document.name} className="banner problem">
      {document.name} was changed by another program.
      <button
        onClick={async () => {
          await document.reload();
          if (document === session.text) editor.current.replace(document.text);
        }}
      >
        Use that version
      </button>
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
