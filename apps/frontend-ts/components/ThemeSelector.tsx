"use client";

import { useSyncExternalStore } from "react";

import {
  DEFAULT_THEME,
  THEME_OPTIONS,
  THEME_STORAGE_KEY,
  resolveThemeName,
  type ThemeName,
} from "@/lib/theme";

const themeListeners = new Set<() => void>();

/**
 * Notifies selector subscribers that the active theme changed.
 */
function emitThemeChange(): void {
  for (const listener of themeListeners) {
    listener();
  }
}

/**
 * Subscribes to theme changes from this tab and from other tabs.
 *
 * @param onStoreChange - Callback invoked when the stored theme changes.
 * @returns Unsubscribe function.
 */
function subscribeTheme(onStoreChange: () => void): () => void {
  function onStorage(event: StorageEvent): void {
    if (event.key !== THEME_STORAGE_KEY) {
      return;
    }
    const next = resolveThemeName(event.newValue);
    document.documentElement.setAttribute("data-theme", next);
    onStoreChange();
  }

  themeListeners.add(onStoreChange);
  window.addEventListener("storage", onStorage);
  return () => {
    themeListeners.delete(onStoreChange);
    window.removeEventListener("storage", onStorage);
  };
}

/**
 * Reads the theme currently applied to the document.
 *
 * @returns Active theme name.
 */
function getThemeSnapshot(): ThemeName {
  return resolveThemeName(document.documentElement.getAttribute("data-theme"));
}

/**
 * Returns the server snapshot used during hydration.
 *
 * @returns Default theme name.
 */
function getServerThemeSnapshot(): ThemeName {
  return DEFAULT_THEME;
}

/**
 * Applies a theme to the document and persists the choice.
 *
 * @param theme - Theme to activate.
 */
function applyTheme(theme: ThemeName): void {
  document.documentElement.setAttribute("data-theme", theme);
  window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  emitThemeChange();
}

/**
 * Lets the operator choose among the named console themes.
 *
 * The control is a native select so it stays keyboard accessible. The page
 * colors come from `data-theme`, which the init script sets before paint.
 *
 * @returns Theme selector for the console header.
 */
export function ThemeSelector(): React.JSX.Element {
  const theme = useSyncExternalStore(
    subscribeTheme,
    getThemeSnapshot,
    getServerThemeSnapshot,
  );

  function onThemeChange(event: React.ChangeEvent<HTMLSelectElement>): void {
    applyTheme(resolveThemeName(event.target.value));
  }

  return (
    <label className="theme-selector" htmlFor="console-theme">
      <span className="theme-selector-label">Theme</span>
      <select
        id="console-theme"
        className="theme-selector-control"
        value={theme}
        onChange={onThemeChange}
      >
        {THEME_OPTIONS.map((option) => (
          <option key={option.id} value={option.id}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}
