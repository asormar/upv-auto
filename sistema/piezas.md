# Piezas del sistema de diseño de upv-auto · marcado listo para copiar

Complemento de `reglas.md`. Carga primero `tokens.css` (generado: `python ~/ia-config/herramientas/tokens-css.py sistema/tokens.json sistema/tokens.css --modo-oscuro ambos`) y después el CSS de aquí. Todo valor visual sale de una variable. El oscuro funciona solo; `data-theme="dark"` o `"light"` en `<html>` lo fuerza.

## 1. Base

```css
*, *::before, *::after { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--uso-fondo);
  color: var(--uso-texto);
  font: var(--uso-letra-cuerpo-font-weight) var(--uso-letra-cuerpo-font-size)/var(--uso-letra-cuerpo-line-height) var(--uso-letra-cuerpo-font-family);
  font-variant-numeric: tabular-nums;
}
h1 { font: var(--uso-letra-t1-font-weight) var(--uso-letra-t1-font-size)/var(--uso-letra-t1-line-height) var(--uso-letra-t1-font-family); letter-spacing: var(--uso-letra-t1-letter-spacing); margin: 0; }
h2 { font: var(--uso-letra-t2-font-weight) var(--uso-letra-t2-font-size)/var(--uso-letra-t2-line-height) var(--uso-letra-t2-font-family); letter-spacing: var(--uso-letra-t2-letter-spacing); margin: 0; }
h3 { font: var(--uso-letra-t3-font-weight) var(--uso-letra-t3-font-size)/var(--uso-letra-t3-line-height) var(--uso-letra-t3-font-family); margin: 0; }
.nota { margin: 0; font: var(--uso-letra-nota-font-weight) var(--uso-letra-nota-font-size)/var(--uso-letra-nota-line-height) var(--uso-letra-nota-font-family); color: var(--uso-texto-suave); }
::selection { background: var(--uso-acento); color: var(--uso-sobre-acento); }
:focus-visible { outline: var(--componente-foco-grosor) solid var(--componente-foco-color); outline-offset: var(--componente-foco-separacion); }
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { transition: none !important; animation: none !important; } }
```

## 2. Friso (cabecera) · DS-MARCO-01

```html
<header class="friso">
  <div class="friso__barra">
    <a class="friso__marca" href="./" aria-label="upv-auto, inicio"><!-- logo: marca/final/upv-auto-horizontal-oscuro.svg en línea --></a>
    <span class="friso__estado nota">Tabla de la UPV leída hoy a las 09:12</span>
    <button class="boton boton--friso" type="button">Actualizar tabla</button>
  </div>
</header>
```
```css
.friso { background: var(--componente-navegacion-fondo); color: var(--componente-navegacion-texto); position: relative; }
.friso__barra { display: flex; align-items: center; gap: var(--base-espacio-3); min-height: var(--componente-navegacion-alto-minimo); padding: var(--base-espacio-3) var(--base-espacio-4); }
.friso__estado { color: var(--componente-navegacion-texto); }
.boton.boton--friso { background: transparent; color: var(--componente-navegacion-texto); border-color: var(--componente-navegacion-texto); }
.boton.boton--friso:hover { background: var(--componente-navegacion-fondo-hover); }
/* Sobre el rojo, el anillo de foco rojo no se ve: en el friso va en blanco. */
.friso :focus-visible { outline-color: var(--uso-sobre-marco); }
```
En el friso el logo va en blanco: la cabeza roja no se vería sobre rojo, así que usa `upv-auto-simbolo-oscuro.svg` con la cabeza en blanco (ver reglas §4, pendiente de la parada 2).

## 3. Botones · DS-BOTON-01, DS-A11Y-01/02

