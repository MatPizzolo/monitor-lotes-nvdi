# Field NDVI Monitor

[Español](README.md)

**A field's medical history, seen from orbit.**

Pick a field — or draw your own on the map — and see how each growing season went: the NDVI curve
built from Sentinel-2 imagery, season by season, from 2017/18 to today. Where there was double
cropping, the curve shows it on its own: two peaks instead of one. A phenology heuristic runs over
that curve, detecting peaks and labeling them by the calendar window they fall into — it is not a
trained classifier, and both the API and the interface say so in those words.

---

## What you see

| Interaction | What it does |
|---|---|
| **Pick a field** | A list of reference fields in southern Córdoba and the core crop region. The curve appears instantly: it is precomputed and ships inside the frontend build. |
| **Draw a field** | Trace your own field on the map with a finger or a mouse and the series is computed live against Earth Engine. |
| **Compare seasons** | Two seasons overlaid on the same chart, with generated text contrasting them. 22/23 against a normal season is the comparison that speaks loudest. |
| **Double-crop annotation** | The curve marks its peaks and labels them by the window of the season: a winter peak ≈ probable wheat or barley, a late-summer peak ≈ probable second soybean or late maize. |

The growing season runs **July 1 to June 30**. Every time axis uses that cut, not the calendar year.

## How it works

**The NDVI pipeline.** The Sentinel-2 L2A collection is filtered by geometry and season window,
masked with Cloud Score+ discarding anything below `cs = 0.60`, then
`NDVI = (B8 − B4) / (B8 + B4)` is computed and reduced over the field. Before reducing, a **−20 m**
buffer is applied so the fence line and the roadside are not measured, and an observation is dropped
if fewer than **60 %** of pixels survive the mask. Those parameters live in `pipeline_info.py` and
are **recorded inside every response and every series file**: a curve always travels with the rules
that produced it.

**Phenology is pure and auditable.** `fenologia.py` takes a list of dates and values and returns
peaks and labels. No network, no Earth Engine, no state. It interpolates onto a regular 10-day grid,
smooths with a median filter plus Savitzky-Golay, and finds peaks with minimum prominence 0.15,
minimum NDVI 0.45 and minimum separation of 60 days. The label comes from which calendar window the
peak falls into, not from a model. It is tested against fixed series stored as fixtures.

**The narrative is template-assembled, on purpose.** `relato.py` builds each sentence from fixed
pieces, so the wording can never claim more than the heuristic knows: always "probable wheat", never
"it is wheat".

**Geometry validation runs before spending quota.** `geo.py` checks that the polygon sits inside
Argentina, covers between 1 and 2000 ha, has at most 500 vertices and does not self-intersect — all
without touching Earth Engine, returning a `422` with the reason in plain Spanish.

**Earth Engine is contained.** Only `ee_client.py` and `ndvi.py` import `ee` or reach the network.
That is the rule that keeps everything else testable, and the one that lets the API boot without
credentials.

**Explicit degradation.** With no credentials configured, `POST /serie` and `GET /tiles/ndvi` return
`503` with a message stating what still works; `/lotes` and `/lotes/{id}/serie` keep answering from
files.

## Data

| Collection | Purpose | Since |
|---|---|---|
| `COPERNICUS/S2_SR_HARMONIZED` | Surface reflectance. NDVI = (B8 − B4) / (B8 + B4), at 10 m | 2017-03-28 |
| `GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED` | Cloud and shadow masking. Band `cs`, discarded below 0.60 | 2015-06-27 |

The real limit on the series comes from Sentinel-2 L2A: **the first complete season is 2017/18**.
Anything earlier does not exist in this source, and the app does not offer it.

## Coverage

Reference fields are deliberately split between two regions, because comparing them *is* part of what
the project shows:

| Region | Localities | What the curve shows |
|---|---|---|
| **Southern Córdoba** (default) | Río Cuarto, Las Higueras, Sampacho | Maize, soybean and peanut. Long summer cycles, one dominant peak per season. |
| **Core crop region** | Pergamino, Junín, Venado Tuerto | Where wheat / second-soybean double cropping is most frequent and the two-peak pattern shows up most clearly. |

Outside these zones the app still works: any polygon drawn inside Argentina returns its series.

## API

Base: `http://localhost:8000`. Interactive docs at `/docs`.

| Method | Path | What it does |
|---|---|---|
| `GET` | `/lotes` | GeoJSON of the reference fields. If the file is missing it returns an empty collection instead of failing |
| `GET` | `/lotes/{lote_id}/serie` | Precomputed series for the field. Accepts `?campanas=2022/23,2023/24` to filter. `404` if unknown |
| `POST` | `/fenologia` | Takes `(date, ndvi)` points and returns peaks and labels. No network: the heuristic alone |
| `POST` | `/serie` | Polygon + seasons → live series against Earth Engine, with phenology, narrative and comparison. `422` if the geometry fails validation, `503` without credentials |
| `GET` | `/tiles/ndvi` | NDVI tile URL for a season and date. `422` on invalid parameters, `503` without credentials |

`/serie` and `/tiles/ndvi` cache in memory per request key: every Earth Engine call is seconds of
waiting in front of a person.

## Stack

- **Backend:** FastAPI + `earthengine-api` (service account auth). API only: live computation,
  phenology and tiles. It does not serve the frontend.
