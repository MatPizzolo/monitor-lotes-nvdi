# Capa de información no técnica — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Que la pantalla del Monitor NDVI se entienda sin explicación: encuadre en lenguaje llano, relato precomputado por campaña y comparación visual entre campañas.

**Architecture:** Tres paquetes independientes y deployables en orden A→B→C. A y C son solo frontend sobre datos ya presentes en los JSON. B agrega un módulo puro `src/monitor/relato.py` (mismo régimen que `fenologia.py`: sin red, sin `ee`), cuyos textos viajan como campos nuevos opcionales del esquema de serie (bump a `esquema: 2`) tanto en el precómputo como en `POST /serie`.

**Tech Stack:** Python 3.12 + Pydantic v2 + pytest (backend), Next.js App Router + TypeScript + Tailwind + uPlot (frontend). Sin dependencias nuevas.

**Spec:** `docs/superpowers/specs/2026-08-10-capa-informacion-no-tecnica-design.md`

## Global Constraints

- Sin dependencias nuevas en `package.json` ni `pyproject.toml`. Presupuesto: < 500 KB transferidos en carga inicial.
- La lista de lotes con su curva sigue funcionando **sin backend y sin credenciales de EE** después de cada tarea.
- Ningún test toca la red ni necesita credenciales.
- Todo string visible al usuario: **español rioplatense con voseo**. Código, nombres y comentarios en inglés (los textos de plantilla en español son datos, no comentarios).
- Honestidad del método: "probable", nunca certeza de especie. NDVI no distingue soja de maíz.
- Comandos de verificación: `make test`, `make lint` (backend); `npm run lint && npm run build` en `frontend/` (frontend).
- **El directorio hoy NO es un repo git.** Recomendado: correr `git init && git add -A && git commit -m "estado previo"` antes de empezar. Si no hay git, saltear los pasos de Commit.
- `data/series/` está vacío hasta que estén los lotes reales + registro EE: la regeneración real (`make precompute`) queda fuera de este plan; todo se valida con fixtures y fakes.

---

### Task 1: Encuadre — retítulo, ficha del lote y frase fija

**Files:**
- Modify: `frontend/app/page.tsx` (h1 en :112, `tituloLote` en :96-101, h2 en :180, bloque del gráfico en :205)

**Interfaces:**
- Consumes: `LoteProps` de `frontend/lib/types.ts` (ya existe: `localidad`, `provincia`, `superficie_ha`, `cultivo_tipico`, `notas_demo`).
- Produces: nada que consuman otras tareas.

- [ ] **Step 1: Retitular el header**

En `page.tsx`, reemplazar `<h1 className="text-xl font-bold">Monitor NDVI de Lotes</h1>` por:

```tsx
<header>
  <h1 className="text-xl font-bold">¿Cómo vino tu lote?</h1>
  <p className="text-xs text-neutral-500">Monitor NDVI · Sentinel-2, campaña por campaña</p>
</header>
```

- [ ] **Step 2: Derivar `loteProps` y reusarlo en `tituloLote`**

Reemplazar el cálculo actual de `tituloLote` (líneas 96-101) por:

```tsx
const loteProps =
  serie && serie.lote_id !== null
    ? (lotes.find((f) => (f.properties as unknown as LoteProps)?.id === serie.lote_id)
        ?.properties as unknown as LoteProps | undefined)
    : undefined;
const tituloLote = serie
  ? serie.lote_id === null
    ? "Tu lote"
    : (loteProps?.nombre ?? serie.lote_id)
  : null;
```

- [ ] **Step 3: Ficha del lote bajo el título**

Reemplazar `{tituloLote && <h2 className="text-lg font-semibold">{tituloLote}</h2>}` por:

```tsx
{tituloLote && (
  <div>
    <h2 className="text-lg font-semibold">{tituloLote}</h2>
    {loteProps && (
      <p className="text-sm text-neutral-600">
        {loteProps.localidad}, {loteProps.provincia} · {loteProps.superficie_ha} ha ·{" "}
        {loteProps.cultivo_tipico}
      </p>
    )}
    {loteProps?.notas_demo && <p className="text-xs text-neutral-500">{loteProps.notas_demo}</p>}
  </div>
)}
```

- [ ] **Step 4: Frase fija bajo el gráfico**

Reemplazar `{paraGrafico.length > 0 && <SerieChart campanas={paraGrafico} />}` por:

```tsx
{paraGrafico.length > 0 && (
  <>
    <SerieChart campanas={paraGrafico} />
    <p className="text-xs text-neutral-500">
      La línea muestra qué tan verde estuvo el lote visto desde el satélite. Más alto, más
      follaje vivo. Los días nublados se sacan.
    </p>
  </>
)}
```

