# Spec — Monitor NDVI de Lotes

Documento de construcción. Las decisiones técnicas, su porqué, y el cronograma hasta el evento.
Lo que va de cara al visitante está en el [README](../README.md); el vocabulario del dominio
—campaña, doble cultivo, las zonas, qué puede y qué no puede el NDVI— está en
[DOMINIO.md](DOMINIO.md) y no se repite acá.

**Fecha límite:** AgTech Week Río Cuarto, 12-13 de agosto de 2026.

---

## 1. Objetivo y criterio de éxito

El criterio no es técnico, es de stand:

> Un productor del sur de Córdoba toca la pantalla, encuentra una zona que reconoce, y entiende
> qué le está diciendo la curva **en menos de 30 segundos, sin que nadie se la explique**.

Corolarios que mandan sobre todas las decisiones que siguen:

- Si la primera pantalla tarda más de 2 segundos, el criterio ya falló. De ahí viene el precomputado.
- Si hay que explicar qué es NDVI antes de que se entienda algo, la interfaz está mal.
  El eje se rotula "verde del lote", no "NDVI", y el término técnico aparece en segundo plano.
- Si la app se cae porque el predio tiene mala señal, el criterio falló por una razón evitable.

## 2. Contrato de la API

Todas las respuestas en JSON. Fechas ISO-8601. NDVI redondeado a 3 decimales.

**Qué sostiene la demo y qué no.** El frontend en Vercel trae los lotes de referencia y sus series
empaquetados en el build (ver §6): en el camino feliz del stand **no llama a esta API**. La API
existe para el dibujo en vivo (`POST /serie`, `POST /fenologia`), los tiles, y como interfaz
pública del proyecto. CORS restringido al dominio del frontend.

### `GET /lotes`

FeatureCollection GeoJSON de los lotes de referencia. Cada feature trae
`id`, `nombre`, `localidad`, `provincia`, `superficie_ha`.

### `GET /lotes/{id}/serie?campanas=2022/23,2023/24`

Serie precomputada. **Se lee de `data/series/{id}.json`, no toca Earth Engine.**
El frontend no lo usa en el camino feliz —tiene el mismo archivo empaquetado en el build—,
pero es la versión con contrato de ese dato para cualquier otro consumidor.

```json
{
  "lote_id": "rio-cuarto-01",
  "campanas": [
    {
      "campana": "2022/23",
      "puntos": [
        { "fecha": "2022-07-04", "ndvi": 0.213, "sd": 0.041, "pixeles": 1284 }
      ],
      "fenologia": { "...": "ver §4" }
    }
  ]
}
```

### `POST /serie`

Geometría dibujada por el usuario. Calcula en vivo.

```json
{ "geometria": { "type": "Polygon", "coordinates": [[...]] },
  "campanas": ["2023/24"] }
```

Validaciones antes de tocar Earth Engine, porque cada llamada cuesta tiempo:
polígono cerrado y simple, superficie entre 1 y 2000 ha, y centroide dentro de Argentina.
Fuera de rango devuelve 422 con un mensaje en español que la interfaz muestra tal cual.

### `POST /fenologia`

Recibe una serie y devuelve picos y etiquetas. Separado de `/serie` a propósito: es lógica
determinista sobre números, sin Earth Engine, y así se testea sin red.

### `GET /tiles/ndvi?campana=2023/24&fecha=2024-01-15`

Devuelve la plantilla de URL de tiles que produce `getMapId`, para pintar el NDVI como capa
sobre el mapa. Se cachea: el `mapid` de Earth Engine dura lo suficiente para una jornada de stand.

## 3. Pipeline NDVI

Orden exacto, en `src/monitor/ndvi.py`:

1. **Filtrar** `COPERNICUS/S2_SR_HARMONIZED` por geometría y por el rango de la campaña
   (1 de julio a 30 de junio).
