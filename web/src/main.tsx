import { StrictMode, Suspense, lazy } from "react";
import { createRoot } from "react-dom/client";
import { AuthGate } from "./components/AuthGate";
// Tokens first: every other stylesheet reads their variables.
import "./styles/tokens.css";
// Self-hosted fonts, latin subset only, font-display: swap: same-origin, so
// first paint no longer waits on Google Fonts CSS. Familjen Grotesk is the
// headings face (700), Atkinson Hyperlegible Next the text face (400, 700).
import "@fontsource/familjen-grotesk/latin-700.css";
import "@fontsource/atkinson-hyperlegible-next/latin-400.css";
import "@fontsource/atkinson-hyperlegible-next/latin-700.css";
import "./styles/base.css";
// Legacy rules still used by the components T26-T30 redo; it loads before the
// per-area sheets so those win. Delete it when no class is left in it.
import "./styles.css";
import "./styles/semana.css";
import "./styles/cola.css";
import "./styles/puerta.css";
import "./styles/amigos.css";

// The signed-out screen (AuthGate + SignIn) must not pay for the whole
// post-login app (schedule, queue, friends). App is fetched only once the
// gate renders its children; the null fallback keeps AuthGate's own
// "Cargando…" as the last thing seen, so nothing shifts.
const App = lazy(() => import("./App"));

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <AuthGate>
      <Suspense fallback={null}>
        <App />
      </Suspense>
    </AuthGate>
  </StrictMode>,
);