- [ ] **Step 5: Verificar**

Run: `cd frontend && npm run lint && npm run build`
Expected: ambos limpios. Revisar visualmente en viewport 390px (dev tools) que el header entre en una pantalla de celular.

- [ ] **Step 6: Commit**

```bash
git add frontend/app/page.tsx
git commit -m "feat(front): retítulo en lenguaje llano, ficha del lote y frase explicativa"
```

---

### Task 2: Bandas cualitativas del eje Y en el gráfico

**Files:**
- Modify: `frontend/components/SerieChart.tsx` (agregar hook `drawClear` junto al hook `draw` existente en :75-95)

**Interfaces:**
- Consumes: instancia uPlot existente (`u.bbox`, `u.valToPos`).
- Produces: constante `FRANJAS` local al componente (nadie más la consume).

- [ ] **Step 1: Definir las franjas**

En `SerieChart.tsx`, arriba del componente (junto a `COLORES`):

```ts
// Qualitative NDVI bands (DOMINIO.md): illustrative thresholds, not a classification
const FRANJAS = [
  { desde: 0, hasta: 0.2, fill: "rgba(168,162,158,0.10)", texto: "suelo desnudo" },
  { desde: 0.2, hasta: 0.5, fill: "rgba(132,204,22,0.08)", texto: "cultivo creciendo" },
  { desde: 0.5, hasta: 1, fill: "rgba(21,128,61,0.08)", texto: "pleno vigor" },
] as const;
```

- [ ] **Step 2: Dibujar franjas y etiquetas**

En `hooks`, agregar `drawClear` (corre después de limpiar el canvas y antes de ejes/series — queda de fondo):

```ts
hooks: {
  drawClear: [
    (u) => {
      const ctx = u.ctx;
      ctx.save();
      for (const fr of FRANJAS) {
        const yTop = u.valToPos(fr.hasta, "y", true);
        const yBot = u.valToPos(fr.desde, "y", true);
        ctx.fillStyle = fr.fill;
        ctx.fillRect(u.bbox.left, yTop, u.bbox.width, yBot - yTop);
        ctx.fillStyle = "#78716c";
        ctx.font = "12px system-ui";
        ctx.textAlign = "right";
        ctx.fillText(fr.texto, u.bbox.left + u.bbox.width - 6, yBot - 6);
      }
      ctx.restore();
    },
  ],
  draw: [
    // ... hook de picos existente, sin cambios
  ],
},
```

(El font de 12px en coordenadas de canvas es el mismo patrón que ya usa el hook de picos.)

- [ ] **Step 3: Verificar**

Run: `cd frontend && npm run lint && npm run build`
Expected: limpios. Visual: las franjas se ven detrás de la curva y de la banda de desvío, las tres etiquetas se leen, y en modo comparación no molestan.

- [ ] **Step 4: Commit**

```bash
git add frontend/components/SerieChart.tsx
git commit -m "feat(front): franjas cualitativas de NDVI de fondo en el gráfico"
```

---

### Task 3: `relato.py` — resumen y comparativa por plantillas (TDD)

**Files:**
- Create: `src/monitor/relato.py`
- Test: `tests/test_relato.py`

**Interfaces:**
- Consumes: `Fenologia`, `Pico` de `monitor.schemas`; `campaign_start_year` de `monitor.fenologia`.
- Produces (Task 4 depende de estas firmas exactas):
  - `relato_campana(feno: Fenologia) -> str`
  - `comparativa(actual: Fenologia, campana_actual: str, anterior: Fenologia, campana_anterior: str) -> str | None`
  - `fecha_humana(d: date) -> str`

- [ ] **Step 1: Escribir los tests que fallan**

Crear `tests/test_relato.py`:

```python
from datetime import date

from monitor.relato import comparativa, fecha_humana, relato_campana
from monitor.schemas import Etiqueta, Fenologia, Pico


def pico(fecha: date, ndvi: float, etiqueta: Etiqueta) -> Pico:
    return Pico(fecha=fecha, ndvi=ndvi, prominencia=0.3, etiqueta=etiqueta, observaciones=5)


def test_fecha_humana_decenas():
    assert fecha_humana(date(2022, 10, 5)) == "principios de octubre"
    assert fecha_humana(date(2022, 10, 15)) == "mediados de octubre"
    assert fecha_humana(date(2022, 10, 28)) == "fines de octubre"


def test_relato_sin_picos():
    r = relato_campana(Fenologia(picos=[], doble_cultivo=False))
    assert r == "No se detectó un ciclo de cultivo claro en esta campaña."


def test_relato_un_pico():
    feno = Fenologia(picos=[pico(date(2023, 1, 15), 0.7, "cultivo-primera")], doble_cultivo=False)
    r = relato_campana(feno)
    assert r == "Hubo un cultivo (cultivo de primera), con su mejor momento a mediados de enero."


def test_relato_doble_cultivo():
    feno = Fenologia(
        picos=[
            pico(date(2022, 10, 28), 0.72, "cereal-invierno"),
            pico(date(2023, 3, 8), 0.68, "cultivo-segunda"),
        ],
        doble_cultivo=True,
    )
    r = relato_campana(feno)
    assert "dos cultivos" in r
    assert "fines de octubre" in r
    assert "principios de marzo" in r
    # honestidad del método: especies siempre como "probable"
    assert "probable trigo" in r
    assert "probable soja" in r


def test_relato_dos_picos_sin_doble_cultivo_menciona_el_menor():
    feno = Fenologia(
        picos=[
            pico(date(2022, 10, 10), 0.5, "cereal-invierno"),
            pico(date(2023, 1, 20), 0.7, "cultivo-primera"),
        ],
        doble_cultivo=False,
    )
    r = relato_campana(feno)
    assert r.startswith("Hubo un cultivo (cultivo de primera)")
    assert "otro pico menor a principios de octubre" in r


def test_comparativa_mas_tarde_y_mas_abajo():
    actual = Fenologia(picos=[pico(date(2024, 2, 4), 0.6, "cultivo-primera")], doble_cultivo=False)
    anterior = Fenologia(
        picos=[pico(date(2023, 1, 15), 0.75, "cultivo-primera")], doble_cultivo=False
    )
    r = comparativa(actual, "2023/24", anterior, "2022/23")
    assert r == "El mejor momento llegó 20 días más tarde que en 2022/23, un 20% más abajo."


def test_comparativa_parecida():
    actual = Fenologia(picos=[pico(date(2024, 1, 17), 0.74, "cultivo-primera")], doble_cultivo=False)
    anterior = Fenologia(
        picos=[pico(date(2023, 1, 15), 0.75, "cultivo-primera")], doble_cultivo=False
    )
    r = comparativa(actual, "2023/24", anterior, "2022/23")
    assert r == "El mejor momento llegó en fechas parecidas a 2022/23, a un nivel de verdor parecido."


def test_comparativa_sin_picos_es_none():
    seca = Fenologia(picos=[], doble_cultivo=False)
    con = Fenologia(picos=[pico(date(2023, 1, 15), 0.7, "cultivo-primera")], doble_cultivo=False)
    assert comparativa(con, "2023/24", seca, "2022/23") is None
    assert comparativa(seca, "2023/24", con, "2022/23") is None
```

- [ ] **Step 2: Verificar que fallan**

Run: `uv run pytest tests/test_relato.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'monitor.relato'`

- [ ] **Step 3: Implementar `src/monitor/relato.py`**