2. **Encoger el polígono 20 m hacia adentro** (`buffer(-20)`) antes de reducir.
   Los bordes de lote mezclan alambrado, camino y banquina; con píxeles de 10 m eso ensucia
   la media de un lote chico. Si el buffer negativo deja el polígono vacío, se usa el original
   y se marca la serie con `borde_no_recortado: true`.
3. **Enmascarar nubes** con `GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED`, banda `cs`, umbral 0.60.
   Se usa `cs` y no `cs_cdf`: `cs` puntúa la imagen contra una referencia clara teórica, que es lo
   que se quiere acá; `cs_cdf` compara contra la distribución histórica del lugar y en una zona con
   estación seca marcada eso introduce un sesgo estacional en una serie que justamente mide estaciones.
4. **Calcular NDVI** con `normalizedDifference(['B8', 'B4'])`.
5. **Reducir sobre el polígono** con `mean` combinado con `stdDev` y `count`.
   - **Media y no mediana:** la media integra toda la biomasa del lote, incluidos los manchones
     malos, que es exactamente lo que un productor quiere ver. La mediana los esconde.
   - El `stdDev` se guarda y se grafica como banda: la heterogeneidad dentro del lote es en sí misma
     información, y da pie a la conversación sobre ambientes.
   - El `count` es el control de calidad: **si quedan menos del 60% de los píxeles esperados
     después del enmascarado, la fecha se descarta**. Sin este filtro, una imagen medio nublada
     mete un bajón falso en la curva y la anotación de doble cultivo detecta picos que no existen.
6. **Ordenar por fecha** y devolver la serie.

Sobre lotes muy chicos: con píxeles de 10 m, una hectárea son ~100 píxeles, suficiente.
El límite inferior de 1 ha del validador viene de ahí, no de un capricho.

## 4. Detección de doble cultivo

En `src/monitor/fenologia.py`. **Es una heurística sobre la forma de la curva, no un clasificador.**
Esa distinción se declara en el código, en la API y en la interfaz.

1. **Interpolar** la serie a una grilla regular de 10 días. Sentinel-2 pasa cada 5 días pero las
   nubes abren huecos de semanas; sin grilla regular la detección de picos es inestable.
2. **Suavizar** con Savitzky-Golay (ventana 5, polinomio 2), precedido de una mediana móvil de 3
   para matar valores sueltos que sobrevivieron al enmascarado.
3. **Detectar picos** con `scipy.signal.find_peaks`, tres condiciones simultáneas:
   - prominencia ≥ 0.15 NDVI
   - separación mínima de 60 días entre picos
   - NDVI del pico ≥ 0.45 — por debajo de eso es rastrojo o suelo desnudo, no un cultivo
4. **Etiquetar por ventana dentro de la campaña:**

   | Ventana del pico | Etiqueta |
   |---|---|
   | 1 sep – 15 nov | Cereal de invierno (trigo o cebada) |
   | 15 dic – 15 feb | Cultivo de primera (soja de primera o maíz temprano) |
   | 15 feb – 15 abr | Cultivo de segunda o maíz tardío |

5. **Declarar doble cultivo** cuando en la misma campaña hay un pico invernal *y* un pico estival
   tardío. Ese es el patrón trigo / soja de segunda.
6. **Reportar confianza,** no certeza. Cada pico viaja con su prominencia y con la cantidad de
   observaciones limpias que lo respaldan. La interfaz escribe "probable trigo", nunca "trigo".

### Limitaciones, dichas en voz alta

- **NDVI solo no distingue soja de maíz.** Las ventanas de arriba separan ciclos, no especies.
  Distinguir especies es clasificación supervisada, y es el Nivel 3 del portfolio.
- **Los umbrales están calibrados a ojo** sobre un puñado de lotes, no validados contra verdad
  de campo. La validación correcta sería contra el Mapa Nacional de Cultivos del INTA, y también
  es trabajo del Nivel 3.
- **El sur de Córdoba tiene menos doble cultivo que zona núcleo.** En un lote de Río Cuarto el
  resultado esperado y normal es un solo pico. La app no debe presentar eso como una carencia.

