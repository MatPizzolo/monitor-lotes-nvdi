# Monitor NDVI de Lotes

**La historia clínica de un lote, vista desde el satélite.**

Elegís un lote —o dibujás el tuyo sobre el mapa— y ves cómo vino cada campaña: la curva de NDVI
armada con imágenes Sentinel-2, campaña por campaña, desde 2017/18 hasta hoy. Donde hubo doble
cultivo, la curva lo muestra sola: dos picos en vez de uno.

Es el Nivel 2 de una escalera de proyectos de machine learning aplicado al agro argentino
(ver [Documentos relacionados](#documentos-relacionados)).

---

## Qué se ve

| Interacción | Qué hace |
|---|---|
| **Elegir un lote** | Lista de lotes de referencia del sur de Córdoba y de zona núcleo. La curva aparece al instante: está precomputada. |
| **Dibujar un lote** | Marcás tu campo sobre el mapa con el dedo o el mouse y la serie se calcula en vivo contra Earth Engine. |
| **Comparar campañas** | Dos campañas superpuestas en el mismo gráfico. La 22/23 contra una normal es la comparación que más habla. |
| **Anotación de doble cultivo** | La curva marca los picos y los etiqueta según la ventana de la campaña: pico invernal ≈ trigo, pico estival tardío ≈ soja de segunda. |

La campaña agrícola va del **1 de julio al 30 de junio**. Todos los ejes de tiempo usan ese corte,
no el año calendario.

## Datos

| Colección | Para qué | Desde |
|---|---|---|
| `COPERNICUS/S2_SR_HARMONIZED` | Reflectancia de superficie. NDVI = (B8 − B4) / (B8 + B4), a 10 m | 2017-03-28 |
| `GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED` | Enmascarado de nubes y sombras. Banda `cs`, se descarta por debajo de 0.60 | 2015-06-27 |

El límite real de la serie lo pone Sentinel-2 L2A: **la primera campaña completa es la 2017/18**.
Cualquier cosa anterior no existe en esta fuente y la app no la ofrece.

## Zona de cobertura

Los lotes de referencia están repartidos a propósito entre dos regiones, porque la comparación
entre ellas *es* parte de lo que el proyecto muestra:

| Región | Localidades | Qué se ve en la curva |
|---|---|---|
| **Sur de Córdoba** (default) | Río Cuarto, Las Higueras, Sampacho | Maíz, soja y maní. Ciclos largos de verano, un pico dominante por campaña. |
| **Zona núcleo** | Pergamino, Junín, Venado Tuerto | Donde el doble cultivo trigo / soja de segunda es más frecuente y el patrón de dos picos aparece más nítido. |

Poner las dos regiones al lado permite mostrar en la misma pantalla por qué una campaña de
Río Cuarto no se lee igual que una de Pergamino.

Fuera de estas zonas la app igual funciona: cualquier polígono dibujado dentro de Argentina
devuelve su serie.

## Stack

- **Backend:** FastAPI + `earthengine-api` (autenticación por service account). Solo API:
  el cálculo en vivo, la fenología y los tiles. No sirve frontend.
- **Entorno backend:** Python 3.12 gestionado con `uv`, contenedor Docker
- **Frontend:** Next.js (App Router) + TypeScript + Tailwind CSS. Leaflet para el mapa y el
  dibujo de polígonos, uPlot para las series — elegidos por peso, no por comodidad — cargados
  como componentes cliente bajo demanda.
- **Deploy:** frontend en Vercel; API en Cloud Run, misma región que el proyecto de Earth Engine
- **Sin base de datos:** las series de los lotes de referencia son archivos JSON versionados en
  el repo, que el build de Next.js empaqueta y Vercel sirve estáticos. La demo de referencia no
  toca la API.

## Estructura

```
src/monitor/
  main.py          # app FastAPI (solo API) y CORS restringido al dominio del frontend
  ee_client.py     # inicialización de Earth Engine con service account
  ndvi.py          # pipeline: filtrado → Cloud Score+ → NDVI → reduceRegion
  fenologia.py     # suavizado, detección de picos y etiquetado de cultivo
  lotes.py         # carga de lotes de referencia y sus series precomputadas
  schemas.py       # modelos Pydantic de request y response
  settings.py      # configuración por variables de entorno
data/
  lotes.geojson    # geometrías de referencia — única fuente de verdad
  series/          # series precomputadas, una por lote, versionadas en git
scripts/
  precompute.py    # regenera data/series/ contra Earth Engine
frontend/          # app Next.js + Tailwind, deployada en Vercel
  app/             # rutas y layout (App Router)
  components/      # mapa (Leaflet), gráfico (uPlot), selector, comparación
  lib/             # cliente de la API, tipos, utilidades de campaña
  public/data/     # lotes.geojson y series/ copiados en build time — la demo offline
tests/
docs/
  SPEC.md          # decisiones técnicas, algoritmo y cronograma
  DOMINIO.md       # glosario agro y satelital
  DATOS.md         # contrato de archivos, registro de lotes, licencias
  INFRA.md         # despliegue, operación y plan de caída
```

## Cómo correrlo

Requiere una cuenta de Google Cloud con la API de Earth Engine habilitada y un
[service account registrado en Earth Engine](https://developers.google.com/earth-engine/guides/service_account).

```bash
# Backend (API)
cp .env.example .env          # completar GEE_SERVICE_ACCOUNT y GEE_KEY_PATH
make install                  # uv sync
make dev                      # API en http://localhost:8000
make test
make precompute               # regenera data/series/ — solo si cambian los lotes
make docker                   # build de la imagen

# Frontend (en otra terminal)
cd frontend
npm install
npm run dev                   # http://localhost:3000 — apunta a la API vía NEXT_PUBLIC_API_URL
```

El frontend levanta y muestra la lista de lotes de referencia **sin la API corriendo**: las series
precomputadas se copian a `frontend/public/data/` en build time. La API solo hace falta para
dibujar un lote en vivo.

La key JSON del service account vive fuera del repo y su ruta se pasa por `GEE_KEY_PATH`.
Está en `.gitignore` y no debe entrar a git bajo ninguna circunstancia.

## Requisitos no negociables

1. **La demo no depende de la red.** Las series de `data/series/` viajan dentro del build de
   Next.js y se sirven estáticas desde Vercel. Si Earth Engine no responde, la API está caída o
   se acabó la cuota, la lista de lotes sigue funcionando completa.
2. **Mobile-first real.** El uso previsto es un celular con 4G en un predio ferial.
   LCP < 2.5 s con throttling "Slow 4G" en DevTools.
3. **Peso:** carga inicial < 500 KB transferidos. Next.js + React ya consumen ~110 KB gz de ese
   margen; el resto se defiende con dynamic imports y sin librerías de componentes.
4. **Honestidad del método.** La anotación de doble cultivo es una heurística sobre la forma de la
   curva, no un clasificador entrenado. La interfaz lo dice y muestra los picos detectados para que
   cualquiera pueda discutirlos. Ver [`docs/SPEC.md`](docs/SPEC.md).
5. **Español primero.** Toda la interfaz en español rioplatense; el código y los comentarios en inglés.
6. **Accesibilidad base:** contraste AA, foco visible, `prefers-reduced-motion` respetado.

## Estado

| Interacción | Estado |
|---|---|
| Elegir un lote de la lista | 🟡 En construcción |
| Anotación de doble cultivo | 🟡 En construcción |
| Dibujar un lote propio | 🟡 En construcción |
| Comparar dos campañas | 🟡 En construcción |

Las dos primeras filas son el piso: sin ellas el proyecto no se muestra.
Las dos últimas son las primeras en caer si el tiempo no alcanza.

## Documentos relacionados

- [`docs/SPEC.md`](docs/SPEC.md) — contrato de la API, pipeline NDVI, algoritmo de detección y cronograma
- [`docs/DOMINIO.md`](docs/DOMINIO.md) — glosario agro y satelital: campaña, doble cultivo, NDVI, las zonas
- [`docs/DATOS.md`](docs/DATOS.md) — contrato de los archivos de `data/`, registro de lotes, fuentes y atribución
- [`docs/INFRA.md`](docs/INFRA.md) — despliegue en Cloud Run, checklist del evento y plan de caída
- [`CLAUDE.md`](CLAUDE.md) — contexto e instrucciones para trabajar este repo con Claude Code

Código abierto bajo licencia MIT — ver [`LICENSE`](LICENSE).

Fuera de este repositorio, en el portfolio: la web que linkea este proyecto (`portfolio/`)
y el documento de la escalera completa de proyectos, del Nivel 1 (WeedAPI) al Nivel 6 (edge en Jetson).