```python
"""Plain-language campaign summaries from phenology output.

Template-based on purpose: every sentence is assembled from fixed pieces,
so the wording can never overstate what the heuristic knows (CLAUDE.md:
honestidad del método — species are always "probable", never certain).
Pure module: no network, no Earth Engine, no state.
"""

from datetime import date

from monitor.fenologia import campaign_start_year
from monitor.schemas import Etiqueta, Fenologia, Pico

ETIQUETA_TEXTO: dict[Etiqueta, str] = {
    "cereal-invierno": "probable trigo o cebada",
    "cultivo-primera": "cultivo de primera",
    "cultivo-segunda": "probable soja de segunda o maíz tardío",
}

MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]

SIN_CICLO = "No se detectó un ciclo de cultivo claro en esta campaña."

# Below these deltas the honest reading is "same as last campaign", not a number
DIAS_PARECIDOS = 5
PCT_PARECIDO = 5


def fecha_humana(d: date) -> str:
    if d.day <= 10:
        decena = "principios"
    elif d.day <= 20:
        decena = "mediados"
    else:
        decena = "fines"
    return f"{decena} de {MESES[d.month - 1]}"


def _pico_principal(feno: Fenologia) -> Pico | None:
    return max(feno.picos, key=lambda p: p.ndvi, default=None)


def relato_campana(feno: Fenologia) -> str:
    if not feno.picos:
        return SIN_CICLO
    if feno.doble_cultivo:
        invierno = next(p for p in feno.picos if p.etiqueta == "cereal-invierno")
        verano = next(p for p in feno.picos if p.etiqueta == "cultivo-segunda")
        return (
            f"Hubo dos cultivos: uno de invierno ({ETIQUETA_TEXTO[invierno.etiqueta]}) "
            f"con su mejor momento a {fecha_humana(invierno.fecha)}, y uno de verano "
            f"({ETIQUETA_TEXTO[verano.etiqueta]}) que picó a {fecha_humana(verano.fecha)}."
        )
    principal = _pico_principal(feno)
    assert principal is not None  # guarded by the empty-picos early return
    frase = (
        f"Hubo un cultivo ({ETIQUETA_TEXTO[principal.etiqueta]}), "
        f"con su mejor momento a {fecha_humana(principal.fecha)}."
    )
    otros = [p for p in feno.picos if p is not principal]
    if otros:
        frase += f" También se marcó otro pico menor a {fecha_humana(otros[0].fecha)}."
    return frase


def _dia_de_campana(d: date, campana: str) -> int:
    return (d - date(campaign_start_year(campana), 7, 1)).days


def comparativa(
    actual: Fenologia, campana_actual: str, anterior: Fenologia, campana_anterior: str
) -> str | None:
    pa = _pico_principal(actual)
    pb = _pico_principal(anterior)
    if pa is None or pb is None:
        return None
    dias = _dia_de_campana(pa.fecha, campana_actual) - _dia_de_campana(pb.fecha, campana_anterior)
    pct = round((pa.ndvi - pb.ndvi) / pb.ndvi * 100)
    if abs(dias) <= DIAS_PARECIDOS:
        cuando = f"en fechas parecidas a {campana_anterior}"
    elif dias > 0:
        cuando = f"{dias} días más tarde que en {campana_anterior}"
    else:
        cuando = f"{-dias} días más temprano que en {campana_anterior}"
    if abs(pct) <= PCT_PARECIDO:
        nivel = "a un nivel de verdor parecido"
    elif pct > 0:
        nivel = f"un {pct}% más arriba"
    else:
        nivel = f"un {-pct}% más abajo"
    return f"El mejor momento llegó {cuando}, {nivel}."
```

- [ ] **Step 4: Verificar que pasan**

Run: `uv run pytest tests/test_relato.py -v`
Expected: PASS (8 tests)

- [ ] **Step 5: Lint y suite completa**

Run: `make lint && make test`
Expected: limpios; ningún test existente roto.

- [ ] **Step 6: Commit**

```bash
git add src/monitor/relato.py tests/test_relato.py
git commit -m "feat: relato en lenguaje llano por campaña, plantillas puras con tests"
```

---

### Task 4: Esquema 2 — relato en la API viva, el precómputo y `DATOS.md`

**Files:**
- Modify: `src/monitor/schemas.py` (`CampanaSerie`, `SerieResponse`)
- Modify: `src/monitor/main.py` (`post_serie`, :98-107)
- Modify: `scripts/precompute.py` (`run`, :35-57)
- Modify: `docs/DATOS.md` (bloque de ejemplo con `"esquema": 1`, :40)
- Test: `tests/test_api_serie_viva.py`, `tests/test_precompute.py`

**Interfaces:**
- Consumes: `relato_campana(feno) -> str` y `comparativa(actual, campana_actual, anterior, campana_anterior) -> str | None` de Task 3.
- Produces: `CampanaSerie` con `relato: str | None = None` y `comparativa: str | None = None`; `SerieResponse.esquema = 2`. Task 5 lee estos campos del JSON.

- [ ] **Step 1: Tests que fallan**

En `tests/test_api_serie_viva.py`, agregar:

```python
def test_serie_viva_incluye_relato(client):
    r = client.post("/serie", json={"geometria": POLY, "campanas": ["2022/23"]})
    body = r.json()
    assert body["esquema"] == 2
    # fake_serie da un solo punto: sin picos, pero el relato existe igual
    assert body["campanas"][0]["relato"] == "No se detectó un ciclo de cultivo claro en esta campaña."
    assert body["campanas"][0]["comparativa"] is None  # primera campaña pedida
```

En `tests/test_precompute.py`, agregar:

```python
def test_run_incluye_relato(tmp_path):
    shutil.copytree(FIXTURES, tmp_path, dirs_exist_ok=True)
    run(tmp_path, fake_serie, desde="2022/23", hasta_year=2023)
    doc = json.loads(next((tmp_path / "series").glob("*.json")).read_text())
    assert doc["esquema"] == 2
    assert all(isinstance(c["relato"], str) for c in doc["campanas"])
    assert doc["campanas"][0]["comparativa"] is None  # la primera no tiene contra qué
```

