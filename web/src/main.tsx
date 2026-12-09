import { StrictMode, Suspense, lazy } from "react";
import { createRoot } from "react-dom/client";
import { AuthGate } from "./components/AuthGate";
// Self-hosted Figtree (latin subset, font-display: swap): same-origin, so
// first paint no longer waits on Google Fonts CSS. Only the subsets a
// weight actually paints are downloaded.
import "@fontsource/figtree/latin-400.css";
import "@fontsource/figtree/latin-500.css";
import "@fontsource/figtree/latin-600.css";
import "@fontsource/figtree/latin-700.css";
import "./styles.css";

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
