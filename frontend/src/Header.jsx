export function Header({ children }) {
  return (
    <header className="header">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcSet="/logo-dark.png" />
        <img className="logo" src="/logo-light.png" alt="devenot" />
      </picture>
      {children}
    </header>
  );
}
