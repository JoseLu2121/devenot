import { Excalidraw } from "@excalidraw/excalidraw";
import { useEffect, useState } from "react";
import { theme } from "./theme.js";
import { useObservable } from "./useObservable.js";

const LANGUAGE = navigator.language.startsWith("es") ? "es-ES" : "en";
const FONTS = ["Excalifont", "Nunito", "Comic Shanns"];

export function Canvas({ document }) {
  const [scene, setScene] = useState(null);
  const [excalidraw, setExcalidraw] = useState(null);
  const [error, setError] = useState("");
  const { name: themeName } = useObservable(theme);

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

  return (
    <section className="canvas" aria-label="Canvas">
      {error && <p className="error">{error}</p>}
      {scene && (
        <Excalidraw
          excalidrawAPI={setExcalidraw}
          initialData={{
            elements: scene.elements,
            files: scene.files,
            appState: { viewBackgroundColor: scene.appState.viewBackgroundColor },
            scrollToContent: true,
          }}
          langCode={LANGUAGE}
          theme={themeName}
          onChange={(elements, appState, files) => document.update(elements, appState, files)}
          UIOptions={{ canvasActions: { loadScene: false, saveToActiveFile: false } }}
        />
      )}
    </section>
  );
}
