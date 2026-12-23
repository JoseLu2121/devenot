import { Excalidraw } from "@excalidraw/excalidraw";
import { useEffect, useState, useSyncExternalStore } from "react";

const LANGUAGE = navigator.language.startsWith("es") ? "es-ES" : "en";
const FONTS = ["Excalifont", "Nunito", "Comic Shanns"];
const DARK = window.matchMedia("(prefers-color-scheme: dark)");

export function BoardPane({ session, onCreate }) {
  const [current, setCurrent] = useState(session.boards[0] ?? null);
  const [error, setError] = useState("");

  const create = async () => {
    try {
      setCurrent(await onCreate());
      setError("");
    } catch (failure) {
      setError(failure.message);
    }
  };

  return (
    <section className="boards" aria-label="Whiteboards">
      <nav>
        {session.boards.map((board) => (
          <button
            key={board.name}
            aria-pressed={board === current}
            onClick={() => setCurrent(board)}
          >
            {board.title}
          </button>
        ))}
        <button onClick={create}>+ Board</button>
      </nav>
      {error && <p className="error">{error}</p>}
      {current ? (
        <Board key={current.name} document={current} />
      ) : (
        <div className="empty">
          <p>A drawing often explains it faster.</p>
          <button className="primary" onClick={create}>
            New whiteboard
          </button>
        </div>
      )}
    </section>
  );
}

function Board({ document }) {
  const [scene, setScene] = useState(null);
  const [excalidraw, setExcalidraw] = useState(null);
  const [error, setError] = useState("");
  const isDark = useIsDark();

  useEffect(() => {
    document.load().then(
      () => setScene(document.scene),
      (failure) => setError(failure.message),
    );
  }, [document]);

  // Text that is written before its font is ready gets the wrong size.
  useEffect(() => {
    if (excalidraw) FONTS.forEach((font) => window.document.fonts.load(`20px "${font}"`));
  }, [excalidraw]);

  // The document was read again from the disk to solve a conflict.
  useEffect(() => {
    if (!excalidraw) return undefined;
    return document.onReload(({ elements, files }) => {
      excalidraw.addFiles(Object.values(files));
      excalidraw.updateScene({ elements });
    });
  }, [document, excalidraw]);

  if (error) return <p className="error">{error}</p>;
  if (!scene) return null;
  return (
    <div className="board">
      <Excalidraw
        excalidrawAPI={setExcalidraw}
        initialData={{
          elements: scene.elements,
          files: scene.files,
          appState: { viewBackgroundColor: scene.appState.viewBackgroundColor },
          scrollToContent: true,
        }}
        langCode={LANGUAGE}
        theme={isDark ? "dark" : "light"}
        onChange={(elements, appState, files) => document.update(elements, appState, files)}
        UIOptions={{ canvasActions: { loadScene: false, saveToActiveFile: false } }}
      />
    </div>
  );
}

function useIsDark() {
  return useSyncExternalStore(
    (listener) => {
      DARK.addEventListener("change", listener);
      return () => DARK.removeEventListener("change", listener);
    },
    () => DARK.matches,
  );
}
