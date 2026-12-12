import type { SVGProps } from "react";

/**
 * Logo de upv-auto (marca/final/): formas rellenas, sin fuente.
 *
 * - `tone="friso"` (por defecto): todo en `currentColor`. Sobre el friso rojo la
 *   cabeza roja no se vería, así que el logo va entero en blanco (DS-MARCO-01).
 * - `tone="color"`: la u y el nombre en `currentColor`, la cabeza en el acento.
 *   Para superficies claras u oscuras (la puerta, un diálogo).
 * - `variant="fusionado"`: «upv-auto» con la U del símbolo (cabeza incluida) en
 *   lugar de la u del nombre; es el de la cabecera y la puerta.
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

// «Fusionado» (T51): the name with its own «u» replaced by the symbol, which
// stands as a slightly larger initial (scale 0.7: from the t's ascender down to
// the baseline). The name's first four subpaths are its «u»; the rest («pv-auto»)
// moves right by the extra width, keeping the name's 22-unit letter gap.
const NOMBRE_SIN_U = HORIZONTAL_NOMBRE.split("Z")
  .filter(Boolean)
  .slice(4)
  .map((subpath) => `${subpath}Z`)
  .join("");
const FUSION_ESCALA = 0.7;
const FUSION_U = `translate(${170.81 - 50 * FUSION_ESCALA} ${200 - 217 * FUSION_ESCALA}) scale(${FUSION_ESCALA})`;
const FUSION_DX = 170.81 + 156 * FUSION_ESCALA + 22 - 278.81;

export function Logo({ variant = "horizontal", tone = "friso", title, className, ...rest }: LogoProps) {
  const head = tone === "color" ? "logo__cabeza" : undefined;
  const a11y = title ? { role: "img", "aria-label": title } : { "aria-hidden": true };
  const classes = ["logo", className].filter(Boolean).join(" ");
  if (variant === "fusionado") {
    return (
      <svg {...a11y} {...rest} className={classes} viewBox={`164.81 54 ${848 + FUSION_DX} 210`} fill="currentColor">
        <g transform={FUSION_U}>
          <path d={SIMBOLO_U} />
          <path className={head} d={SIMBOLO_CABEZA} />
        </g>
        <path transform={`translate(${FUSION_DX} 0)`} d={NOMBRE_SIN_U} />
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
