# Task 14 — Report: Pulido final (copy es-AR, accesibilidad, presupuesto de peso)

## Resumen

Pasada de copy rioplatense sobre todos los strings visibles de `frontend/`, foco visible AA en
todo control interactivo, `prefers-reduced-motion` en `globals.css`, pie de página con la
atribución y la nota de honestidad obligatorias, y localización al español del toolbar de
`leaflet-draw` (hallazgo no listado en el brief textual, ver abajo). Presupuesto de peso medido
por inspección directa de los artefactos de `npm run build` (no hay navegador en este sandbox).
Sin git (regla dura de la tarea): no se creó ningún commit.

## Archivos modificados

- **`frontend/app/page.tsx`**:
  - Botón principal "Dibujar mi lote" → **"Dibujá tu lote"** (voseo consistente con el README,
    que ya describe la acción como "dibujás el tuyo sobre el mapa", y con el resto de los
    imperativos de la interfaz: "Elegí un lote", "Marcá los vértices...").
  - Mensaje de doble cultivo reformulado: "Esta campaña muestra el patrón de doble cultivo: dos
    picos en la misma campaña." → **"Este lote tuvo doble cultivo: la curva marca dos picos en la
    misma campaña."** (menos redundante, mismo registro, sin afirmar especie — sigue sin decir
    "es trigo").
  - Comentario que citaba el texto viejo del botón, actualizado.
  - Constante `FOCUS` con las clases Tailwind de foco visible AA (`focus-visible:outline-none
    focus-visible:ring-2 focus-visible:ring-green-700 focus-visible:ring-offset-2`), aplicada a
    los 4 botones ("Dibujá tu lote", "Cancelar dibujo", "Comparar campañas", "Dejar de comparar")
    y a los 3 `<select>` (lote, campaña, campaña a comparar).
  - Reestructurado el `return`: ahora es un fragment con `<main className="... flex-1 ...">` y un
    `<footer>` hermano, para que el `flex flex-col` de `layout.tsx` empuje el pie de página al
    fondo de la pantalla. Footer nuevo:
    ```
    <footer className="mx-auto w-full max-w-3xl px-4 py-3 text-xs text-neutral-500 space-y-1">
      <p>Contiene datos Copernicus Sentinel modificados (2017-2026).</p>
      <p>La anotación de doble cultivo es una heurística sobre la forma de la curva, no un clasificador.</p>
    </footer>
    ```
    (Textos verbatim del brief. El mapa (`LoteMap.tsx`) ya trae su propia atribución de tiles —
    "Imágenes © Esri · Contiene datos Copernicus Sentinel modificados (2017-2026)" — el footer la
    complementa agregando la nota de honestidad del método, que no tiene otro lugar visible en la
    interfaz.)

- **`frontend/app/globals.css`**: agregado bloque `@media (prefers-reduced-motion: reduce)` que
  fuerza `animation-duration`, `transition-duration` a `0.01ms` y `scroll-behavior: auto` en todo
  el árbol. No había transiciones/animaciones explícitas antes de esta tarea; esto deja la base
  lista para cualquier micro-interacción futura sin tener que volver a tocar `globals.css`.

- **`frontend/components/DrawTool.tsx`** (hallazgo, no pedido en el brief textual pero dentro del
  alcance de "cada string visible en `frontend/`" de la instrucción ajustada): `leaflet-draw` trae
  su toolbar **en inglés por defecto** y no incluye i18n en el paquete — sin tocarlo, la única
  parte de la demo con texto en inglés habría sido justo el control que usa el productor para
  dibujar su lote (botón "Draw a polygon", tooltips "Click to start drawing shape.", etc.). Agregué
  `localizarDrawLocal()`, que sobreescribe `L.drawLocal` con las claves que efectivamente se
  muestran dado que solo se habilita `polygon` + `edit` (ver `draw.toolbar.buttons.polygon`,
  `draw.handlers.polygon.tooltip.*`, `draw.handlers.polyline.error` — que Polygon reutiliza para el
  error de auto-intersección —, y todo `edit.toolbar`/`edit.handlers`), en voseo rioplatense
  ("Tocá para empezar a marcar tu lote.", "Arrastrá los puntos para ajustar el lote.", "Dibujá un
  polígono"), llamada una vez al montar el componente antes de crear el `L.Control.Draw`.

## Copy — verificación contra `docs/DOMINIO.md → Cómo hablar de esto`

- Voseo: "Elegí un lote", "Elegí una campaña", "Dibujá tu lote", "Marcá los vértices...", "Tocá
  para...", "Arrastrá los puntos...", "Mirá la curva..." (meta description en `layout.tsx`, ya
  estaba bien). Ningún "seleccione"/"usted" en todo `frontend/`.
