import type { SVGProps } from "react";

/**
 * Logo de upv-auto (marca/final/): formas rellenas, sin fuente.
 *
 * - `tone="friso"` (por defecto): todo en `currentColor`. Sobre el friso rojo la
 *   cabeza roja no se vería, así que el logo va entero en blanco (DS-MARCO-01).
 * - `tone="color"`: la u y el nombre en `currentColor`, la cabeza en el acento.
 *   Para superficies claras u oscuras (la puerta, un diálogo).
 * - `variant="fusionado"`: la U del símbolo (cabeza incluida) y «pv-auto» en
 *   Familjen Grotesk convertida a formas; es el de la cabecera y la puerta.
 *
 * Con `title` el logo es una imagen con nombre; sin él es decorativo.
 */
type LogoProps = Omit<SVGProps<SVGSVGElement>, "viewBox" | "children"> & {
  variant?: "horizontal" | "simbolo" | "fusionado";
  tone?: "friso" | "color";
  title?: string;
};

const HORIZONTAL_U =
  "M50 72L50 156A20 20 0 0 0 90 156L90 72A20 20 0 0 0 50 72ZM166 72L166 156A20 20 0 0 0 206 156L206 72A20 20 0 0 0 166 72ZM50 156A78 78 0 0 0 206 156L166 156A38 38 0 0 1 90 156Z";
const HORIZONTAL_CABEZA = "M102 112A26 26 0 1 0 154 112A26 26 0 1 0 102 112Z";
const HORIZONTAL_NOMBRE =
  "M170.81 111L170.81 159A11 11 0 0 0 192.81 159L192.81 111A11 11 0 0 0 170.81 111ZM234.81 111L234.81 159A11 11 0 0 0 256.81 159L256.81 111A11 11 0 0 0 234.81 111ZM170.81 159A43 43 0 0 0 256.81 159L234.81 159A21 21 0 0 1 192.81 159ZM234.81 111L234.81 189A11 11 0 0 0 256.81 189L256.81 111A11 11 0 0 0 234.81 111ZM278.81 111L278.81 252A11 11 0 0 0 300.81 252L300.81 111A11 11 0 0 0 278.81 111ZM278.81 150A50 50 0 1 0 378.81 150A50 50 0 1 0 278.81 150ZM300.81 150A28 28 0 1 1 356.81 150A28 28 0 1 1 300.81 150ZM401.78 115.5L436.78 193.5A11 11 0 0 0 456.85 184.5L421.85 106.5A11 11 0 0 0 401.78 115.5ZM471.78 106.5L436.78 184.5A11 11 0 0 0 456.85 193.5L491.85 115.5A11 11 0 0 0 471.78 106.5ZM525.81 165L555.81 165A11 11 0 0 0 555.81 143L525.81 143A11 11 0 0 0 525.81 165ZM588.81 150A50 50 0 1 0 688.81 150A50 50 0 1 0 588.81 150ZM610.81 150A28 28 0 1 1 666.81 150A28 28 0 1 1 610.81 150ZM666.81 111L666.81 189A11 11 0 0 0 688.81 189L688.81 111A11 11 0 0 0 666.81 111ZM710.81 111L710.81 159A11 11 0 0 0 732.81 159L732.81 111A11 11 0 0 0 710.81 111ZM774.81 111L774.81 159A11 11 0 0 0 796.81 159L796.81 111A11 11 0 0 0 774.81 111ZM710.81 159A43 43 0 0 0 796.81 159L774.81 159A21 21 0 0 1 732.81 159ZM774.81 111L774.81 189A11 11 0 0 0 796.81 189L796.81 111A11 11 0 0 0 774.81 111ZM840.81 66L840.81 189A11 11 0 0 0 862.81 189L862.81 66A11 11 0 0 0 840.81 66ZM829.81 122L873.81 122A11 11 0 0 0 873.81 100L829.81 100A11 11 0 0 0 829.81 122ZM906.81 150A50 50 0 1 0 1006.81 150A50 50 0 1 0 906.81 150ZM928.81 150A28 28 0 1 1 984.81 150A28 28 0 1 1 928.81 150Z";
const SIMBOLO_U =
  "M50 55L50 139A20 20 0 0 0 90 139L90 55A20 20 0 0 0 50 55ZM166 55L166 139A20 20 0 0 0 206 139L206 55A20 20 0 0 0 166 55ZM50 139A78 78 0 0 0 206 139L166 139A38 38 0 0 1 90 139Z";
const SIMBOLO_CABEZA = "M102 95A26 26 0 1 0 154 95A26 26 0 1 0 102 95Z";