- [ ] **Step 2: Verificar que fallan**

Run: `uv run pytest tests/test_api_serie_viva.py::test_serie_viva_incluye_relato tests/test_precompute.py::test_run_incluye_relato -v`
Expected: FAIL (`esquema == 1`, `KeyError: 'relato'` o similar)

- [ ] **Step 3: Ampliar `schemas.py`**

```python
class CampanaSerie(BaseModel):
    campana: str
    puntos: list[Punto]
    fenologia: Fenologia
    # Plain-language summaries (relato.py). Optional: esquema-1 files lack them.
    relato: str | None = None
    comparativa: str | None = None
    borde_no_recortado: bool = False
```

Y en `SerieResponse`: `esquema: int = 2`.

- [ ] **Step 4: Cablear `post_serie` en `main.py`**

Import: `from monitor.relato import comparativa as comparativa_texto, relato_campana`
Reemplazar el loop de campañas por:

```python
campanas = []
previa: tuple[str, Fenologia] | None = None
for c in req.campanas:
    puntos_raw, borde = serie_fn(req.geometria, c)
    puntos = [Punto(**p) for p in puntos_raw]
    feno = analyze_campaign([p.fecha for p in puntos], [p.ndvi for p in puntos], c)
    comp = comparativa_texto(feno, c, previa[1], previa[0]) if previa else None
    campanas.append(
        CampanaSerie(
            campana=c,
            puntos=puntos,
            fenologia=feno,
            relato=relato_campana(feno),
            comparativa=comp,
            borde_no_recortado=borde,
        )
    )
    previa = (c, feno)
```

- [ ] **Step 5: Cablear `scripts/precompute.py`**

Import: `from monitor.relato import comparativa as comparativa_texto, relato_campana`
En `run()`, reemplazar el loop interno y el `"esquema": 1` por:

```python
campanas = []
previa = None  # tuple[str, Fenologia] | None: previous campaign feeds the comparison
for campana in campanas_desde(desde, hasta_year):
    puntos_raw, borde = serie_fn(feature["geometry"], campana)
    puntos = [Punto(**p) for p in puntos_raw]
    feno = analyze_campaign([p.fecha for p in puntos], [p.ndvi for p in puntos], campana)
    comp = comparativa_texto(feno, campana, previa[1], previa[0]) if previa else None
    campanas.append(
        {
            "campana": campana,
            "puntos": [p.model_dump(mode="json") for p in puntos],
            "fenologia": feno.model_dump(mode="json"),
            "relato": relato_campana(feno),
            "comparativa": comp,
            "borde_no_recortado": borde,
        }
    )
    previa = (campana, feno)
```

y `"esquema": 2` en el `doc`.

- [ ] **Step 6: Suite completa y arreglar asserts de esquema viejo**

Run: `make test`
Expected: los dos tests nuevos pasan. Si algún test existente asserta `esquema == 1` (buscar con `grep -rn '"esquema"\|esquema' tests/`), actualizar el valor esperado a 2 — es el único cambio permitido en tests existentes.

- [ ] **Step 7: Documentar el contrato en `docs/DATOS.md`**

En el bloque de ejemplo JSON (línea ~40): cambiar `"esquema": 1` por `"esquema": 2` y agregar dentro del objeto de campaña, después de `"fenologia"`:

```json
   "relato": "Hubo dos cultivos: uno de invierno (probable trigo o cebada) con su mejor momento a fines de octubre, y uno de verano (probable soja de segunda o maíz tardío) que picó a principios de marzo.",
   "comparativa": null,
```

Debajo del bloque, junto a la explicación existente de `esquema`, agregar un párrafo:

> `relato` y `comparativa` (esquema 2) son resúmenes en lenguaje llano generados por plantilla
> desde los picos (`src/monitor/relato.py`); `comparativa` compara el pico principal contra la
> campaña anterior y es `null` en la primera campaña o cuando alguna de las dos no tiene picos.
> Los archivos con esquema 1 no traen estos campos y el frontend simplemente no muestra el texto.

- [ ] **Step 8: Lint y commit**

Run: `make lint && make test`

```bash
git add src/monitor/schemas.py src/monitor/main.py scripts/precompute.py docs/DATOS.md tests/
git commit -m "feat: esquema 2 con relato y comparativa en serie viva y precómputo"
```

---

### Task 5: Mostrar relato y comparativa en el frontend

