import { theme } from "./theme.js";
import { useObservable } from "./useObservable.js";

/** The bar at the top. Its children go between the logo and the theme button. */
export function Header({ children }) {
  const { opposite } = useObservable(theme);
  return (
    <header className="header">
      <img className="logo" src="/logo-light.png" alt="devenot" />
      <div className="tools">{children}</div>
      <button onClick={() => theme.toggle()} title={`Use the ${opposite} theme`}>
        {opposite === "dark" ? "Dark" : "Light"}
      </button>
    </header>
  );
}
