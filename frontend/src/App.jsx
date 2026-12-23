import { useEffect, useState } from "react";
import { NoteSession } from "./documents.js";
import { Header } from "./Header.jsx";
import { NotePage } from "./NotePage.jsx";
import { StartPage } from "./StartPage.jsx";

export function App({ api }) {
  const [session, setSession] = useState(null);
  const [isReady, setIsReady] = useState(false);
  const [isNew, setIsNew] = useState(false);
  const [isCommitted, setIsCommitted] = useState(false);
  const [problem, setProblem] = useState("");

  const open = ({ note }) => {
    setSession(note && new NoteSession(api, note));
    setIsCommitted(Boolean(note?.committed));
  };

  useEffect(() => {
    api
      .state()
      .then(open)
      .then(() => setIsReady(true))
      .catch((error) => setProblem(error.message));
    const closed = () =>
      setProblem("devenot has stopped. Run `devenot new --open` again to keep writing.");
    api.followPresence(({ committed }) => setIsCommitted(committed)).then(closed, closed);
  }, [api]);

  const start = async (title) => {
    const state = await api.createNote(title);
    setIsNew(true);
    open(state);
  };

  const startAnother = async () => {
    await session.flush();
    if (session.status === "saved") setSession(null);
  };

  if (!isReady) {
    return (
      <>
        <Header />
        {problem && <p className="banner problem">{problem}</p>}
      </>
    );
  }
  if (!session) return <StartPage onStart={start} problem={problem} />;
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
