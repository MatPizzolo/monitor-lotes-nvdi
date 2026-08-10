# CLAUDE.md — Contexto e instrucciones para Claude Code

## Qué es este proyecto

Monitor NDVI de Lotes: backend FastAPI + Earth Engine que arma la curva de NDVI de un lote agrícola,
campaña por campaña, y anota el patrón de doble cultivo. Es el **Nivel 2** de la escalera de
proyectos del portfolio AgTech de Mateo Pizzolo.

Destino: **AgTech Week Río Cuarto, 12-13 de agosto de 2026**. Se muestra en vivo, en un stand,
desde el celular de otra persona, con el 4G de un predio ferial.

Documentos de referencia, en orden de lectura:

- [`README.md`](README.md) — qué es, datos, cómo correrlo, requisitos no negociables
- [`docs/SPEC.md`](docs/SPEC.md) — contrato de API, pipeline NDVI, algoritmo, cronograma
- [`docs/DOMINIO.md`](docs/DOMINIO.md) — glosario agro y satelital. **No reinventar dominio: está todo ahí.**
- [`docs/DATOS.md`](docs/DATOS.md) — contrato de los archivos de `data/`, registro de lotes, licencias y cuotas
- [`docs/INFRA.md`](docs/INFRA.md) — despliegue, operación y plan de caída

## Prioridades (en este orden)

1. **Que la demo no dependa de la red.** Las series de `data/series/` —precomputadas y versionadas
   en git— se empaquetan en el build de Next.js y se sirven estáticas desde Vercel: la lista de
   lotes funciona aunque Cloud Run y Earth Engine estén caídos. Ninguna feature puede romper esa
   propiedad. Ante cualquier duda de diseño, gana la opción que sigue funcionando sin backend.
2. **Que se entienda sin explicación.** El criterio de éxito es un productor entendiendo la curva
   en 30 segundos, solo. Ver `docs/DOMINIO.md → Cómo hablar de esto` para el registro.
3. **Honestidad del método.** La detección de doble cultivo es una heurística sobre la forma de la
   curva, no un clasificador. Se dice así en el código, en la API y en la interfaz. Nunca "es trigo";
   siempre "probable trigo", con la evidencia a la vista.

## Convenciones de código

- Python 3.12, dependencias con `uv`. Type hints en todo. Pydantic v2 para los esquemas de la API.
- **Earth Engine vive confinado en `ee_client.py` y `ndvi.py`.** Ningún otro módulo importa `ee`
  ni hace llamadas a la red. Es la regla que hace testeable al resto.
- **`fenologia.py` es puro:** entra una serie de números, salen picos y etiquetas. Sin red, sin
  estado, sin Earth Engine. Se testea con series fijas guardadas como fixtures.
- **Ningún test toca la red.** Los tests del pipeline usan series grabadas en `tests/fixtures/`.
  Un test que necesita credenciales de GEE para correr es un test que nadie va a correr.
- `ruff` para estilo y lint. Sin excepciones silenciadas sin comentario que explique por qué.
- Código, nombres y comentarios **en inglés**. Todo string visible al usuario, **en español
  rioplatense con voseo**.
- Frontend con **Next.js (App Router) + TypeScript + Tailwind CSS**, deployado en Vercel como
  proyecto aparte en `frontend/`. Leaflet y uPlot siguen siendo las librerías de mapa y gráfico;
  entran como componentes cliente vía `dynamic import` con `ssr: false`, y la herramienta de
  dibujo se carga bajo demanda.
- **El frontend no depende del backend para la demo de referencia:** `data/lotes.geojson` y
  `data/series/*.json` se copian al build de Next en build time. FastAPI se llama solo para el
  dibujo en vivo (`POST /serie`, `POST /fenologia`) y los tiles.

## Qué NO hacer

