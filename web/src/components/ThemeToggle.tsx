import { useEffect, useRef, useState } from "react";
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

  // Draw the ink frames before the tap lands (hover, focus or finger down),
  // so the transition starts at once (T51).
  const warm = () => {
    if (button.current && canInk()) prepareInk(originOf(button.current));
  };

  const toggle = () => {
    const next: Theme = theme === "dark" ? "light" : "dark";
    const root = document.documentElement;
    const inked =
      button.current !== null &&
      switchWithInk(originOf(button.current), () => {
        // The transition snapshots the DOM right after this: switch it now.
        root.dataset.theme = next;
        setTheme(next);
      });
    if (inked) return;
    // No View Transitions or reduced motion: colours cross-fade only during
    // the switch, so hover stays instant.
    root.classList.add("theming");
    window.setTimeout(() => root.classList.remove("theming"), 360);
    setTheme(next);
  };

  const label = theme === "dark" ? "Cambiar a modo claro" : "Cambiar a modo oscuro";

  return (
    <button
      ref={button}
      className="boton-icono"
      type="button"
      onClick={toggle}
      onPointerEnter={warm}
      onPointerDown={warm}
      onFocus={warm}
      aria-label={label}
      title={label}
    >
      {theme === "dark" ? <Sun /> : <Moon />}
    </button>
  );
}