**Files:**
- Modify: `frontend/lib/types.ts` (interface `Campana`)
- Modify: `frontend/app/page.tsx` (bloque doble cultivo, :206-210)

**Interfaces:**
- Consumes: campos `relato` / `comparativa` del JSON (Task 4). Opcionales: series esquema 1 no los traen.
- Produces: nada que consuman otras tareas.

- [ ] **Step 1: Ampliar `Campana` en `types.ts`**

```ts
export interface Campana {
  campana: string; puntos: Punto[]; fenologia: Fenologia;
  relato?: string; comparativa?: string | null;
  borde_no_recortado?: boolean;
}
```

- [ ] **Step 2: Reemplazar la línea de doble cultivo por el relato**

En `page.tsx`, reemplazar el bloque:

```tsx
{seleccionada[0]?.fenologia.doble_cultivo && (
  <p className="text-sm text-green-800">
    Este lote tuvo doble cultivo: la curva marca dos picos en la misma campaña.
  </p>
)}
```

por:

```tsx
{seleccionada[0] && (
  <div className="space-y-1">
    {seleccionada[0].relato ? (
      <p className="text-sm font-medium text-green-900">{seleccionada[0].relato}</p>
    ) : (
      seleccionada[0].fenologia.doble_cultivo && (
        <p className="text-sm text-green-800">
          Este lote tuvo doble cultivo: la curva marca dos picos en la misma campaña.
        </p>
      )
    )}
    {seleccionada[0].comparativa && (
      <p className="text-sm text-neutral-600">{seleccionada[0].comparativa}</p>
    )}
  </div>
)}
```

(El fallback conserva el comportamiento actual para series esquema 1.)

- [ ] **Step 3: Verificar**

Run: `cd frontend && npm run lint && npm run build`
Expected: limpios. Prueba manual: con el backend levantado (`make dev`) y un lote dibujado, el relato aparece; sin backend, la lista de lotes sigue funcionando.

- [ ] **Step 4: Commit**

```bash
git add frontend/lib/types.ts frontend/app/page.tsx
git commit -m "feat(front): relato y comparativa de la campaña bajo el gráfico"
```

---

### Task 6: Selector de campañas con miniaturas

**Files:**
- Modify: `frontend/lib/campanas.ts` (mover `diaDeCampana` acá)
- Modify: `frontend/components/SerieChart.tsx` (importar `diaDeCampana` en vez de definirla)
- Create: `frontend/components/CampanaSelector.tsx`
- Modify: `frontend/app/page.tsx` (reemplazar el `<select>` de campaña, :165-177)

**Interfaces:**
- Consumes: `Campana` de `lib/types` (con `fenologia.doble_cultivo`), constante `FOCUS` (se duplica local: es un string de clases).
- Produces: `diaDeCampana(fecha: string, campana: string): number` exportada desde `lib/campanas.ts` (Task 7 también la usa); `CampanaSelector({ campanas, seleccionada, onSelect })`.

- [ ] **Step 1: Mover `diaDeCampana` a `lib/campanas.ts`**

Agregar en `frontend/lib/campanas.ts`:

```ts
// Day offset inside a campaign (July 1st = 0). Shared by chart and sparklines.
export function diaDeCampana(fecha: string, campana: string): number {
  const start = Date.UTC(parseInt(campana.slice(0, 4)), 6, 1); // July 1st
  return (Date.parse(fecha) - start) / 86_400_000;
}
```

En `SerieChart.tsx`: borrar la definición local (líneas 9-12) y agregar `diaDeCampana` al import existente de `@/lib/campanas`.

- [ ] **Step 2: Verificar que nada se rompió**

Run: `cd frontend && npm run lint && npm run build`
Expected: limpios.

- [ ] **Step 3: Crear `CampanaSelector.tsx`**

