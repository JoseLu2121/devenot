import { useState } from "react";
import { Header } from "./Header.jsx";

export function StartPage({ onStart, problem }) {
  const [title, setTitle] = useState("");
  const [error, setError] = useState("");

  const submit = async (event) => {
    event.preventDefault();
    if (!title.trim()) return;
    try {
      await onStart(title);
    } catch (failure) {
      setError(failure.message);
    }
  };

  return (
    <>
      <Header />
      {problem && <p className="banner problem">{problem}</p>}
      <main className="start">
        <form onSubmit={submit}>
          <label htmlFor="title">What are you working on?</label>
          <input
            id="title"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder="Slice lost its gradient"
            autoComplete="off"
            autoFocus
          />
          <button className="primary" disabled={!title.trim()}>
            Start note
          </button>
          {error && <p className="error">{error}</p>}
        </form>
      </main>
    </>
  );
}
