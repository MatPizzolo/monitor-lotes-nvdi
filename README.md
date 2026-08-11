# Monitor NDVI de lotes

[English](README.en.md)

**La historia clínica de un lote, vista desde el satélite.**

Elegís un lote —o dibujás el tuyo sobre el mapa— y ves cómo vino cada campaña: la curva de NDVI
armada con imágenes Sentinel-2, campaña por campaña, desde 2017/18 hasta hoy. Donde hubo doble
cultivo, la curva lo muestra sola: dos picos en vez de uno. Sobre esa curva corre una heurística de
fenología que detecta los picos y los etiqueta por la ventana del calendario en la que caen — no es
un clasificador entrenado, y la API y la interfaz lo dicen con esas palabras.

---

## Qué se ve

| Interacción | Qué hace |
|---|---|
| **Elegir un lote** | Lista de lotes de referencia del sur de Córdoba y de zona núcleo. La curva aparece al instante: está precomputada y viaja dentro del build del frontend. |
| **Dibujar un lote** | Marcás tu campo sobre el mapa con el dedo o el mouse y la serie se calcula en vivo contra Earth Engine. |
| **Comparar campañas** | Dos campañas superpuestas en el mismo gráfico, con un texto que las contrasta. La 22/23 contra una normal es la comparación que más habla. |
| **Anotación de doble cultivo** | La curva marca los picos y los etiqueta según la ventana de la campaña: pico invernal ≈ probable trigo o cebada, pico estival tardío ≈ probable soja de segunda o maíz tardío. |

La campaña agrícola va del **1 de julio al 30 de junio**. Todos los ejes de tiempo usan ese corte, no
el año calendario.

## Cómo funciona

**El pipeline de NDVI.** Se filtra la colección Sentinel-2 L2A por geometría y ventana de campaña, se
enmascara con Cloud Score+ descartando por debajo de `cs = 0.60`, se calcula
`NDVI = (B8 − B4) / (B8 + B4)` y se reduce sobre el lote. Antes de reducir se aplica un buffer de
**−20 m** para no medir el alambrado ni la banquina, y una observación se descarta si quedan menos
del **60 %** de los píxeles válidos tras el enmascarado. Esos parámetros viven en
`pipeline_info.py` y **se graban dentro de cada respuesta y de cada archivo de serie**: una curva
siempre viaja con las reglas que la produjeron.

**La fenología es pura y auditable.** `fenologia.py` recibe una lista de fechas y valores y devuelve
picos y etiquetas. Sin red, sin Earth Engine, sin estado. Interpola a una grilla regular de 10 días,
suaviza con filtro de mediana + Savitzky-Golay y busca picos con prominencia mínima 0.15, NDVI mínimo
0.45 y separación mínima de 60 días. La etiqueta sale de en qué ventana del calendario cae el pico,
no de un modelo. Se testea con series fijas guardadas como fixtures.

**El relato se arma con plantillas, a propósito.** `relato.py` compone cada frase a partir de piezas
fijas, de modo que la redacción no pueda afirmar más de lo que la heurística sabe: siempre "probable
trigo", nunca "es trigo".

**La validación de geometría corre antes de gastar cuota.** `geo.py` verifica que el polígono esté
dentro de Argentina, que tenga entre 1 y 2000 ha, que no supere 500 vértices y que no se
auto-intersecte — todo sin tocar Earth Engine, y devolviendo un `422` con el motivo en castellano.

**Earth Engine está confinado.** Solo `ee_client.py` y `ndvi.py` importan `ee` o salen a la red. Es la
regla que deja testeable a todo lo demás, y la que permite que la API arranque sin credenciales.

**Degradación explícita.** Si no hay credenciales configuradas, `POST /serie` y `GET /tiles/ndvi`
devuelven `503` con un mensaje que dice qué sigue funcionando; `/lotes` y `/lotes/{id}/serie` siguen
respondiendo desde archivos.

## Datos

| Colección | Para qué | Desde |
|---|---|---|
| `COPERNICUS/S2_SR_HARMONIZED` | Reflectancia de superficie. NDVI = (B8 − B4) / (B8 + B4), a 10 m | 2017-03-28 |
| `GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED` | Enmascarado de nubes y sombras. Banda `cs`, se descarta por debajo de 0.60 | 2015-06-27 |

