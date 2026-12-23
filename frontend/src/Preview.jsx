import { useEffect, useState } from "react";
import { render } from "./markdown.js";

export function Preview({ session }) {
  const [html, setHtml] = useState("");

  useEffect(() => {
    let isCurrent = true;
    let urls = new Map();
    const revoke = () => urls.forEach((url) => URL.revokeObjectURL(url));
    const show = async () => {
      await session.flush();
      urls = await session.imageUrls();
      if (isCurrent) setHtml(render(session.text.text, urls));
      else revoke();
    };
    show().catch((error) => setHtml(render(error.message, urls)));
    return () => {
      isCurrent = false;
      revoke();
    };
  }, [session]);

  return <article className="preview" dangerouslySetInnerHTML={{ __html: html }} />;
}
