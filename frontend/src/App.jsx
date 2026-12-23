import { useEffect, useState } from "react";
import { Header } from "./Header.jsx";
import { NotePage } from "./NotePage.jsx";
import { NoteSession } from "./session.js";
import { StartPage } from "./StartPage.jsx";

const STOPPED = "devenot has stopped. Run `devenot open` to keep writing.";

export function App({ api, initialNoteId }) {
  const [noteId, setNoteId] = useState(initialNoteId);
  const [session, setSession] = useState(null);
  const [isNew, setIsNew] = useState(false);
  const [isCommitted, setIsCommitted] = useState(false);
  const [problem, setProblem] = useState("");

  // Reloading the page opens the same note.
  useEffect(() => {
    window.history.replaceState(null, "", `#${api.token}${noteId ? `/${noteId}` : ""}`);
    document.title = noteId ? `${noteId} · devenot` : "devenot";
  }, [api, noteId]);

  useEffect(() => {
    if (!initialNoteId) return;
    api.readNote(initialNoteId).then(
      (note) => setSession(new NoteSession(api, note)),
      (error) => setProblem(error.message),
    );
  }, [api, initialNoteId]);

  useEffect(() => {
    const controller = new AbortController();
    const onEnd = () => controller.signal.aborted || setProblem(STOPPED);
    api
      .followPresence(noteId, (status) => setIsCommitted(status.committed), controller.signal)
      .then(onEnd, onEnd);
    return () => controller.abort();
  }, [api, noteId]);

  const start = async (title) => {
    const note = await api.createNote(title);
    setIsNew(true);
    setIsCommitted(false);
    setSession(new NoteSession(api, note));
    setNoteId(note.id);
  };

  const startAnother = async () => {
    await session.flush();
    if (session.status !== "saved") return;
    setSession(null);
    setNoteId(undefined);
  };

  if (session) {
    return (
      <NotePage
        key={session.id}
        session={session}
        isNew={isNew}
        isCommitted={isCommitted}
        problem={problem}
        onStartAnother={startAnother}
      />
    );
  }
  if (!noteId) return <StartPage onStart={start} problem={problem} />;
  return (
    <>
      <Header />
      {problem && <p className="banner problem">{problem}</p>}
    </>
  );
}