```tsx
"use client";

import { diaDeCampana } from "@/lib/campanas";
import type { Campana } from "@/lib/types";

const FOCUS =
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-green-700 focus-visible:ring-offset-2";

function Sparkline({ c }: { c: Campana }) {
  const W = 72;
  const H = 28;
  const pts = c.puntos
    .map((p) => {
      const x = (diaDeCampana(p.fecha, c.campana) / 365) * W;
      const y = H - Math.min(1, Math.max(0, p.ndvi)) * H;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  return (
    <svg width={W} height={H} aria-hidden="true" className="text-green-800">
      <polyline points={pts} fill="none" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}

export default function CampanaSelector({
  campanas,
  seleccionada,
  onSelect,
}: {
  campanas: Campana[];
  seleccionada: string;
  onSelect: (campana: string) => void;
}) {
  return (
    <div role="group" aria-label="Elegí una campaña" className="flex gap-2 overflow-x-auto pb-1">
      {campanas.map((c) => (
        <button
          key={c.campana}
          aria-pressed={c.campana === seleccionada}
          aria-label={`Campaña ${c.campana}${c.fenologia.doble_cultivo ? ", doble cultivo" : ""}`}
          onClick={() => onSelect(c.campana)}
          className={`shrink-0 rounded border px-2 py-1 text-xs ${FOCUS} ${
            c.campana === seleccionada ? "border-green-700 bg-green-50" : "border-neutral-300"
          }`}
        >
          <Sparkline c={c} />
          <span className="flex items-center justify-center gap-1">
            {c.campana}
            {c.fenologia.doble_cultivo && (
              <span className="h-1.5 w-1.5 rounded-full bg-green-700" title="Doble cultivo" />
            )}
          </span>
        </button>
      ))}
    </div>
  );
}
```

- [ ] **Step 4: Reemplazar el `<select>` de campaña en `page.tsx`**

Import normal (no hace falta `dynamic`: es SVG puro): `import CampanaSelector from "@/components/CampanaSelector";`

Borrar el `<select aria-label="Elegí una campaña" …>` (líneas 166-177) del flex de selects, y agregar como fila propia inmediatamente después de ese `<div className="flex flex-wrap gap-2">`:

```tsx
{serie && serie.campanas.length > 1 && (
  <CampanaSelector
    campanas={serie.campanas}
    seleccionada={campana}
    onSelect={(c) => {
      setCompararCon(null);
      setCampana(c);
    }}
  />
)}
```

(Con una sola campaña —lote dibujado— no se muestra selector, igual que la spec. El `<select>` de "campaña a comparar" del modo comparación queda como está.)

- [ ] **Step 5: Verificar**

Run: `cd frontend && npm run lint && npm run build`
Expected: limpios. Visual en 390px: la fila scrollea horizontal, el botón activo se distingue, el punto verde aparece solo en campañas con doble cultivo.

- [ ] **Step 6: Commit**

```bash
git add frontend/lib/campanas.ts frontend/components/SerieChart.tsx frontend/components/CampanaSelector.tsx frontend/app/page.tsx
git commit -m "feat(front): selector de campañas con miniaturas sparkline"
```

---

### Task 7: Banda de rango histórico del lote en el gráfico

**Files:**
- Modify: `frontend/components/SerieChart.tsx` (nueva prop `historico`, envolvente y dibujo)
- Modify: `frontend/app/page.tsx` (pasar `historico` a `<SerieChart>`)

**Interfaces:**
- Consumes: `diaDeCampana` de `lib/campanas.ts` (Task 6).
- Produces: prop nueva `historico?: Campana[]` en `SerieChart` (default `[]`).

- [ ] **Step 1: Envolvente mín–máx en `SerieChart.tsx`**

Agregar arriba del componente:

```ts
function interp(x: number, xs: number[], ys: number[]): number | null {
  if (xs.length === 0 || x < xs[0] || x > xs[xs.length - 1]) return null;
  for (let i = 1; i < xs.length; i++) {
    if (x <= xs[i]) {
      const t = (x - xs[i - 1]) / (xs[i] - xs[i - 1] || 1);
      return ys[i - 1] + t * (ys[i] - ys[i - 1]);
    }
  }
  return null;
}

// Min–max range of the lote's other campaigns, on a 10-day grid aligned by
// campaign day. NaN where fewer than 2 campaigns have data (gap in the band).
function envolvente(historico: Campana[]): { xs: number[]; min: number[]; max: number[] } | null {
  if (historico.length < 2) return null;
  const xs = Array.from({ length: 37 }, (_, i) => i * 10);
  const porCampana = historico.map((c) => {
    const dx = c.puntos.map((p) => diaDeCampana(p.fecha, c.campana));
    const dy = c.puntos.map((p) => p.ndvi);
    return xs.map((x) => interp(x, dx, dy));
  });
  const min: number[] = [];
  const max: number[] = [];
  xs.forEach((_, i) => {
    const vals = porCampana.map((s) => s[i]).filter((v): v is number => v !== null);
    if (vals.length >= 2) {
      min.push(Math.min(...vals));
      max.push(Math.max(...vals));
    } else {
      min.push(NaN);
      max.push(NaN);
    }
  });
  return { xs, min, max };
}
```

- [ ] **Step 2: Prop nueva y dibujo de la banda**

