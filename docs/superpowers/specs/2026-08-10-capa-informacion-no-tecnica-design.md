# Capa de información para gente no técnica — diseño

**Fecha:** 2026-08-10 · **Evento:** AgTech Week Río Cuarto, 12-13 ago · **Estado:** aprobado en conversación, pendiente de plan

## Objetivo

Que la pantalla se entienda sin explicación, tanto en el stand como en uso autónomo desde la URL
del portfolio. Tres problemas a resolver: (1) no se sabe qué se mira, (2) no se cuenta la historia
de la campaña, (3) falta contexto de comparación. Se implementa en tres paquetes ordenados por
riesgo — cada uno deja el sitio deployable:

- **A. Encuadre** (solo frontend, sin tocar Python)
- **B. Relato precomputado** (nuevo módulo puro + regenerar series)
- **C. Comparación visual** (solo frontend, sobre datos existentes)

Restricciones vigentes de `CLAUDE.md`: sin dependencias nuevas, < 500 KB, la lista de lotes sigue
funcionando sin backend, honestidad del método (nunca certeza de especie), español rioplatense.

## Ya existe (no rehacer)

- Anotación de picos sobre la curva con `ETIQUETAS` honestas ([SerieChart.tsx:75-95](../../frontend/components/SerieChart.tsx))
- Banda de desvío estándar, eje Y "verde del lote (NDVI)", eje X con meses jul→jun
- Comparación de campañas por overlay alineado por día de campaña

## A. Encuadre (frontend)

1. **Retitular.** `h1`: "¿Cómo vino tu lote?" — debajo, en chico y gris:
   "Monitor NDVI · Sentinel-2, campaña por campaña". La sigla queda en segundo plano
   (`DOMINIO.md → Cómo hablar de esto`).
2. **Ficha del lote.** Bajo el título del lote elegido, una línea con datos que ya están en
   `LoteProps` y hoy no se muestran: `localidad, provincia · superficie_ha ha · cultivo_tipico`.
   `notas_demo` se muestra como texto secundario si no está vacío.
3. **Frase fija bajo el gráfico:** "La línea muestra qué tan verde estuvo el lote visto desde el
   satélite. Más alto, más follaje vivo. Los días nublados se sacan."
4. **Bandas cualitativas en el eje Y.** Fondo del gráfico en tres franjas con fills muy sutiles y
   etiqueta en el margen derecho: 0–0.2 "suelo desnudo", 0.2–0.5 "cultivo creciendo",
   0.5–1 "pleno vigor". Se dibuja con un hook `drawClear`/`draw` de uPlot (sin dependencia nueva).
   El valor numérico sigue en el eje. Los umbrales son ilustrativos y fijos; no se presentan como
   clasificación (son las mismas franjas discursivas de `DOMINIO.md`).

## B. Relato precomputado (pipeline + API + frontend)

**Módulo nuevo `src/monitor/relato.py` — puro, sin red, sin `ee`** (misma regla que
`fenologia.py`). Dos funciones:

- `relato_campana(campana) -> str`: 1-2 frases armadas por plantilla desde los picos.
  Ej.: "Hubo dos cultivos: uno de invierno (probable trigo o cebada) con su mejor momento a
  fines de octubre, y uno de verano que picó a mediados de febrero."
- `comparativa(actual, anterior) -> str | None`: compara pico principal contra la campaña
  anterior. Ej.: "El mejor momento llegó 20 días más tarde y un 15% más abajo que en 2022/23."
  `None` si no hay campaña anterior o si alguna no tiene picos.

Reglas de redacción (plantillas, nunca texto libre):

- Fechas humanizadas por decena del mes: "principios/mediados/fines de octubre".
- Etiquetas con el mismo vocabulario de `ETIQUETAS` del frontend: "probable", nunca especie segura.
- 0 picos → "No se detectó un ciclo de cultivo claro en esta campaña." (sin inventar causa).
- 1 pico → "Hubo un cultivo, con su mejor momento a …".

**Dónde viaja:** dos campos nuevos opcionales por campaña en el JSON de serie: `relato: str` y
`comparativa: str | null`. Se agregan en `make precompute` y también en las respuestas en vivo
(`POST /serie`), que ya calculan fenología — así el lote dibujado también cuenta su historia.
Bump de `esquema` y actualización del contrato en `docs/DATOS.md`. El frontend los trata como
opcionales: series viejas sin los campos siguen renderizando (sin relato).

**Frontend:** el relato reemplaza a la línea actual de doble cultivo (`page.tsx:206-210`) y se
muestra siempre que exista, como párrafo destacado bajo el gráfico. `comparativa` se muestra en
texto secundario cuando hay campaña anterior.

## C. Comparación visual (frontend)

1. **Selector de campañas por miniaturas.** Reemplaza el `<select>` de campaña por una fila
   horizontal (con scroll en mobile) de botones, uno por campaña: sparkline SVG inline
   (`<polyline>` sobre los puntos, ~sin costo de bundle), el nombre de la campaña y un punto
   distintivo si `doble_cultivo`. Accesible: son `<button>` con `aria-label`
   ("Campaña 2022/23, doble cultivo") y `aria-pressed`. De un vistazo se ve qué campaña tuvo
   dos jorobas y cuál vino floja.
2. **Rango histórico del propio lote.** Banda gris detrás de la curva con el mín–máx de las demás
   campañas del lote, alineadas por día de campaña (la utilidad `diaDeCampana` ya existe).
   Responde "¿fue una campaña normal para este lote?" sin datos externos. Se muestra solo si hay
   ≥ 3 campañas, y se oculta en modo comparación (para no superponer tres cosas). Leyenda:
   "rango de las otras campañas del lote".

## Manejo de errores y bordes

- Campaña sin picos: sin marcador, relato de "no se detectó ciclo claro", sin comparativa.
- Lote con una sola campaña (dibujado en vivo): sin selector de miniaturas ni rango histórico.
- Series con `esquema` viejo (sin `relato`): la UI simplemente no muestra el párrafo.
- `notas_demo` vacío: no se renderiza el nodo.

## Testing y definición de hecho

- `relato.py`: tests con fixtures existentes de fenología (doble cultivo, un pico, sin picos,
  campaña seca). Sin red, sin credenciales. `make test` y `make lint` limpios.
- Frontend: `npm run lint` y `npm run build`; verificación en viewport 390px con Slow 4G.
- La lista de lotes con su curva sigue funcionando sin backend y sin credenciales de EE.
- Si se toca el pipeline (B): `make precompute` y revisión del diff — **bloqueado hoy** porque
  `data/series/` está vacío hasta que estén los lotes reales y el registro de EE; B se implementa
  y testea con fixtures igual, y la regeneración queda encadenada a ese pendiente.

## Orden de implementación y riesgos

A → B → C, deployando después de cada paquete. Riesgo principal: evento en ~48 hs con lotes
reales y registro de EE todavía pendientes (ver `MEMORY.md`); por eso A y C no dependen de
regenerar datos, y B es funcional con fixtures aunque las series reales lleguen a último momento.

Fuera de alcance (ideas descartadas por ahora): datos de clima o precios, comparación contra la
zona (requiere datos externos), scrollytelling guiado, base de datos.