- Eje "verde del lote": ya presente desde antes en el eje Y de `SerieChart.tsx`
  (`"verde del lote (NDVI)"`) y en el `aria-label` del gráfico — no requirió cambios.
- "Probable", nunca certeza de especie: `lib/campanas.ts` (`ETIQUETAS`) ya decía "Probable trigo o
  cebada" / "Probable soja de segunda o maíz tardío"; el mensaje de doble cultivo (ajustado en esta
  tarea) tampoco nombra especie, solo describe la forma de la curva.
- Infinitivos como "Cancelar dibujo", "Comparar campañas", "Dejar de comparar", "Guardar",
  "Cancelar" (toolbar de dibujo) se dejaron así: son etiquetas de acción, no instrucciones
  dirigidas a la persona (patrón estándar, no conflictúa con el voseo de las instrucciones).
- Revisé también `lib/api.ts`, `lib/types.ts`, `lib/campanas.ts`, `LoteMap.tsx`, `SerieChart.tsx`,
  `layout.tsx`: sin strings pendientes de ajustar más allá de lo ya listado.

## Accesibilidad

- **Foco visible**: `focus-visible:ring-2` (+ `outline-none` + `ring-offset-2`) en los 4 botones y
  los 3 `<select>` de `page.tsx`, color `ring-green-700` (mismo verde de marca que usa
  `SerieChart.tsx` para la serie principal, `#15803d`).
- **Contraste AA verificado** (fórmula WCAG 2.1, luminancia relativa sRGB, contra blanco `#ffffff`):

  | Color | Uso | Ratio calculado |
  |---|---|---|
  | `#15803d` (green-700) | anillo de foco, línea principal del gráfico | **5.02:1** |
  | `#166534` (green-800) | texto del aviso de doble cultivo | **7.13:1** |
  | `#991b1b` (red-800) | texto de error (`role="alert"`) | **8.31:1** |
  | `#b45309` (amber-700) | línea de comparación del gráfico | **5.02:1** |

  Los cuatro superan el umbral AA de 4.5:1 para texto normal (el brief citaba 4.7:1 para el verde
  principal; el cálculo exacto con la fórmula de luminancia relativa da 5.02:1 — mismo resultado
  cualitativo, "pasa cómodo", la diferencia es solo de precisión de cálculo).
- **`prefers-reduced-motion: reduce`**: agregado en `globals.css` (ver arriba).
- No se tocó nada de `LoteMap.tsx`/`SerieChart.tsx` para foco visible: son `<div>` no interactivos
  en sí mismos (Leaflet y uPlot manejan su propio DOM interno; sus controles nativos — zoom del
  mapa, toolbar de dibujo — ya traen foco de sus propias librerías, fuera del alcance de esta
  tarea de pulido de `page.tsx`/`layout.tsx`/`globals.css` según el brief).

## Presupuesto de peso — medido, no estimado

Next.js 16.3.0 con Turbopack ya no imprime la tabla clásica de "First Load JS" en la salida de
`npm run build`; medí directamente los artefactos generados.

**Procedimiento:**
1. `rm -rf .next && npm run build` (limpio, sin caché).
2. `grep -o 'static/chunks/[^"]*\.\(js\|css\)' .next/server/app/index.html` → lista exacta de
   archivos que el HTML de `/` referencia (esto es la verdad, no una inferencia del manifest).
3. Tamaño real transferido = `gzip -c <archivo> | wc -c` de cada uno (gz, como pide el brief).
4. Verificación cruzada: ningún archivo de esa lista contiene las strings delatoras
   `arcgisonline` (URL de tiles de Leaflet), `leaflet-draw`/`class uPlot`/`readableArea` — confirma
   que Leaflet, leaflet-draw y uPlot **no** viajan en la carga inicial, solo se piden cuando se
   monta `<LoteMap>`/`<DrawTool>`/`<SerieChart>` vía `dynamic(..., { ssr: false })`.

**Archivos que sí viajan en la carga inicial de `/`** (de `index.html`):

| Archivo | raw (B) | gz (B) | Nota |
|---|---:|---:|---|
| `08ttfj81-47mu.js` | 229 078 | 71 636 | React + runtime de la app |
| `0uiheilk6g3wo.js` | 176 722 | 46 685 | framework Next/React |
| `0cz1d0mv5g_q7.js` | 112 594 | 39 490 | **polyfill `nomodule`** — solo para navegadores sin soporte de módulos ES; un teléfono moderno no lo descarga |
| `09lgyggnhjlha.js` |  21 753 |  7 225 | bootstrap de la ruta |
| `3fntmmi971322.js` |  14 377 |  3 682 | vendor |
| `22r-q1lyma8de.js` |  10 233 |  3 846 | vendor |
| `turbopack-1000bwqb18rvs.js` |   9 619 |  3 848 | runtime Turbopack |
| `2xfr5x3ooz49h.css` |   9 630 |  2 739 | CSS global (Tailwind) |
| `public/data/lotes.geojson` |      42 |     72 | lista vacía (sin `data/lotes.geojson` real todavía — TODO documentado, no bloqueante) |