Firma del componente:

```tsx
export default function SerieChart({
  campanas,
  historico = [],
}: {
  campanas: Campana[];
  historico?: Campana[];
}) {
```

Dentro del `useEffect` (que ahora depende de `[campanas, historico]`), calcular `const env = envolvente(historico);` y agregar un segundo hook en el array `drawClear`, después del de franjas (así la banda queda encima de las franjas y debajo de las series):

```ts
(u) => {
  if (!env) return;
  const ctx = u.ctx;
  ctx.save();
  ctx.beginPath();
  ctx.rect(u.bbox.left, u.bbox.top, u.bbox.width, u.bbox.height);
  ctx.clip();
  ctx.fillStyle = "rgba(120,113,108,0.18)";
  let i = 0;
  while (i < env.xs.length) {
    while (i < env.xs.length && Number.isNaN(env.min[i])) i++;
    const start = i;
    while (i < env.xs.length && !Number.isNaN(env.min[i])) i++;
    if (i - start >= 2) {
      ctx.beginPath();
      for (let j = start; j < i; j++) {
        const px = u.valToPos(env.xs[j], "x", true);
        const py = u.valToPos(env.max[j], "y", true);
        if (j === start) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      }
      for (let j = i - 1; j >= start; j--) {
        ctx.lineTo(u.valToPos(env.xs[j], "x", true), u.valToPos(env.min[j], "y", true));
      }
      ctx.closePath();
      ctx.fill();
    }
  }
  ctx.restore();
},
```

Y el return del componente pasa a incluir la leyenda:

```tsx
return (
  <div className="space-y-1">
    <div ref={ref} className="w-full" role="img" aria-label="Curva de verde del lote por campaña" />
    {historico.length >= 2 && (
      <p className="text-xs text-neutral-500">
        La banda gris es el rango de las otras campañas de este lote.
      </p>
    )}
  </div>
);
```

- [ ] **Step 3: Pasar `historico` desde `page.tsx`**

En el bloque del gráfico (Task 1 lo dejó como fragmento), cambiar la llamada por:

```tsx
<SerieChart
  campanas={paraGrafico}
  historico={
    !compararCon && serie && serie.lote_id !== null && serie.campanas.length >= 3
      ? serie.campanas.filter((c) => c.campana !== campana)
      : []
  }
/>
```

(Se oculta en modo comparación y para el lote dibujado; requiere ≥3 campañas totales, como la spec.)

- [ ] **Step 4: Verificar**

Run: `cd frontend && npm run lint && npm run build`
Expected: limpios. Visual: banda gris detrás de la curva, desaparece al comparar, leyenda presente solo cuando hay banda.

- [ ] **Step 5: Commit**

```bash
git add frontend/components/SerieChart.tsx frontend/app/page.tsx
git commit -m "feat(front): banda de rango histórico del lote detrás de la curva"
```

---

### Task 8: Verificación integral (definición de "hecho")

**Files:**
- Ninguno nuevo — solo verificación.

- [ ] **Step 1: Backend completo**

Run: `make test && make lint`
Expected: todo verde, cero credenciales requeridas.

- [ ] **Step 2: Frontend completo**

Run: `cd frontend && npm run lint && npm run build`
Expected: limpios; revisar en la salida del build que el peso de la página principal no haya crecido de forma notoria (el presupuesto es < 500 KB transferidos; estas tareas no agregan dependencias, solo código propio).

- [ ] **Step 3: La red de seguridad sigue en pie**

Con el backend **apagado** y sin `.env` de EE: `cd frontend && npm run dev`, abrir la app y verificar que la lista de lotes carga con su curva, franjas, relato (si las series son esquema 2) y selector de miniaturas. Nota: mientras `data/series/` siga vacío (pendiente lotes reales + registro EE), esta prueba se hace apuntando los fetch de `lib/api.ts` a una copia de `tests/fixtures/data/series/` en `frontend/public/data/` — no commitear esa copia.

- [ ] **Step 4: Viewport y registro**

En dev tools: viewport 390px + throttling Slow 4G. Verificar que todos los textos nuevos estén en rioplatense con voseo y usen el vocabulario de `docs/DOMINIO.md → Cómo hablar de esto` (nada de "seleccione", nada de especies sin "probable").

- [ ] **Step 5: Pendiente encadenado (no bloquea el plan)**

Cuando estén los lotes reales y el registro de EE: correr `make precompute`, revisar el diff de `data/series/` (los campos `relato` deben leerse naturales) y redeployar. Queda anotado también en `MEMORY.md` del proyecto.