Esta sección no es un descargo: es lo que se muestra cuando alguien de INTA pregunta cómo está
hecho. Saber exactamente dónde falla el método propio es la mitad de la demostración.

## 5. Precomputado y caché

`scripts/precompute.py` recorre `data/lotes.geojson`, corre el pipeline completo para todas las
campañas desde 2017/18, y escribe un JSON por lote en `data/series/`.

**El resultado se versiona en git.** Es deliberado:

- La demo del stand arranca sin red y sin credenciales de Earth Engine.
- El resultado es reproducible y auditable: se puede ver en el diff si una serie cambió.
- Son datos derivados, chicos (unos pocos KB por lote), y estables — no hay razón para recalcularlos.

Se regenera solo cuando cambian los lotes o el pipeline, con `make precompute`.

El build del frontend copia `data/lotes.geojson` y `data/series/` a `frontend/public/data/`
(script `prebuild` en el `package.json`). Los archivos del repo siguen siendo la única fuente
de verdad; la copia es un artefacto de build y no se versiona.

Para las series calculadas en vivo hay un caché en memoria con clave en el hash de la geometría más
el rango de campañas. En una jornada de stand el mismo lote se pide varias veces.

## 6. Frontend

**Next.js (App Router) + TypeScript + Tailwind CSS, deployado en Vercel** como proyecto aparte
del backend. La app vive en `frontend/` y habla con la API de Cloud Run vía `NEXT_PUBLIC_API_URL`,
con CORS restringido a su dominio.

**Los datos de referencia viajan en el build.** Un script `prebuild` copia `data/lotes.geojson` y
`data/series/` a `frontend/public/data/`; la lista de lotes y sus curvas se sirven estáticas desde
el CDN de Vercel. Es la traducción de la prioridad #1 a esta arquitectura: con Cloud Run o Earth
Engine caídos, la demo de referencia funciona completa y solo se pierde el dibujo en vivo.

El presupuesto de peso es el que manda: **< 500 KB transferidos en la carga inicial**,
LCP < 2.5 s con throttling Slow 4G.

| Pieza | Peso aproximado (gz) |
|---|---|
| Next.js + React (runtime App Router) | ~110 KB |
| Leaflet 1.9 | ~42 KB, componente cliente con `dynamic import` (`ssr: false`) |
| uPlot | ~14 KB, ídem |
| Tailwind purgado + app propia | < 30 KB |
| Herramienta de dibujo | ~30 KB, **cargada bajo demanda** al tocar "dibujar mi lote" |

Reglas que defienden el presupuesto: nada de librerías de componentes (MUI, Ant, shadcn completo),
íconos sueltos como SVG inline y no paquetes enteros, y todo lo que dependa de `window` (mapa,
gráfico, dibujo) entra por `dynamic import` para que el HTML inicial salga liviano y renderice
antes de hidratar.

El basemap es imagen satelital, no mapa de calles: un productor reconoce su campo por la forma de
los lotes y la traza de los caminos, no por los nombres. Atribución visible, como corresponde.

Elementos de la pantalla, en orden de aparición:

1. Mapa centrado en Río Cuarto, con los lotes de referencia dibujados encima
2. Selector de lote y selector de campaña
3. Gráfico de la serie con banda de desvío y los picos anotados
4. Botón "dibujar mi lote", que carga la herramienta de dibujo la primera vez que se toca
5. Botón "comparar campañas", que superpone una segunda serie en el mismo gráfico

La comparación va superpuesta y no en dos paneles: en un celular, dos gráficos lado a lado no se
comparan, se miran de a uno.

## 7. Autenticación de Earth Engine

Service account con la API de Earth Engine habilitada y el service account registrado en el proyecto
de Earth Engine. `ee.ServiceAccountCredentials` inicializado una sola vez al arrancar la app,
en `ee_client.py`.

`.env.example` declara `GEE_SERVICE_ACCOUNT`, `GEE_KEY_PATH` y `GEE_PROJECT`. **La key JSON nunca
entra al repo**: está en `.gitignore`, y en Cloud Run se monta como secreto. Si por error llegara a
commitearse, la respuesta correcta es rotar la key, no borrar el commit.

