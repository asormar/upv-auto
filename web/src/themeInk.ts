// "Mancha de tinta" theme switch (T51): the new theme spreads from the theme
// button like ink on paper, with an organic edge. It is a View Transition on
// the root whose new snapshot is masked by two small ink-blot images drawn
// once on a canvas (a disc with a noisy, soft edge). The animation only grows
// their mask-size around the button, which the browser interpolates every
// frame; the two blots grow at slightly different paces, so the edge keeps
// changing shape like ink soaking in. No library; with reduced motion, or in
// a browser without View Transitions, the theme just switches.

/** Blot image side in px; it is stretched, and the soft edge hides that. */
const SIZE = 320;
/** Base radius of a blot, as a share of SIZE; the noise moves it ±25 %. */
const RADIUS = 0.38;
/** The smallest radius after the noise, as a share of SIZE (to cover the corners). */
const MIN_RADIUS = RADIUS * 0.75;
const STOPS = 18;
const STYLE_ID = "tinta-fotogramas";

type Origin = { x: number; y: number };

let blots: Promise<string[]> | null = null;
let keyframesFor = "";

/** Periodic noise around the circle: a few sines with seeded phases. */
function edgeNoise(seed: number) {
  let s = seed;
  const next = () => (s = (s * 16807) % 2147483647) / 2147483647;
  const waves = [3, 5, 7, 11, 17, 29].map((freq, i) => ({
    freq,
    phase: next() * Math.PI * 2,
    amp: 1 / (i + 1.6),
  }));
  const total = waves.reduce((sum, w) => sum + w.amp, 0);
  return (angle: number) =>
    waves.reduce((sum, w) => sum + w.amp * Math.sin(w.freq * angle + w.phase), 0) / total;
}

async function drawBlot(seed: number): Promise<string> {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = SIZE;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("no canvas");
  const image = ctx.createImageData(SIZE, SIZE);
  const noise = edgeNoise(seed);
  const center = SIZE / 2;
  const edge = SIZE * 0.012;
  for (let y = 0; y < SIZE; y++) {
    for (let x = 0; x < SIZE; x++) {
      const dx = x - center;
      const dy = y - center;
      const r = SIZE * RADIUS * (1 + 0.25 * noise(Math.atan2(dy, dx)));
      const alpha = Math.max(0, Math.min(1, (r - Math.hypot(dx, dy)) / edge + 0.5));
      image.data[(y * SIZE + x) * 4 + 3] = alpha * 255;
    }
  }
  ctx.putImageData(image, 0, 0);
  const blob = await new Promise<Blob | null>((done) => canvas.toBlob(done));
  if (!blob) throw new Error("no blob");
  const url = URL.createObjectURL(blob);
  // Decode now: an undecoded mask image is what made the page flash.
  const img = new Image();
  img.src = url;
  await img.decode();
  return url;
}

/** Draws and decodes the two blots once; later calls reuse them. */
export function prepareInk(): Promise<string[]> {
  blots ??= Promise.all([drawBlot(7), drawBlot(3)]).catch((error: unknown) => {
    blots = null;
    throw error;
  });
  return blots;
}

/** Ease-out: the ink spreads fast, then soaks in slowly. */
const easeOut = (t: number) => 1 - Math.pow(1 - t, 3);

function installKeyframes(origin: Origin, urls: string[]) {
  const width = window.innerWidth;
  const height = window.innerHeight;
  const key = `${width}x${height}@${Math.round(origin.x)},${Math.round(origin.y)}`;
  if (key === keyframesFor) return;
  keyframesFor = key;
  const far = Math.hypot(
    Math.max(origin.x, width - origin.x),
    Math.max(origin.y, height - origin.y),
  );
  // Rendered size at which even the blot's deepest notch passes the far corner.
  const end = (far * 1.04) / MIN_RADIUS;
  const px = (n: number) => `${n.toFixed(1)}px`;
  const stops: string[] = [];
  for (let i = 0; i < STOPS; i++) {
    const t = i / (STOPS - 1);
    // Blot A leads early, blot B catches up late: the union's edge morphs.
    const a = 24 + (end - 24) * easeOut(Math.min(1, t * 1.08));
    const b = 12 + (end - 12) * easeOut(t) * (0.9 + 0.1 * t);
    stops.push(
      `${(t * 100).toFixed(2)}%{` +
        `mask-size:${px(a)} ${px(a)},${px(b)} ${px(b)};` +
        `mask-position:${px(origin.x - a / 2)} ${px(origin.y - a / 2)},` +
        `${px(origin.x - b / 2)} ${px(origin.y - b / 2)}}`,
    );
  }
  let style = document.getElementById(STYLE_ID);
  if (!style) {
    style = document.createElement("style");
    style.id = STYLE_ID;
    document.head.appendChild(style);
  }
  style.textContent =
    `html.tinta::view-transition-new(root){mask-image:url(${urls[0]}),url(${urls[1]})}` +
    `@keyframes tinta{${stops.join("")}}`;
}

export function originOf(element: Element): Origin {
  const rect = element.getBoundingClientRect();
  return { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 };
}

export function canInk(): boolean {
  return (
    typeof document.startViewTransition === "function" &&
    !window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

/**
 * Runs `apply` (which must change the theme synchronously in the DOM) inside
 * an ink transition from `origin`. Resolves false when it cannot, so the
 * caller switches the plain way.
 */
export async function switchWithInk(origin: Origin, apply: () => void): Promise<boolean> {
  if (!canInk()) return false;
  let urls: string[];
  try {
    urls = await prepareInk();
  } catch {
    return false;
  }
  installKeyframes(origin, urls);
  const root = document.documentElement;
  root.classList.add("tinta");
  const transition = document.startViewTransition(apply);
  void transition.finished.finally(() => root.classList.remove("tinta"));
  return true;
}
