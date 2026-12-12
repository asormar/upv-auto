import { useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { canInk, originOf, prepareInk, switchWithInk } from "../themeInk";
import { Moon, Sun } from "./icons";

type Theme = "light" | "dark";

const STORAGE_KEY = "upv-auto-theme";

function initialTheme(): Theme {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored === "light" || stored === "dark") return stored;
  } catch {
    // Blocked site data throws on access: fall back to the system preference.
  }
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

/** Icon button for the red band (friso): shows where a click takes you. */
export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(initialTheme);
  const button = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem(STORAGE_KEY, theme);
    } catch {
      // Private mode or blocked storage: the choice just is not remembered.
    }
    // The app switches theme itself, so prefers-color-scheme metas would lie:
    // the phone's status bar takes the band's colour in the chosen theme.
    const band = getComputedStyle(document.documentElement).getPropertyValue("--uso-marco").trim();
    if (band) {
      document.querySelector('meta[name="theme-color"]')?.setAttribute("content", band);
    }
  }, [theme]);

  // Draw and decode the two ink blots once the page is idle, so the first
  // tap starts at once (T51).
  useEffect(() => {
    if (!canInk()) return;
    const warm = () => void prepareInk().catch(() => undefined);
    if (typeof window.requestIdleCallback === "function") {
      const id = window.requestIdleCallback(warm, { timeout: 3000 });
      return () => window.cancelIdleCallback(id);
    }
    const id = window.setTimeout(warm, 1500);
    return () => window.clearTimeout(id);
  }, []);

  const crossFade = (next: Theme) => {
    // No View Transitions or reduced motion: colours cross-fade only during
    // the switch, so hover stays instant.
    const root = document.documentElement;
    root.classList.add("theming");
    window.setTimeout(() => root.classList.remove("theming"), 360);
    setTheme(next);
  };

  const toggle = () => {
    const next: Theme = theme === "dark" ? "light" : "dark";
    if (!button.current) return crossFade(next);
    void switchWithInk(originOf(button.current), () => {
      // The transition snapshots the DOM right after this: switch the theme
      // and render the new icon now, or it would pop in after the ink.
      document.documentElement.dataset.theme = next;
      flushSync(() => setTheme(next));
    }).then((inked) => {
      if (!inked) crossFade(next);
    });
  };

  const label = theme === "dark" ? "Cambiar a modo claro" : "Cambiar a modo oscuro";

  return (
    <button
      ref={button}
      className="boton-icono"
      type="button"
      onClick={toggle}
      aria-label={label}
      title={label}
    >
      {theme === "dark" ? <Sun /> : <Moon />}
    </button>
  );
}