```html
<button class="boton" type="button">Guardar</button>
<button class="boton boton--secundario" type="button">Cancelar</button>
<button class="boton" type="button" disabled>Guardando…</button>
```
```css
.boton { display: inline-flex; align-items: center; justify-content: center; gap: var(--base-espacio-2);
  min-height: var(--componente-boton-alto-minimo); padding: var(--componente-boton-relleno-y) var(--componente-boton-relleno-x);
  border-radius: var(--componente-boton-radio); border: var(--base-grosor-fino) solid var(--componente-boton-primario-borde);
  background: var(--componente-boton-primario-fondo); color: var(--componente-boton-primario-texto);
  font: var(--uso-letra-boton-font-weight) var(--uso-letra-boton-font-size)/var(--uso-letra-boton-line-height) var(--uso-letra-boton-font-family);
  cursor: pointer; transition: background var(--base-duracion-normal) cubic-bezier(var(--base-curva-salida)); }
.boton:hover { background: var(--componente-boton-primario-fondo-hover); }
.boton--secundario { background: var(--componente-boton-secundario-fondo); color: var(--componente-boton-secundario-texto); border-color: var(--componente-boton-secundario-borde); }
.boton--secundario:hover { background: var(--componente-boton-secundario-fondo-hover); }
.boton:disabled { background: var(--componente-boton-desactivado-fondo); color: var(--componente-boton-desactivado-texto); border-color: var(--componente-boton-desactivado-borde); cursor: not-allowed; }
```
Estados: normal, ratón encima, foco (anillo global), pulsado, desactivado, cargando (texto «…ndo…» y `aria-busy="true"`).

## 4. Azulejo (la hora) · DS-AZULEJO-01/02

```html
<button class="azulejo" type="button" aria-label="Reservar el lunes 14 a las 18:30, 11 plazas">
  <span class="azulejo__hora">18:30</span><span class="azulejo__estado"><i class="azulejo__pip"></i>11 plazas</span>
</button>
<button class="azulejo azulejo--pocas" type="button" aria-label="Reservar el martes 15 a las 08:35, 2 plazas">…</button>
<button class="azulejo azulejo--lleno" type="button" disabled aria-label="Martes 15 a las 18:30, lleno">…<span class="azulejo__estado">Lleno</span></button>
<button class="azulejo azulejo--en-cola" type="button" aria-pressed="true" aria-label="Quitar de la cola el lunes 14 a las 18:30, puesto 1">
  <span class="azulejo__orden" aria-hidden="true">1</span><span class="azulejo__hora">18:30</span><span class="azulejo__estado">En tu cola</span>
</button>
<div class="azulejo azulejo--cerrado" role="note">Festivo: Inmaculada Concepción</div>
```
```css
.azulejo { position: relative; display: flex; flex-direction: column; justify-content: center; gap: var(--base-espacio-1);
  min-height: var(--componente-azulejo-alto); padding: 0 var(--componente-azulejo-relleno-x); text-align: left;
  border-radius: var(--componente-azulejo-radio); border: var(--base-grosor-fino) solid var(--componente-azulejo-libre-borde);
  background: var(--componente-azulejo-libre-fondo); color: var(--componente-azulejo-libre-texto); font: inherit; cursor: pointer;
  transition: transform var(--componente-azulejo-duracion) steps(2), background var(--componente-azulejo-duracion) steps(2); }
.azulejo:hover { border-color: var(--uso-borde-control); }
.azulejo:active { transform: translateY(var(--base-grosor-fino)); }
.azulejo__hora { font: var(--uso-letra-t3-font-weight) var(--uso-letra-t3-font-size)/var(--uso-letra-t3-line-height) var(--uso-letra-t3-font-family); }
.azulejo__estado { display: flex; align-items: center; gap: var(--base-espacio-2); font-size: var(--uso-letra-nota-font-size); }
.azulejo__pip { width: var(--base-espacio-2); height: var(--base-espacio-2); border-radius: var(--base-radio-total); background: var(--componente-azulejo-libre-marca); }
.azulejo--pocas .azulejo__pip { background: var(--componente-azulejo-pocas-marca); }
.azulejo--lleno, .azulejo--cerrado { background: var(--componente-azulejo-lleno-fondo); border-color: var(--componente-azulejo-lleno-borde); color: var(--componente-azulejo-lleno-texto); cursor: not-allowed; }
.azulejo--en-cola { background: var(--componente-azulejo-en-cola-fondo); border-color: var(--componente-azulejo-en-cola-borde); color: var(--componente-azulejo-en-cola-texto); }
.azulejo__orden { position: absolute; inset: calc(-1 * var(--base-espacio-2)) auto auto calc(-1 * var(--base-espacio-2));
  width: var(--base-espacio-5); height: var(--base-espacio-5); border-radius: var(--base-radio-total); display: grid; place-items: center;
  background: var(--uso-texto); color: var(--uso-superficie); font-size: var(--uso-letra-nota-font-size); font-weight: var(--base-peso-fuerte); }
```
Estados: libre, pocas, lleno, en tu cola (con orden), inscrito esta semana (`azulejo--en-cola` sin orden + nota «Inscrito esta semana»), cerrado/festivo, guardando (`aria-busy="true"`, opacidad del estado), foco.

