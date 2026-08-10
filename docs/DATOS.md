# Datos — contrato de archivos, registro de lotes y fuentes

Qué hay en `data/`, con qué forma, de dónde viene y bajo qué condiciones se puede mostrar.

El vocabulario del dominio está en [`DOMINIO.md`](DOMINIO.md); cómo se calcula, en
[`SPEC.md`](SPEC.md). Acá va la procedencia y el contrato.

---

## 1. El contrato de los archivos

`precompute.py` escribe estos archivos y la API los lee. Es una interfaz entre dos módulos que se
escriben en días distintos: si no está declarada, se rompe sola.

### `data/lotes.geojson`

FeatureCollection en **EPSG:4326** (coordenadas geográficas WGS84, como manda la especificación
GeoJSON). Un feature por lote, geometría `Polygon`.

| Propiedad | Tipo | Qué es |
|---|---|---|
| `id` | string | Slug estable, en minúsculas y con guiones. Es el nombre del archivo de serie. **Nunca cambia**: es la clave de todo. |
| `nombre` | string | Cómo se muestra en el selector |
| `localidad` | string | Río Cuarto, Las Higueras, Pergamino… |
| `provincia` | string | Córdoba, Buenos Aires, Santa Fe |
| `region` | enum | `sur-cordoba` \| `zona-nucleo` |
| `superficie_ha` | number | Calculada, no cargada a mano |
| `cultivo_tipico` | string | Para el copy del selector, no para el algoritmo |
| `notas_demo` | string | Qué mostrar de este lote en el stand. Ver §2. |

### `data/series/{id}.json`

**El archivo es literalmente la respuesta de `GET /lotes/{id}/serie`.** Servirlo es leer el archivo
y devolverlo; no hay transformación en el medio. El mismo archivo, sin tocar, se copia al build del
frontend (`frontend/public/data/series/`) y el gráfico lo lee de ahí. Esa propiedad es lo que hace
que la demo funcione sin Earth Engine, sin credenciales y sin backend.

```json
{
  "esquema": 2,
  "lote_id": "rio-cuarto-01",
  "generado_en": "2026-08-05T14:32:00Z",
  "pipeline": {
    "coleccion": "COPERNICUS/S2_SR_HARMONIZED",
    "mascara": "GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED",
    "cs_umbral": 0.60,
    "buffer_m": -20,
    "fraccion_minima_pixeles": 0.60
  },
  "campanas": [
    {
      "campana": "2022/23",
      "puntos": [{ "fecha": "2022-07-04", "ndvi": 0.213, "sd": 0.041, "pixeles": 1284 }],
      "fenologia": { "picos": [], "doble_cultivo": false },
      "relato": "Hubo dos cultivos: uno de invierno (probable trigo o cebada) con su mejor momento a fines de octubre, y uno de verano (probable soja de segunda o maíz tardío) que picó a principios de marzo.",
      "comparativa": null
    }
  ]
}
```

### Por qué el bloque `pipeline` no es opcional

Es el punto más fácil de saltear y el que más caro sale.

El día que toques un umbral y corras `make precompute`, el diff de git te va a mostrar cientos de
números distintos. Sin el bloque `pipeline` grabado en el archivo, **no hay forma de saber si
cambiaron porque cambiaste un parámetro o porque cambió el dato de origen** — y Earth Engine
reprocesa colecciones cada tanto, así que las dos cosas pasan de verdad. Con el bloque, el diff
arranca mostrando qué parámetro se movió y el resto se explica solo.

El campo `esquema` cumple la misma función a nivel de forma: si algún día cambia la estructura,
la API puede rechazar archivos viejos en vez de servir datos mal interpretados.

`relato` y `comparativa` (esquema 2) son resúmenes en lenguaje llano generados por plantilla
desde los picos (`src/monitor/relato.py`); `comparativa` compara el pico principal contra la
campaña anterior y es `null` en la primera campaña o cuando alguna de las dos no tiene picos.
Los archivos con esquema 1 no traen estos campos y el frontend simplemente no muestra el texto.

---

## 2. Registro de lotes

Nueve lotes, elegidos cada uno por lo que demuestra. **Las geometrías las dibuja Mateo sobre imagen
satelital** — unas coordenadas plausibles inventadas caen en el campo de otro o arriba de una ruta.