- **Total conservador (incluye el polyfill `nomodule`, worst case navegador viejo): 179 223 B gz ≈ 175 KiB.**
- **Total realista (teléfono moderno, sin polyfill): 139 733 B gz ≈ 136 KiB.**

Ambos muy por debajo del objetivo de **< 500 KB gz** (margen de ~2.8× incluso en el escenario
conservador). No hizo falta ningún ajuste de code-splitting: Leaflet (`~148 KB raw` / la CSS de
Leaflet `~10.5 KB raw`), leaflet-draw y uPlot ya estaban correctamente diferidos desde tareas
anteriores (10–13) y esta tarea no los tocó.

## LCP en Slow 4G a 390 px — NO medido, estimación de orden de magnitud

No hay navegador disponible en este sandbox; siguiendo la instrucción ajustada, esto es un cálculo
de orden de magnitud a partir del peso medido arriba, **no una medición real**. Queda como
verificación manual pendiente.

Supuestos: Slow 4G ≈ 50 KB/s efectivos de throughput (dado por la tarea); overhead de conexión
(TCP + TLS + primer byte) estimado en ~1.2 s, típico de un RTT ~400 ms del perfil Slow 4G de
DevTools multiplicado por los ~3 round-trips de un handshake HTTPS + request inicial — no medido,
solo una cifra de referencia habitual para ese perfil.

- **`index.html`**: 6 976 B raw / **2 399 B gz** (medido con `gzip -c .next/server/app/index.html`).

**Escenario optimista — el elemento LCP es el `<h1>`** (texto ya presente en el HTML
server-renderizado, la ruta `/` sale marcada `○ (Static) prerendered as static content` en el
build; el texto no depende de que hidrate el JS de React para pintarse, solo de que llegue el HTML
+ el CSS que lo estiliza, que es render-blocking):
- Bytes del critical path: `index.html` (2 399 B) + `globals.css` compilado (2 739 B) ≈ 5.1 KB gz.
- Transferencia a 50 KB/s: ~0.10 s.
- Estimación total: ~1.2 s (conexión) + ~0.1 s (transferencia) + margen de parseo/pintado ≈
  **~1.4 s** → por debajo de 2.5 s.

**Escenario pesimista — el elemento LCP termina siendo el mapa** (plausible: el mapa ocupa más
área de viewport que el título, y el algoritmo de LCP de Chrome prioriza el elemento visible más
grande; un `<div>` vacío no cuenta, pero en cuanto Leaflet pinta los tiles sí puede ganarle al
`<h1>`):
- Bytes propios necesarios antes de que el mapa pueda pintar algo: bundle inicial realista
  (139.7 KB gz) + el chunk de Leaflet que se pide recién al montar `<LoteMap>` (no lo medí exacto
  en esta build por ambigüedad de nombres minificados entre los chunks lazy — usar la cifra
  conservadora de `~43 KB gz` del chunk lazy más pesado observado) ≈ **~183 KB gz**.
- Transferencia a 50 KB/s: **~3.7 s**, más el overhead de conexión (~1.2 s) → **~4.9 s**, sin contar
  los tiles satelitales de Esri (recurso externo, no cubierto por nuestro presupuesto de peso, con
  su propia latencia de host distinto) ni el tiempo de inicialización de Leaflet.
- Esto **superaría** el objetivo de 2.5 s.

**Conclusión honesta:** el presupuesto de bytes está resuelto con margen amplio, pero *cuál*
elemento termina siendo el candidato a LCP es lo que decide si se cumple el objetivo de 2.5 s, y
eso solo se puede confirmar con DevTools real (Performance panel, throttling Slow 4G, viewport
390 px) — **queda pendiente como verificación manual**, tal como indica la instrucción ajustada.
No se fabricó ningún valor de LCP medido.

## Verificación

- **`npx tsc --noEmit`**: limpio, sin salida.
- **`npm run lint`** (`eslint`): limpio, sin salida.
- **`npm run build`** (Turbopack, Next 16.3.0): compila y tipa OK, `/` sigue prerenderizada como
  contenido estático. Advertencia esperada y ya conocida: `data/lotes.geojson no existe: se
  empaqueta una lista vacía` (TODO de Mateo, no bloqueante — ver README/CLAUDE.md).
- **`uv run pytest`**: **34 passed**, sin tocar nada de `src/` en esta tarea (esperado, el brief
  solo toca `frontend/`).
- **`uv run ruff check .`**: `All checks passed!` (verificado igual, aunque no se tocó Python).
- La app sigue sirviendo la lista de lotes sin credenciales de Earth Engine: no se tocó ningún
  módulo de backend ni la lógica de arranque; `npm run build`/`pytest` corrieron sin ninguna
  variable `GEE_*` configurada en este entorno.