- **Backend environment:** Python 3.12 managed with `uv`, Docker container.
- **Frontend:** Next.js (App Router) + TypeScript + Tailwind CSS. Leaflet for the map and polygon
  drawing, uPlot for the series — chosen for weight, not convenience — loaded as client components
  on demand.
- **Deploy:** frontend on Vercel; API on Cloud Run, same region as the Earth Engine project.
- **No database:** the reference series are JSON files versioned in the repo, packaged by the Next.js
  build and served statically by Vercel. **The reference demo never touches the API**: if Earth
  Engine is unreachable or the API is down, the field list stays whole.

## Layout

```
src/monitor/
  main.py          # FastAPI app (API only) and CORS restricted to the frontend domain
  ee_client.py     # Earth Engine init with a service account
  ndvi.py          # pipeline: filter → Cloud Score+ → NDVI → reduceRegion
  fenologia.py     # smoothing, peak detection and labeling — pure module
  relato.py        # template-built Spanish season summaries — pure module
  geo.py           # polygon validation before spending Earth Engine quota
  lotes.py         # loading of reference fields and their precomputed series
  pipeline_info.py # pipeline parameters, recorded in every series
  schemas.py       # Pydantic request and response models
  settings.py      # environment-driven configuration
data/                # still empty — see Status
  lotes.geojson    # reference geometries — single source of truth
  series/          # precomputed series, one per field
scripts/
  precompute.py    # regenerates data/series/ against Earth Engine
frontend/          # Next.js + Tailwind app, deployed on Vercel
  app/             # routes and layout (App Router)
  components/      # LoteMap, SerieChart, DrawTool, CampanaSelector
  lib/             # API client, types, season helpers
  scripts/         # copy-data.mjs: copies data/ into the build
  public/data/     # lotes.geojson and series/ copied at build time — the offline demo
tests/
  fixtures/        # recorded series: no test needs the network or credentials
docs/
  SPEC.md          # technical decisions, API contract and algorithm
  DOMINIO.md       # agronomic and satellite glossary
  DATOS.md         # file contracts, field registry, licenses
  INFRA.md         # deployment and operations
```

## Running it

Requires Python 3.12 and [`uv`](https://docs.astral.sh/uv/). Earth Engine credentials are
**optional**: without them the API still boots and serves everything precomputed. Live computation
needs a Google Cloud account with the Earth Engine API enabled and a
[service account registered in Earth Engine](https://developers.google.com/earth-engine/guides/service_account).

```bash
# Backend (API)
cp .env.example .env          # optional: fill in only if you want live computation
make install                  # uv sync
make dev                      # API at http://localhost:8000
make test
make lint
make precompute               # regenerates data/series/ — needs credentials
make docker                   # builds the image

# Frontend (in another terminal)
cd frontend
npm install
npm run dev                   # http://localhost:3000
```

The frontend's `predev`/`prebuild` runs `scripts/copy-data.mjs`, which copies `data/lotes.geojson`
and `data/series/` into `public/data/`. If those files are absent it packages an empty list and warns
on the console instead of failing the build.

### Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `GEE_SERVICE_ACCOUNT` | `""` | Service account email. Empty = no live computation |
| `GEE_KEY_PATH` | `""` | Path to the JSON key, relative to the repo root. `secrets/` is gitignored |
| `GEE_PROJECT` | `""` | GCP project with the Earth Engine API enabled |
| `CORS_ORIGINS` | `http://localhost:3000` | Allowed origins, comma-separated |
| `NEXT_PUBLIC_API_URL` | `""` | *(frontend)* API base URL. Empty = precomputed data only |

The first three defaulting to empty is deliberate: the API must boot and serve precomputed data
without them. The JSON key never enters git; if it ever does, the answer is to rotate the key.

## Tests

```bash
make test     # 49 tests
make lint     # ruff check + format --check
```

They cover the precomputed and live API (with Earth Engine mocked), phenology against fixed series,
geometry validation, the narrative generator, the schemas, the precompute script and configuration.
**No test touches the network or needs credentials**: a test that needs them is a test nobody runs.

## Status

| Part | Status |
|---|---|
| API, phenology, narrative and geometry validation | Implemented and covered by tests |
| Frontend (map, chart, drawing, season selector) | Implemented |
| **Reference fields** | **Missing.** `data/lotes.geojson` and `data/series/` are not in the repo: today `/lotes` returns an empty collection and the frontend packages an empty list |
| Live computation against Earth Engine | Implemented, but requires credentials; without them it answers `503` |
| Deployment | No public URL yet |

Field geometries are traced by hand over satellite imagery: invented coordinates land in the middle
of someone else's field or on a highway, so they stay pending rather than improvised. Once they
exist, `make precompute` generates the series and the offline demo is complete.

## Related documents

- [`docs/SPEC.md`](docs/SPEC.md) — API contract, NDVI pipeline and detection algorithm
- [`docs/DOMINIO.md`](docs/DOMINIO.md) — agronomic and satellite glossary
- [`docs/DATOS.md`](docs/DATOS.md) — `data/` file contracts, field registry, sources and attribution
- [`docs/INFRA.md`](docs/INFRA.md) — Cloud Run deployment and operations
- [`../mapa-cultivos/README.md`](../mapa-cultivos/README.md) — crop classification over the same
  Sentinel-2 imagery, benchmarked against AlphaEarth embeddings

## License

Open source under the MIT license — see [`LICENSE`](LICENSE).