| `id` | Localidad | Qué demuestra | Geometría |
|---|---|---|---|
| `rio-cuarto-01` | Río Cuarto, Cba | Maíz tardío, campaña normal. **El lote de apertura de la demo.** | ⬜ pendiente |
| `rio-cuarto-02` | Río Cuarto, Cba | Soja de primera, ciclo limpio de un solo pico | ⬜ pendiente |
| `rio-cuarto-03` | Río Cuarto, Cba | Golpeado por la sequía 22/23 — el lote de la comparación de campañas | ⬜ pendiente |
| `las-higueras-01` | Las Higueras, Cba | **Maní.** El que marca la diferencia frente a un productor de la zona | ⬜ pendiente |
| `gral-cabrera-01` | General Cabrera, Cba | Maní, en la zona por excelencia del cultivo | ⬜ pendiente |
| `sampacho-01` | Sampacho, Cba | Ambientes marcados: desvío alto dentro del lote, para hablar de heterogeneidad | ⬜ pendiente |
| `pergamino-01` | Pergamino, BA | **Doble cultivo trigo / soja de segunda nítido.** El caso didáctico del proyecto | ⬜ pendiente |
| `junin-01` | Junín, BA | Doble cultivo, segundo ejemplo para mostrar que no fue casualidad | ⬜ pendiente |
| `venado-tuerto-01` | Venado Tuerto, SF | Soja de primera en zona núcleo, para contrastar con la misma soja en Córdoba | ⬜ pendiente |

Criterios al dibujarlos: entre 20 y 150 ha, bordes rectos y claros, sin construcciones ni montes
adentro, y lejos de cursos de agua. Un lote con un tajo de monte adentro ensucia la media y
convierte la explicación de la curva en una disculpa.

---

## 3. Fuentes, licencias y atribución

| Fuente | Qué aporta | Condiciones |
|---|---|---|
| **Sentinel-2 L2A** (`COPERNICUS/S2_SR_HARMONIZED`) | Reflectancia para el NDVI | Programa Copernicus de la Unión Europea. Datos abiertos, sujetos a los *Copernicus Sentinel Data Terms and Conditions*. **Atribución obligatoria.** |
| **Cloud Score+** (`GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED`) | Enmascarado de nubes y sombras | Producido por Google sobre datos Sentinel-2, y por lo tanto también alcanzado por los términos de Copernicus |
| **Basemap satelital** | Fondo del mapa, para que el productor reconozca su campo | Términos del proveedor, con **atribución visible en el mapa**. Verificar las condiciones del proveedor elegido antes de publicar. |

### La atribución que va en la interfaz

Copernicus pide la fórmula estándar. En el pie del mapa, visible, no escondida en un modal:

> Contiene datos Copernicus Sentinel modificados (2017-2026)

### La cita de Cloud Score+

Vale tenerla a mano: es el tipo de referencia que cambia el tono de una conversación con alguien
de INTA o de la academia.

> Pasquarella, V. J., Brown, C. F., Czerwinski, W., & Rucklidge, W. J. (2023).
> *Comprehensive Quality Assessment of Optical Satellite Imagery Using Weakly Supervised Video Learning.*
> Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR).

---

## 4. Cuotas y condiciones de Earth Engine

Dos cosas para tener presentes, ninguna bloqueante hoy:

**Cuota de cómputo.** Desde el **27 de abril de 2026**, los proyectos no comerciales de Earth Engine
tienen una **cuota mensual de EECU** (unidades de cómputo), repartida en tres niveles según el uso.
No es infinito como antes.

Esto refuerza la decisión de precomputar y no un poco: cada `POST /serie` de un lote dibujado en
vivo consume cuota, mientras que la lista de referencia no consume nada porque son archivos. Si en
una jornada de stand cincuenta personas dibujan su campo, la diferencia entre las dos arquitecturas
deja de ser teórica.

**Comercial vs no comercial.** El uso comercial de Earth Engine requiere plan pago; el uso gratuito
está reservado a actividades no comerciales, investigación, docencia y periodismo. Un portfolio
personal mostrado en un evento no es trabajo facturado ni operación de una empresa, así que
razonablemente cae del lado no comercial — pero conviene haber leído los términos antes de que
alguien lo pregunte en el stand, y sobre todo **antes de que esto se convierta en un servicio para
un cliente**, que es exactamente el escenario que el proyecto busca provocar.

Fuentes: [Términos de Earth Engine](https://earthengine.google.com/terms/) ·
[Niveles no comerciales](https://developers.google.com/earth-engine/guides/noncommercial_tiers) ·
[Catálogo Sentinel-2 L2A](https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED) ·
[Catálogo Cloud Score+](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_CLOUD_SCORE_PLUS_V1_S2_HARMONIZED)