## 8. Cronograma al 12 de agosto

Nueve días, compartidos con el pulido de WeedAPI y la web del portfolio. El cronograma asume
medias jornadas para este proyecto, no jornadas completas.

| Día | Trabajo | Criterio de terminado |
|---|---|---|
| Lun 3 | GCP, service account, esqueleto FastAPI | Un notebook devuelve un NDVI real de un punto de Río Cuarto |
| Mar 4 | `ndvi.py` completo + `lotes.geojson` con 8-10 lotes dibujados a mano | La serie de un lote sale por consola y tiene sentido |
| Mié 5 | `precompute.py` + `data/series/` versionado | Todos los lotes precomputados desde 2017/18 |
| Jue 6 | `fenologia.py` | En un lote de Pergamino con doble cultivo detecta los dos picos y los etiqueta bien |
| Vie 7 | Frontend v1 en Next.js: mapa, lista, gráfico leyendo los JSON empaquetados, deploy temprano a Vercel | **Punto de corte 1** |
| Sáb 8 | `POST /serie` en vivo + dibujo de polígono | Un polígono dibujado devuelve su curva |
| Dom 9 | Comparación de campañas | 22/23 contra 23/24 superpuestas |
| Lun 10 | Deploy de la API a Cloud Run, `NEXT_PUBLIC_API_URL` de producción en Vercel + link desde el portfolio | **Punto de corte 2** |
| Mar 11 | Prueba en celular real con 4G, ensayo del guion, congelamiento | Sin features nuevas |
| Mié 12 | Evento | — |

### Reglas de corte

- **Punto de corte 1, viernes 7 al cierre:** si la lista precomputada con su gráfico no funciona,
  se cancelan el dibujo en vivo y la comparación de campañas, y el fin de semana se dedica
  íntegramente a pulir lo que hay. Un proyecto simple y sólido gana a uno ambicioso y roto.
- **Punto de corte 2, lunes 10 al cierre:** lo que no esté desplegado y probado desde un celular
  ese día, no va al evento. El martes es solo para ensayar.
- **Orden de sacrificio,** si hay que recortar: primero la comparación de campañas, después el
  dibujo en vivo. La lista precomputada y la anotación de doble cultivo son el piso irrenunciable:
  sin ellas este proyecto no tiene nada que mostrar.

## 9. Guion del stand

Tres recorridos, treinta segundos cada uno. La app es la misma; lo que cambia es por dónde se entra.

**Con un productor.** Se abre en un lote cerca de donde es. "Esta es la campaña pasada de este lote.
Este pico es el cultivo entrando en llenado; esta caída es la cosecha." Se cambia a la campaña 22/23.
"Y así se vio la sequía." En Córdoba la 22/23 fue durísima y no hace falta explicar nada más: la
curva aplastada habla sola. Si el productor pide ver su propio campo, se dibuja ahí mismo — ese es
el momento en que la demo deja de ser una demo.

**Con alguien técnico.** Se entra por el método: Sentinel-2 a 10 m, enmascarado con Cloud Score+,
reducción sobre el lote con la media y el desvío, control de calidad por cantidad de píxeles válidos.
La detección de doble cultivo se presenta como lo que es, una heurística sobre picos, con sus
umbrales sobre la mesa. Se cierra con la arquitectura: precomputado versionado y empaquetado en el
build de Next.js para que la demo no dependa de la red, FastAPI en Cloud Run solo para el cálculo
en vivo, frontend en Vercel.

**Con alguien de INTA o de la academia.** Se entra por las limitaciones, que es donde está la
conversación interesante: NDVI no separa especies, los umbrales no están validados contra verdad de
campo, y la validación natural es contra el Mapa Nacional de Cultivos. De ahí se pasa al Nivel 3
del portfolio, que es exactamente ese trabajo.

En los tres casos se cierra igual: el QR, el código abierto, y un mail.
