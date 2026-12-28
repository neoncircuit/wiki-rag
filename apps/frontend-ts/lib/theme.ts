/** localStorage key for the console color theme. */
export const THEME_STORAGE_KEY = "wiki-rag-theme";

/** Default console theme. Ithaca keeps the original editorial light palette. */
export const DEFAULT_THEME = "ithaca";

/** Supported console themes, in selector order. */
export const THEME_NAMES = ["ithaca", "aegean", "bronze", "night-voyage"] as const;

/** Named console theme. */
export type ThemeName = (typeof THEME_NAMES)[number];

/** Selector option for one console theme. */
export type ThemeOption = {
  id: ThemeName;
  label: string;
};

/** Theme selector options with professional labels. */
export const THEME_OPTIONS: readonly ThemeOption[] = [
  { id: "ithaca", label: "Ithaca" },
  { id: "aegean", label: "Aegean" },
  { id: "bronze", label: "Bronze" },
  { id: "night-voyage", label: "Night voyage" },
];

const THEME_NAME_SET: ReadonlySet<string> = new Set(THEME_NAMES);

/**
 * Inline script that applies a stored or preferred theme before first paint.
 *
 * Reads {@link THEME_STORAGE_KEY}. Maps legacy `light` and `dark` values.
 * Falls back to `prefers-color-scheme`.
 */
export const THEME_INIT_SCRIPT = `(function(){try{var k=${JSON.stringify(THEME_STORAGE_KEY)};var allowed=${JSON.stringify([...THEME_NAMES])};var t=localStorage.getItem(k);if(t==="light"){t="ithaca";}if(t==="dark"){t="night-voyage";}if(allowed.indexOf(t)===-1){t=window.matchMedia("(prefers-color-scheme: dark)").matches?"night-voyage":${JSON.stringify(DEFAULT_THEME)};}document.documentElement.setAttribute("data-theme",t);}catch(e){document.documentElement.setAttribute("data-theme",${JSON.stringify(DEFAULT_THEME)});}})();`;

/**
 * Returns whether a value is a supported theme name.
 *
 * @param value - Candidate theme string.
 * @returns True when `value` is a current theme id.
 */
export function isThemeName(value: string | null): value is ThemeName {
  return value !== null && THEME_NAME_SET.has(value);
}

/**
 * Resolves a stored or attribute value to a supported theme.
 *
 * Legacy `light` and `dark` values map to Ithaca and Night voyage.
 *
 * @param value - Candidate theme string from storage or the document.
 * @returns A supported theme name.
 */
export function resolveThemeName(value: string | null): ThemeName {
  if (value === "light") {
    return "ithaca";
  }
  if (value === "dark") {
    return "night-voyage";
  }
  if (isThemeName(value)) {
    return value;
  }
  return DEFAULT_THEME;
}