El límite real de la serie lo pone Sentinel-2 L2A: **la primera campaña completa es la 2017/18**.
Cualquier cosa anterior no existe en esta fuente y la app no la ofrece.

## Zona de cobertura

Los lotes de referencia están repartidos a propósito entre dos regiones, porque la comparación entre
ellas *es* parte de lo que el proyecto muestra:

| Región | Localidades | Qué se ve en la curva |
|---|---|---|
| **Sur de Córdoba** (default) | Río Cuarto, Las Higueras, Sampacho | Maíz, soja y maní. Ciclos largos de verano, un pico dominante por campaña. |
| **Zona núcleo** | Pergamino, Junín, Venado Tuerto | Donde el doble cultivo trigo / soja de segunda es más frecuente y el patrón de dos picos aparece más nítido. |

Fuera de estas zonas la app igual funciona: cualquier polígono dibujado dentro de Argentina devuelve
su serie.

## API

Base: `http://localhost:8000`. Documentación interactiva en `/docs`.

| Método | Ruta | Qué hace |
|---|---|---|
| `GET` | `/lotes` | GeoJSON de los lotes de referencia. Si el archivo no existe devuelve una colección vacía en vez de romper |
| `GET` | `/lotes/{lote_id}/serie` | Serie precomputada del lote. Acepta `?campanas=2022/23,2023/24` para filtrar. `404` si no existe |
| `POST` | `/fenologia` | Recibe puntos `(fecha, ndvi)` y devuelve picos y etiquetas. No toca la red: es la heurística sola |
| `POST` | `/serie` | Polígono + campañas → serie en vivo contra Earth Engine, con fenología, relato y comparativa. `422` si la geometría no valida, `503` si no hay credenciales |
| `GET` | `/tiles/ndvi` | URL de tiles de NDVI para una campaña y fecha. `422` si los parámetros no validan, `503` sin credenciales |

`/serie` y `/tiles/ndvi` cachean en memoria por clave de request: cada llamada a Earth Engine son
segundos de espera frente a una persona.

## Stack

- **Backend:** FastAPI + `earthengine-api` (autenticación por service account). Solo API: el cálculo
  en vivo, la fenología y los tiles. No sirve frontend.
- **Entorno backend:** Python 3.12 gestionado con `uv`, contenedor Docker.
- **Frontend:** Next.js (App Router) + TypeScript + Tailwind CSS. Leaflet para el mapa y el dibujo de
  polígonos, uPlot para las series —elegidos por peso, no por comodidad— cargados como componentes
  cliente bajo demanda.
- **Deploy:** frontend en Vercel; API en Cloud Run, misma región que el proyecto de Earth Engine.
- **Sin base de datos:** las series de los lotes de referencia son archivos JSON versionados en el
  repo, que el build de Next.js empaqueta y Vercel sirve estáticos. **La demo de referencia no toca
  la API**: si Earth Engine no responde o la API está caída, la lista de lotes sigue entera.

## Estructura

```
src/monitor/
  main.py          # app FastAPI (solo API) y CORS restringido al dominio del frontend
  ee_client.py     # inicialización de Earth Engine con service account
  ndvi.py          # pipeline: filtrado → Cloud Score+ → NDVI → reduceRegion
  fenologia.py     # suavizado, detección de picos y etiquetado — módulo puro
  relato.py        # resúmenes en castellano armados con plantillas — módulo puro
  geo.py           # validación de polígonos antes de gastar cuota de Earth Engine
  lotes.py         # carga de lotes de referencia y sus series precomputadas
  pipeline_info.py # parámetros del pipeline, grabados en cada serie
  schemas.py       # modelos Pydantic de request y response
  settings.py      # configuración por variables de entorno
data/                # todavía vacío — ver Estado
  lotes.geojson    # geometrías de referencia — única fuente de verdad
  series/          # series precomputadas, una por lote
scripts/
  precompute.py    # regenera data/series/ contra Earth Engine
frontend/          # app Next.js + Tailwind, deployada en Vercel
  app/             # rutas y layout (App Router)
  components/      # LoteMap, SerieChart, DrawTool, CampanaSelector
  lib/             # cliente de la API, tipos, utilidades de campaña
  scripts/         # copy-data.mjs: copia data/ al build
  public/data/     # lotes.geojson y series/ copiados en build time — la demo offline
tests/
  fixtures/        # series grabadas: ningún test necesita red ni credenciales
docs/
  SPEC.md          # decisiones técnicas, contrato de la API y algoritmo
  DOMINIO.md       # glosario agro y satelital
  DATOS.md         # contrato de archivos, registro de lotes, licencias
  INFRA.md         # despliegue y operación
```

