# Dominio — glosario agro y satelital

Fuente de verdad del vocabulario del dominio para los tres repos del portfolio AgTech
(`monitoring`, `agro-weed-api`, `portfolio`). Si un término está acá, los otros documentos lo
referencian en vez de volver a explicarlo.

Para decisiones técnicas ver [`SPEC.md`](SPEC.md). Acá solo va el dominio.

---

## La campaña agrícola

La **campaña** es el ciclo agrícola anual y va del **1 de julio al 30 de junio**. Se nombra con
los dos años: "campaña 2022/23" arranca en julio de 2022 y termina en junio de 2023. Es el corte
que usan el MAGyP y todo el sector, y es el que usa esta app en todos sus ejes de tiempo.

Usar el año calendario en vez de la campaña parte un ciclo de cultivo al medio y hace que la curva
no signifique nada. Es el error más fácil de cometer y el más caro frente a alguien del sector.

### Calendario de los cultivos pampeanos

| Cultivo | Siembra | Pico de NDVI | Cosecha |
|---|---|---|---|
| Trigo | May – Jul | Sep – Oct | Nov – Dic |
| Cebada | May – Jun | Sep | Nov – Dic |
| Maíz temprano | Sep – Oct | Dic – Ene | Mar – Abr |
| Soja de primera | Oct – Nov | Ene | Abr – May |
| Maní | Oct – Nov | Ene – Feb | Mar – Abr |
| Soja de segunda | Dic (post-trigo) | Feb – Mar | May |
| Maíz tardío | Dic | Feb – Mar | Jun – Jul |

De esta tabla salen directamente las ventanas de etiquetado de picos del
[algoritmo de detección](SPEC.md#4-detección-de-doble-cultivo).

### Doble cultivo

Sembrar dos cultivos en el mismo lote en la misma campaña. El caso clásico argentino es
**trigo / soja de segunda**: se cosecha el trigo en noviembre-diciembre y sobre ese mismo lote se
siembra soja enseguida. En la curva de NDVI se ve como **dos picos separados** en vez de uno:
uno en primavera y otro a fines del verano.

Reconocer ese patrón en una curva es la señal de que se entiende la campaña de un productor, no
solo el satélite. Es el corazón de lo que muestra este proyecto.

### Barbecho y rastrojo

**Barbecho** es el período en que el lote está sin cultivo, entre una cosecha y la siembra
siguiente. **Rastrojo** es lo que queda del cultivo anterior sobre el suelo. En la curva de NDVI
son los valles: valores bajos pero no de suelo desnudo puro, porque el rastrojo tiene algo de
respuesta espectral.

## Las zonas

**Zona núcleo:** la región agrícola principal de Argentina — norte de Buenos Aires, sur de Santa Fe
y sudeste de Córdoba. Pergamino, Junín y Venado Tuerto son sus referencias clásicas. Es donde el
doble cultivo trigo / soja de segunda es más frecuente.

**Sur de Córdoba:** Río Cuarto, Las Higueras, Sampacho. Maíz, soja y **maní** — Córdoba concentra
la enorme mayoría de la producción argentina de maní, y la zona de Río Cuarto y General Cabrera es
su centro. Nombrar el maní frente a un productor de la zona vale más que cualquier métrica: es la
diferencia entre alguien que leyó sobre el agro y alguien que sabe dónde está parado.

Es también la zona del evento destino (AgTech Week Río Cuarto), y por eso es el default de la app.

**Ambientes:** las zonas de comportamiento distinto dentro de un mismo lote — una loma arenosa que
sufre la seca, un bajo que se anega. Es el motivo por el que la app grafica el desvío estándar
además de la media: la dispersión dentro del lote es información, no ruido.

## La sequía 2022/23

La peor sequía en décadas, empujada por tres años seguidos de La Niña. La cosecha de soja se
derrumbó respecto de una campaña normal y Córdoba fue de las provincias más golpeadas.

Para este proyecto es el mejor caso de demostración que existe: cualquier productor de la zona la
vivió, y en la curva de NDVI aparece sola, aplastada, sin que haya que explicar nada.

## Lo satelital

**NDVI** — *Normalized Difference Vegetation Index*. La métrica satelital estándar de vigor de la
vegetación: `(NIR − Rojo) / (NIR + Rojo)`. En Sentinel-2, `(B8 − B4) / (B8 + B4)`. Va de −1 a 1,
pero en un lote agrícola el rango útil es este:

| Valor | Qué es |
|---|---|
| 0.10 – 0.20 | Suelo desnudo |
| 0.20 – 0.30 | Rastrojo, barbecho |
| 0.30 – 0.45 | Cultivo emergiendo o en estrés fuerte |
| 0.45 – 0.70 | Cultivo desarrollándose |
| 0.70 – 0.90 | Canopeo cerrado, plena producción de biomasa |

El umbral de 0.45 que usa la detección de picos sale de acá: por debajo de eso no hay cultivo,
hay suelo con algo encima.

**Lo que NDVI no puede hacer:** distinguir especies. Una soja y un maíz en el mismo momento
fenológico dan curvas parecidas. Separar especies requiere clasificación supervisada, y ese es el
Nivel 3 del portfolio, no este proyecto. Decirlo antes de que lo pregunten es parte de la demo.

**Sentinel-2** — constelación óptica europea del programa Copernicus. Las bandas roja e infrarroja
cercana que usa el NDVI vienen a **10 metros** de resolución, con revisita de unos 5 días. Nivel
L2A significa reflectancia de superficie, ya corregida por atmósfera.

**Cloud Score+** — el modelo de Google que puntúa píxel por píxel qué tan usable es una observación,
de 0 (tapado) a 1 (despejado). Reemplaza a las máscaras de nube clásicas y funciona notablemente
mejor con nubes finas y con sombras de nube, que son las que más ensucian una serie temporal.

## Instituciones y datasets del sector

| Nombre | Qué es | Dónde aparece |
|---|---|---|
| **INTA** | Instituto Nacional de Tecnología Agropecuaria. Referencia técnica del agro argentino. | Su **Mapa Nacional de Cultivos** es la verdad de campo contra la que se validaría la clasificación del Nivel 3 |
| **MAGyP** | Ministerio de Agricultura. Publica estimaciones agrícolas por departamento con series muy largas. | Insumo de RindeCast (Nivel 5) |
| **DeepWeeds** | Dataset público de 8 especies de malezas. | Base de WeedAPI (Nivel 1) |
| **AlphaEarth** | Embeddings satelitales de Google DeepMind, en el catálogo de Earth Engine. | Nivel 3 |

## Cómo hablar de esto

El registro cambia según con quién, y la interfaz tiene que funcionar para el caso más difícil:
un productor que nunca escuchó la sigla NDVI.

| No decir | Decir |
|---|---|
| "Curva de NDVI" | "Cómo vino el lote" / "el verde del lote" |
| "Serie temporal" | "Campaña por campaña" |
| "Enmascarado de nubes" | "Sacamos los días nublados" |
| "El pico de NDVI" | "Cuando el cultivo estaba en su mejor momento" |
| "Detección fenológica" | "Se ve que hubo dos cultivos" |

El término técnico no se esconde: aparece en segundo plano, como aclaración. Lo que no puede pasar
es que haya que entenderlo para leer la pantalla.

Y para todo el texto visible: **español rioplatense, con voseo.** "Elegí un lote", "probalo",
"dibujá tu campo". No "seleccione", no "usted".