- **No agregar dependencias sin justificar peso y beneficio.** El presupuesto es < 500 KB
  transferidos en la carga inicial (Next.js + React ya consumen ~110 KB gz de ese margen).
  Prohibidas por defecto: librerías de componentes (MUI, Ant, shadcn completo), librerías de
  gráficos pesadas (Chart.js, Plotly, D3 completo), paquetes de íconos enteros, y cualquier
  framework además de Next.
- **No meter una base de datos.** Las series precomputadas son archivos. Es deliberado.
- **No calcular en vivo lo que puede estar precomputado.** Cada llamada a Earth Engine son segundos
  de espera frente a una persona parada en un stand.
- **No commitear la key del service account.** Nunca. Si pasa, la respuesta es rotar la key,
  no reescribir la historia de git.
- **No inventar geometrías de lotes.** Las coordenadas plausibles caen en el medio de un campo
  ajeno o de una ruta. Los lotes los dibuja Mateo sobre imagen satelital.
- **No prometer en la interfaz lo que el método no puede hacer.** Sobre todo: NDVI no distingue
  soja de maíz. Ver `docs/DOMINIO.md → Lo satelital`.

## Definición de "hecho" para cualquier tarea

- `make test` pasa, y ningún test nuevo necesita red ni credenciales
- `make lint` limpio; si se tocó el frontend, `npm run lint` y `npm run build` en `frontend/` también
- Si se tocó el pipeline: se regeneró `data/series/` con `make precompute` y se revisó el diff
- Si se tocó la interfaz: verificado en viewport 390px con throttling Slow 4G
- Si se agregó texto visible: español rioplatense, registro de `docs/DOMINIO.md`
- El frontend sigue mostrando la lista de lotes con su curva **sin backend levantado y sin
  credenciales de Earth Engine configuradas**. Es la prueba de que la red de seguridad sigue en pie.

## Inputs que aporta Mateo (bloqueantes)

Estas cosas no se pueden inventar. Mientras falten van como `TODO:` explícito, nunca como un valor
plausible improvisado:

- **`data/lotes.geojson`** — las geometrías reales, dibujadas sobre imagen satelital. 8-10 lotes,
  mayoría del sur de Córdoba, algunos de zona núcleo con doble cultivo visible.
- **Proyecto de GCP + service account + key JSON** con la API de Earth Engine habilitada
- **URL de producción del frontend en Vercel**, que después se carga como `demoUrl` en el
  `projects.ts` del portfolio, y **URL de la API en Cloud Run**, que el frontend recibe por
  variable de entorno (`NEXT_PUBLIC_API_URL`)
- **Qué lote abre por defecto** — decide el primer segundo de la demo

## Decisiones abiertas

- **Choque de fechas con el portfolio.** `portfolio/CLAUDE.md` dice que el contenido se cierra el
  viernes 7 de agosto y que si al 7 el Monitor NDVI no está deployado, su card `live` se queda sin
  destino. El cronograma de `docs/SPEC.md` deploya el lunes 10. Sin resolver.
  La salida propuesta —y no adoptada todavía— es reservar la URL de Vercel el día 1 con un stub
  y deployar continuo encima, para que la URL exista y sea estable desde el arranque. Con el
  frontend en Vercel esto es barato: cada push ya deploya.
- **Divergencias con el documento maestro.** `portfolio-agtech-escalera-proyectos.md` y
  `portfolio/README.md` todavía describen este proyecto como Earth Engine App publicada y con
  estado `live`, y ubican el hero NDVI en zona núcleo. Está desactualizado en los tres puntos.
  **Ante cualquier divergencia manda el `README.md` de este repo.**

## Flujo de trabajo sugerido

1. Ante cualquier tarea que toque dominio agro, leer `docs/DOMINIO.md` antes de escribir nada.
2. Si la tarea toca el pipeline o el algoritmo, releer la sección correspondiente de `docs/SPEC.md`:
   las decisiones ya están tomadas y tienen su porqué escrito.
3. Proponer el plan en 2-3 líneas antes de codear si la tarea toca más de un módulo.
4. Al terminar, reportar qué se verificó de la definición de "hecho" — no asumirla.