## Pendiente / no verificable desde este agente

- **LCP real en DevTools** (390 px, throttling Slow 4G): ver estimación de orden de magnitud
  arriba. Requiere navegador — no disponible en este sandbox.
- **Captura visual del foco** (`focus-visible:ring-2` renderizado) y del footer en viewport móvil:
  no verificado visualmente, solo por inspección de clases/JSX.
- **Toolbar de `leaflet-draw` en español**: la traducción está en el código
  (`localizarDrawLocal()`), pero no pude confirmar visualmente que el texto aparezca correcto en
  el DOM real del control (requiere navegador).

Sin git, según la regla dura de la tarea — no se creó ningún commit.

## Fix post-review: dos hallazgos (coordinador)

**Hallazgo 1 (Importante) — `frontend/app/layout.tsx:7`:** la meta description decía "la curva
de NDVI de tu lote", término listado explícitamente bajo "No decir" en
`docs/DOMINIO.md → Cómo hablar de esto`. Se había revisado el resto de `frontend/` en la pasada de
copy original pero esta línea específica quedó sin ajustar.

**Fix aplicado:**
```diff
- "Mirá la curva de NDVI de tu lote, campaña por campaña, y descubrí el patrón de doble cultivo.",
+ "Mirá cómo vino cada campaña de tu lote, vista desde el satélite: el verde del lote, campaña por campaña, y el patrón de doble cultivo cuando aparece.",
```
Voseo ("Mirá"), "el verde del lote" en vez de "NDVI", sin la sigla en el texto. "Doble cultivo"
se mantiene (es el término de dominio ya definido, no el jerga técnico que la tabla pide esconder).

**Hallazgo 2 (Importante) — `tests/test_api_serie_viva.py`:** `test_serie_viva_503_without_credentials`
y `test_tiles_503_without_credentials` asumían implícitamente la ausencia de configuración de GEE
en el entorno de test. Con un `.env` real ahora presente en la raíz del repo (no leído, no impreso,
no modificado — instrucción explícita del coordinador), `Settings()` lo levanta, `is_configured()`
pasa a `True`, y esos dos tests intentarían un llamado real a Earth Engine en vez de recibir el 503
esperado.

**Fix aplicado** en `tests/test_api_serie_viva.py`:
- Nuevo fixture `sin_credenciales(monkeypatch)` que fuerza `settings.gee_service_account`,
  `settings.gee_key_path`, `settings.gee_project` a `""` vía `monkeypatch.setattr` sobre la
  instancia módulo-level `monitor.settings.settings` (la misma que lee `ee_client.is_configured()`
  en tiempo real, sin caché) — verbatim la propuesta del coordinador.
- Fixture agregado como parámetro a ambos tests: `test_serie_viva_503_without_credentials(sin_credenciales)`
  y `test_tiles_503_without_credentials(sin_credenciales)`. Comentarios de "no override" actualizados
  para reflejar que ahora es un estado forzado, no ambiental.
- `test_tiles_rejects_invalid_campana`: comentario corregido ("no hay credenciales tampoco" ya no
  es cierto con el `.env` real) — sin cambiar el test: `get_tiles` valida `campana`/`fecha` *antes*
  de llamar a `ee_client.is_configured()` (confirmado leyendo `src/monitor/main.py:115-129`), así
  que este test y `test_tiles_rejects_invalid_fecha` siguen dando 422 sin importar el estado de
  credenciales — no necesitaban el fixture.
- `tests/test_settings.py` revisado: ya es hermético (`Settings(_env_file=None)` explícito en
  ambos tests) — no dependía del `.env` ambiental, no requirió cambios.

**Verificación del fix (con el `.env` real presente en el repo):**
```
$ uv run pytest -q
..................................                                       [100%]
34 passed, 1 warning in 1.26s

$ uv run pytest -q -p no:randomly     # segunda corrida, para descartar leakage de estado
..................................                                       [100%]
34 passed, 1 warning in 1.02s

$ uv run ruff check .
All checks passed!

$ npx tsc --noEmit    # frontend, por el cambio en layout.tsx
(sin salida — limpio)

$ npm run lint
> frontend@0.1.0 lint
> eslint
(sin salida — limpio)
```
Búsqueda adicional (`grep -rl "is_configured\|GEE_\|gee_service_account\|gee_key_path\|gee_project\|\.env" tests/`)
confirma que ningún otro archivo de test depende de credenciales ambientales más allá de los dos
ya cubiertos y `test_settings.py` (ya hermético).

No se tocó el ítem de LCP (parqueado, según instrucción explícita — requiere navegador real, lo
mide Mateo). No se leyó, imprimió ni modificó `.env` ni nada bajo `secrets/`. Sin git.
