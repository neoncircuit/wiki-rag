import type { ReactNode } from "react";

import { StatusBadge } from "@/components/StatusBadge";
import { ThemeSelector } from "@/components/ThemeSelector";

type AppShellProps = {
  children: ReactNode;
  status?: ReactNode;
};

type NavItem = {
  label: string;
  current?: boolean;
};

const NAV_ITEMS: readonly NavItem[] = [
  { label: "Overview", current: true },
  { label: "Wiki registry" },
  { label: "Indexing" },
  { label: "Query console" },
  { label: "Evaluation" },
];

/**
 * Application chrome: header, sidebar placeholder, main column, and status area.
 *
 * @param props - Shell props.
 * @param props.children - Page content for the main column.
 * @param props.status - Optional status panel rendered below the page content.
 * @returns Full console layout.
 */
export function AppShell({ children, status }: AppShellProps): React.JSX.Element {
  return (
    <div className="shell">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      <header className="shell-header">
        <div className="shell-brand">
          <p className="shell-product">Wiki RAG</p>
          <p className="shell-role">Operations console</p>
        </div>
        <ThemeSelector />
      </header>
      <div className="shell-body">
        <aside className="shell-sidebar" aria-label="Console sections">
          <p className="shell-sidebar-label">Sections</p>
          <ul className="shell-nav">
            {NAV_ITEMS.map((item) => (
              <li key={item.label} className="shell-nav-item">
                {item.current ? (
                  <span className="shell-nav-current" aria-current="page">
                    {item.label}
                  </span>
                ) : (
                  <span className="shell-nav-later">
                    <span>{item.label}</span>
                    <StatusBadge tone="later" label="Later" />
                  </span>
                )}
              </li>
            ))}
          </ul>
        </aside>
        <div className="shell-main">
          <main id="main-content" className="shell-content">
            {children}
          </main>
          {status ? (
            <section className="shell-status" aria-label="System status">
              {status}
            </section>
          ) : null}
        </div>
      </div>
    </div>
  );
}