// «Fusionado» (T51, T52): the symbol's U as the initial, then «pv-auto» in
// Familjen Grotesk 700 (the headings face) turned into shapes by
// marca/cabecera.py, so no font is needed. Font units (1200 per em), baseline
// at y=0: the U is 0.74 em tall and sits on the baseline, 0.03 em before the p.
const NOMBRE_GROTESK =
  "M74 200V-600H224V-522H248Q269 -560 309 -586Q349 -612 416 -612Q498 -612 551 -571.5Q604 -531 630 -460.5Q656 -390 656 -299Q656 -207 629.5 -136.5Q603 -66 549.5 -27Q496 12 416 12Q358 12 320 -9Q282 -30 260 -66H236V200ZM370 -102Q425 -102 456.5 -151.5Q488 -201 488 -300Q488 -399 456.5 -448.5Q425 -498 370 -498Q309 -498 272.5 -445Q236 -392 236 -300Q236 -209 272.5 -155.5Q309 -102 370 -102ZM840.4 0 667.4 -594V-600H831.4L960.4 -132H984.4L1114.4 -600H1263.4V-594L1090.4 0ZM1291.4 -244V-376H1555.4V-244ZM1909 12Q1825 12 1771 -28.5Q1717 -69 1691 -140Q1665 -211 1665 -301Q1665 -394 1691.5 -464Q1718 -534 1772 -573Q1826 -612 1908 -612Q1971 -612 2011.5 -587.5Q2052 -563 2073 -522H2097V-600H2247V0H2097V-78H2073Q2052 -40 2012 -14Q1972 12 1909 12ZM1951 -102Q2012 -102 2048.5 -155.5Q2085 -209 2085 -300Q2085 -392 2048.5 -445Q2012 -498 1951 -498Q1896 -498 1864.5 -448.5Q1833 -399 1833 -300Q1833 -201 1864.5 -151.5Q1896 -102 1951 -102ZM2487 15Q2387 15 2336 -48Q2285 -111 2285 -219V-600H2447V-246Q2447 -185 2469 -151Q2491 -117 2540 -117Q2599 -117 2631 -163Q2663 -209 2663 -276V-600H2825V0H2679V-90H2655Q2640 -45 2600 -15Q2560 15 2487 15ZM3036.4 0Q3013.4 -27 2999.9 -65Q2986.4 -103 2986.4 -179V-486H2904.4V-600H2988.4V-750H3147.4V-600H3244.4V-486H3147.4V-196Q3147.4 -117 3165.4 -75Q3183.4 -33 3208.4 -6V0ZM3592 15Q3443 15 3369.5 -70.5Q3296 -156 3296 -300Q3296 -444 3369.5 -529.5Q3443 -615 3592 -615Q3741 -615 3814.5 -529.5Q3888 -444 3888 -300Q3888 -156 3814.5 -70.5Q3741 15 3592 15ZM3592 -93Q3658 -93 3689 -145Q3720 -197 3720 -301Q3720 -404 3689 -455.5Q3658 -507 3592 -507Q3526 -507 3495 -455.5Q3464 -404 3464 -301Q3464 -197 3495 -145Q3526 -93 3592 -93Z";
const FUSION_ALTO_U = 0.74 * 1200;
const FUSION_ESCALA = FUSION_ALTO_U / 182;
const FUSION_U = `translate(0 ${-FUSION_ALTO_U}) scale(${FUSION_ESCALA}) translate(-50 -35)`;
const FUSION_DX = 156 * FUSION_ESCALA + 0.03 * 1200;
/** Right edge of the o's ink, from marca/cabecera.py. */
const FUSION_ANCHO = FUSION_DX + 3888;
/** The p's descender reaches 200 below the baseline. */
const FUSION_VIEWBOX = `0 ${-FUSION_ALTO_U} ${FUSION_ANCHO} ${FUSION_ALTO_U + 200}`;

export function Logo({ variant = "horizontal", tone = "friso", title, className, ...rest }: LogoProps) {
  const head = tone === "color" ? "logo__cabeza" : undefined;
  const a11y = title ? { role: "img", "aria-label": title } : { "aria-hidden": true };
  const classes = ["logo", className].filter(Boolean).join(" ");
  if (variant === "fusionado") {
    return (
      <svg {...a11y} {...rest} className={classes} viewBox={FUSION_VIEWBOX} fill="currentColor">
        <g transform={FUSION_U}>
          <path d={SIMBOLO_U} />
          <path className={head} d={SIMBOLO_CABEZA} />
        </g>
        <path transform={`translate(${FUSION_DX} 0)`} d={NOMBRE_GROTESK} />
      </svg>
    );
  }
  if (variant === "simbolo") {
    return (
      <svg {...a11y} {...rest} className={classes} viewBox="0 0 256 256" fill="currentColor">
        <path d={SIMBOLO_U} />
        <path className={head} d={SIMBOLO_CABEZA} />
      </svg>
    );
  }
  return (
    <svg {...a11y} {...rest} className={classes} viewBox="-6 54 1018.81 206" fill="currentColor">
      <g transform="translate(-36.81 27.71) scale(0.74)">
        <path d={HORIZONTAL_U} />
        <path className={head} d={HORIZONTAL_CABEZA} />
      </g>
      <path d={HORIZONTAL_NOMBRE} />
    </svg>
  );
}