## Cómo correrlo

Requiere Python 3.12 y [`uv`](https://docs.astral.sh/uv/). Las credenciales de Earth Engine son
**opcionales**: sin ellas la API arranca igual y sirve todo lo precomputado. Para el cálculo en vivo
hacen falta una cuenta de Google Cloud con la API de Earth Engine habilitada y un
[service account registrado en Earth Engine](https://developers.google.com/earth-engine/guides/service_account).

```bash
# Backend (API)
cp .env.example .env          # opcional: completar solo si querés cálculo en vivo
make install                  # uv sync
make dev                      # API en http://localhost:8000
make test
make lint
make precompute               # regenera data/series/ — necesita credenciales
make docker                   # build de la imagen

# Frontend (en otra terminal)
cd frontend
npm install
npm run dev                   # http://localhost:3000
```

El `predev`/`prebuild` del frontend corre `scripts/copy-data.mjs`, que copia `data/lotes.geojson` y
`data/series/` a `public/data/`. Si esos archivos no están, empaqueta una lista vacía y avisa por
consola en vez de fallar el build.

### Variables de entorno

| Variable | Default | Para qué |
|---|---|---|
| `GEE_SERVICE_ACCOUNT` | `""` | Mail del service account. Vacío = sin cálculo en vivo |
| `GEE_KEY_PATH` | `""` | Ruta a la key JSON, relativa a la raíz del repo. `secrets/` está en `.gitignore` |
| `GEE_PROJECT` | `""` | Proyecto de GCP con la API de Earth Engine habilitada |
| `CORS_ORIGINS` | `http://localhost:3000` | Orígenes permitidos, separados por coma |
| `NEXT_PUBLIC_API_URL` | `""` | *(frontend)* Base de la API. Vacío = solo datos precomputados |

Que las tres primeras estén vacías por default es deliberado: la API tiene que bootear y servir datos
precomputados sin ellas. La key JSON nunca entra a git; si pasa, la respuesta es rotar la key.

## Tests

```bash
make test     # 49 tests
make lint     # ruff check + format --check
```

Cubren la API precomputada y la viva (con Earth Engine mockeado), la fenología contra series fijas,
la validación de geometrías, el relato, los esquemas, el precómputo y la configuración. **Ningún test
toca la red ni necesita credenciales**: un test que las necesita es un test que nadie corre.

## Estado

| Parte | Estado |
|---|---|
| API, fenología, relato y validación de geometría | Implementados y cubiertos por tests |
| Frontend (mapa, gráfico, dibujo, selector de campañas) | Implementado |
| **Lotes de referencia** | **Faltan.** `data/lotes.geojson` y `data/series/` no están en el repo: hoy `/lotes` devuelve una colección vacía y el frontend empaqueta una lista vacía |
| Cálculo en vivo contra Earth Engine | Implementado, pero requiere credenciales; sin ellas responde `503` |
| Deploy | Sin URL pública todavía |

Las geometrías de los lotes se dibujan a mano sobre imagen satelital: coordenadas inventadas caen en
el medio de un campo ajeno o de una ruta, así que quedan pendientes en vez de improvisadas. Una vez
que existan, `make precompute` genera las series y la demo offline queda completa.

## Documentos relacionados

- [`docs/SPEC.md`](docs/SPEC.md) — contrato de la API, pipeline NDVI y algoritmo de detección
- [`docs/DOMINIO.md`](docs/DOMINIO.md) — glosario agro y satelital: campaña, doble cultivo, NDVI, las zonas
- [`docs/DATOS.md`](docs/DATOS.md) — contrato de los archivos de `data/`, registro de lotes, fuentes y atribución
- [`docs/INFRA.md`](docs/INFRA.md) — despliegue en Cloud Run y operación
- [`../mapa-cultivos/README.md`](../mapa-cultivos/README.md) — clasificación de cultivos sobre las
  mismas imágenes Sentinel-2, con benchmark contra los embeddings de AlphaEarth

## Licencia

Código abierto bajo licencia MIT — ver [`LICENSE`](LICENSE).