## 5. Campo · DS-CAMPO-01

```html
<div class="campo">
  <label class="campo__etiqueta" for="correo">Correo</label>
  <input class="campo__control" id="correo" type="email" autocomplete="email" aria-describedby="correo-error" aria-invalid="true">
  <p class="campo__error" id="correo-error">Escribe un correo válido.</p>
</div>
```
```css
.campo { display: grid; gap: var(--base-espacio-1); }
.campo__etiqueta { font-weight: var(--base-peso-fuerte); }
.campo__control { min-height: var(--componente-campo-alto-minimo); padding: 0 var(--componente-campo-relleno-x); font: inherit; font-size: max(16px, 1rem);
  background: var(--componente-campo-fondo); color: var(--componente-campo-texto); border: var(--base-grosor-fino) solid var(--componente-campo-borde); border-radius: var(--componente-campo-radio); }
.campo__control[aria-invalid="true"] { border-color: var(--componente-campo-borde-error); }
.campo__error { margin: 0; color: var(--componente-campo-texto-error); font-size: var(--uso-letra-nota-font-size); }
.campo__control:disabled { background: var(--uso-desactivado-fondo); color: var(--uso-desactivado-texto); }
```
`font-size` de 16 px mínimo en el control para que iOS no haga zoom.

## 6. Tarjeta (panel)

```html
<section class="tarjeta" aria-labelledby="cola-titulo"><h2 id="cola-titulo">Tu cola</h2>…</section>
```
```css
.tarjeta { background: var(--componente-tarjeta-fondo); color: var(--componente-tarjeta-texto); border: var(--base-grosor-fino) solid var(--componente-tarjeta-borde);
  border-radius: var(--componente-tarjeta-radio); padding: var(--componente-tarjeta-relleno); }
```

## 7. Aviso · DS-AVISO-01

```html
<p class="aviso aviso--atencion" role="status">Los cambios hasta las 10:00 cuentan para hoy.</p>
<p class="aviso aviso--error" role="alert">No se ha podido guardar. Vuelve a intentarlo.</p>
```
```css
.aviso { margin: 0; padding: var(--componente-aviso-relleno); border-radius: var(--componente-aviso-radio); color: var(--componente-aviso-texto);
  background: var(--componente-aviso-info-fondo); border: var(--base-grosor-fino) solid var(--componente-aviso-info-marca); }
.aviso--exito { background: var(--componente-aviso-exito-fondo); border-color: var(--componente-aviso-exito-marca); }
.aviso--atencion { background: var(--componente-aviso-atencion-fondo); border-color: var(--componente-aviso-atencion-marca); }
.aviso--error { background: var(--componente-aviso-error-fondo); border-color: var(--componente-aviso-error-marca); }
```
Borde completo, nunca una barra a un lado.

## 8. Selector de día (navegación de la semana)

```html
<nav class="dias" aria-label="Días de la semana">
  <button class="dias__dia" type="button" aria-current="true">Lun 14</button>
  <button class="dias__dia" type="button">Mar 15</button>
</nav>
```
```css
.dias { display: flex; gap: var(--base-espacio-2); overflow-x: auto; scroll-snap-type: x mandatory; }
.dias__dia { scroll-snap-align: start; min-height: var(--base-medida-tactil); padding: 0 var(--base-espacio-4); border-radius: var(--base-radio-total);
  border: var(--base-grosor-fino) solid var(--uso-borde); background: var(--uso-superficie); color: var(--uso-texto); font: inherit; cursor: pointer; }
.dias__dia[aria-current="true"] { background: var(--uso-texto); color: var(--uso-superficie); border-color: var(--uso-texto); }
```
