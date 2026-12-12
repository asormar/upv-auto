// "Mancha de tinta" theme switch (T51): the new theme spreads from the theme
// button like ink on paper, with an organic edge. It is a View Transition on
// the root whose new snapshot is masked by a short sequence of frames drawn
// on a canvas: a distance field from the button, roughened by two layers of
// smooth value noise and thresholded a little further each frame. CSS cannot
// draw that edge, hence the frames. No library; with reduced motion, or in a
// browser without View Transitions, the theme just switches.

const FRAMES = 26;
/** Frames are drawn at a third of the viewport and stretched: the soft edge hides it. */
const SCALE = 1 / 3;
const STYLE_ID = "tinta-fotogramas";

type Origin = { x: number; y: number };

let cacheKey = "";
let cacheFrames: string[] = [];

function valueNoise(width: number, height: number, cell: number, seed: number) {
  const gw = Math.ceil(width / cell) + 2;
  const gh = Math.ceil(height / cell) + 2;
  const grid = new Float32Array(gw * gh);
  let s = seed;
  for (let i = 0; i < grid.length; i++) {
    s = (s * 16807) % 2147483647;
    grid[i] = s / 2147483647;
  }
  const smooth = (t: number) => t * t * (3 - 2 * t);
  return (x: number, y: number) => {
    const fx = x / cell;
    const fy = y / cell;
    const ix = Math.floor(fx);
    const iy = Math.floor(fy);
    const tx = smooth(fx - ix);
    const ty = smooth(fy - iy);
    const a = grid[iy * gw + ix];
    const b = grid[iy * gw + ix + 1];
    const c = grid[(iy + 1) * gw + ix];
    const d = grid[(iy + 1) * gw + ix + 1];
    return a + (b - a) * tx + (c - a) * ty + (a - b - c + d) * tx * ty;
  };
}

function drawFrames(origin: Origin): string[] {
  const width = Math.max(1, Math.round(window.innerWidth * SCALE));
  const height = Math.max(1, Math.round(window.innerHeight * SCALE));
  const ox = origin.x * SCALE;
  const oy = origin.y * SCALE;
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d");
  if (!ctx) return [];
  const maxDistance = Math.hypot(Math.max(ox, width - ox), Math.max(oy, height - oy));
  const coarse = valueNoise(width, height, 13, 7);
  const fine = valueNoise(width, height, 4, 3);
  // The field each pixel's threshold is compared against, computed once.
  const field = new Float32Array(width * height);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const d = Math.hypot(x - ox, y - oy) / maxDistance;
      field[y * width + x] = d * 0.72 + coarse(x, y) * 0.2 + fine(x, y) * 0.08;
    }
  }
  const image = ctx.createImageData(width, height);
  const data = image.data;
  const frames: string[] = [];
  for (let k = 0; k < FRAMES; k++) {
    // Ease-out: the ink spreads fast, then soaks in slowly.
    const t = 1 - Math.pow(1 - k / (FRAMES - 1), 3);
    for (let i = 0; i < field.length; i++) {
      const alpha = Math.max(0, Math.min(1, (t * 1.02 - field[i]) / 0.025 + 0.5));
      data[i * 4 + 3] = alpha * 255;
    }
    ctx.putImageData(image, 0, 0);
    frames.push(canvas.toDataURL());
  }
  return frames;
}

function keyFor(origin: Origin) {
  return `${window.innerWidth}x${window.innerHeight}@${Math.round(origin.x)},${Math.round(origin.y)}`;
}

/** Draws (or reuses) the frames for this origin and installs their keyframes. */
export function prepareInk(origin: Origin) {
  const key = keyFor(origin);
  if (key === cacheKey) return;
  cacheFrames = drawFrames(origin);
  cacheKey = key;
  let style = document.getElementById(STYLE_ID);
  if (!style) {
    style = document.createElement("style");
    style.id = STYLE_ID;
    document.head.appendChild(style);
  }
  const last = cacheFrames.length - 1;
  style.textContent = `@keyframes tinta{${cacheFrames
    .map((url, i) => `${((i / last) * 100).toFixed(2)}%{mask-image:url(${url})}`)
    .join("")}}`;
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
 * an ink transition from `origin`. Returns false when it cannot, so the caller
 * switches the plain way.
 */
export function switchWithInk(origin: Origin, apply: () => void): boolean {
  if (!canInk()) return false;
  prepareInk(origin);
  const root = document.documentElement;
  root.classList.add("tinta");
  const transition = document.startViewTransition(apply);
  void transition.finished.finally(() => root.classList.remove("tinta"));
  return true;
}
