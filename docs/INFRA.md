# Infra — despliegue y operación

Runbook. Está escrito para ser leído a las once de la noche del día anterior al deploy, no para
ser leído completo con tiempo.

Las decisiones marcadas **⬜ abierta** están sin resolver a propósito: tienen el trade-off escrito
y se eligen al momento del deploy.

---

## 1. Antes de poder deployar

Cuatro pasos en Google Cloud. El tercero es el que traba a todo el mundo.

1. **Proyecto de GCP** con facturación habilitada (aunque el uso caiga en el tier gratuito,
   Cloud Run la exige).
2. **Habilitar la API de Earth Engine** en el proyecto.
3. **Registrar el service account en Earth Engine.** Crear el service account en GCP **no alcanza**:
   hay un paso aparte de registro del lado de Earth Engine, y hasta que no está hecho las llamadas
   fallan con un error de permisos que no dice nada útil. Es el paso que cuesta una hora de
   frustración si se descubre el día del deploy.
4. **Descargar la key JSON** y guardarla fuera del repo. En producción va en Secret Manager,
   nunca como archivo dentro de la imagen ni como variable de entorno en texto plano.

**Prueba de que los cuatro pasos están bien:** un script mínimo que inicializa Earth Engine con el
service account y pide el NDVI de un punto. Si eso corre, la infra de datos está lista.

## 2. Región ⬜ abierta

| Opción | A favor | En contra |
|---|---|---|
| `southamerica-east1` (São Paulo) | La más cercana a Argentina. Menor latencia en cada llamada desde el predio. | Algo más cara por unidad que las regiones de EE.UU. |
| `southamerica-west1` (Santiago) | También regional | Menos servicios disponibles según la región |
| `us-central1` | La más barata y completa | Suma ida y vuelta a Estados Unidos en cada request, contra un criterio de éxito de 30 segundos |

El sesgo del proyecto es hacia la región regional: la latencia se paga frente a una persona parada
esperando, y el ahorro de la región barata es de centavos.

Sea cual sea la elección, **Cloud Run y el proyecto de Earth Engine deberían estar cerca**: cada
llamada al pipeline en vivo es tráfico entre los dos.

## 3. Cloud Run

### Instancia mínima ⬜ abierta

| Opción | A favor | En contra |
|---|---|---|
| `min-instances=1` durante el evento | Sin cold start. La primera visita responde igual que la número cincuenta. | Unos dólares por los días que esté encendido. Hay que acordarse de bajarlo después. |
| Escalado a cero | Costo prácticamente nulo | Cold start de varios segundos en la primera visita de cada rato — con mala suerte, la del stand |

Si se elige escalar a cero, hay una mitigación barata: **pegarle a la URL cada pocos minutos durante
las horas del evento** desde el celular o un cron, para que nunca se enfríe. No es elegante y
funciona.

### Dimensionamiento

Punto de partida, a ajustar con la primera medición real:

- **Memoria:** 512 MB. El proceso no carga modelos; el pico es el JSON de una serie.
- **CPU:** 1. El cómputo pesado ocurre del lado de Earth Engine, no acá.
- **Concurrencia:** alta. Las requests pasan la mayor parte del tiempo esperando a Earth Engine,
  no quemando CPU local.
- **Timeout:** holgado. Una serie de varias campañas calculada en vivo puede tardar.

### Secretos

La key del service account va en **Secret Manager**, montada como archivo en el contenedor.
`GEE_KEY_PATH` apunta a esa ruta montada. Nunca como variable de entorno con el JSON adentro:
queda en logs, en la consola y en cualquier volcado de configuración.

Las demás variables de [`.env.example`](../.env.example) van como variables de entorno normales.

### CORS

Cloud Run sirve **solo la API**; el frontend vive en Vercel. CORS restringido al dominio de
producción de Vercel más `localhost:3000` para desarrollo. Sin comodín: un `*` acá es invitar
a que cualquier página consuma la cuota de Earth Engine del proyecto.

## 4. Vercel (frontend)

El frontend Next.js deploya en Vercel conectado al repo: cada push a `main` es un deploy.
Eso resuelve gratis el problema de la URL estable — se crea el proyecto el día 1, aunque sea
con un stub, y la URL que va al portfolio ya existe.

- **Variable de entorno:** `NEXT_PUBLIC_API_URL` con la URL de Cloud Run. Hasta que la API
  exista, puede quedar vacía: la demo de referencia no la usa.
- **Los datos van en el build.** El `prebuild` copia `data/lotes.geojson` y `data/series/` a
  `frontend/public/data/`. Si cambian las series, hay que redeployar el frontend — es un push.
- **Qué probar en cada deploy:** que la lista de lotes carga con la API apagada. Es la propiedad
  que sostiene el stand y se rompe en silencio si alguien mueve un fetch al lado servidor.

## 5. Costos

| Concepto | Orden de magnitud |
|---|---|
| Cloud Run, tráfico de un evento | Dentro del tier gratuito |
| Cloud Run con `min-instances=1` | Unos pocos dólares por los días encendido |
| Vercel, plan Hobby | Cero para un proyecto personal con este tráfico |
| Earth Engine, uso no comercial | Sin costo, pero **con cuota mensual de EECU** desde abril de 2026 |
| Secret Manager | Centavos |
| Almacenamiento | Cero: las series son archivos en el build del frontend y en la imagen de la API |

La restricción real no es el dinero, es la **cuota de cómputo de Earth Engine**. Ver
[`DATOS.md → Cuotas`](DATOS.md#4-cuotas-y-condiciones-de-earth-engine).

## 6. Checklist del día del evento

Antes de que abra el predio:

- [ ] Abrir la URL de Vercel **desde datos móviles, no desde wifi**. Es la única prueba que
      reproduce las condiciones reales; el wifi de casa esconde exactamente los problemas que
      importan.
- [ ] Recorrer los nueve lotes de la lista una vez, para dejar el caché caliente
- [ ] Probar el dibujo de un polígono en vivo, de punta a punta — es la prueba de que el
      frontend, la API de Cloud Run y Earth Engine están conversando
- [ ] Probar la comparación de campañas en el lote de la sequía 22/23
- [ ] Verificar que el QR del portfolio lleva a donde tiene que llevar
- [ ] Batería del celular al 100% y power bank cargado
- [ ] **Video de respaldo descargado en el celular** (ver §7)

## 7. Plan de caída

En orden, del fallo más probable al más catastrófico:

1. **Earth Engine no responde o se acabó la cuota** → la lista precomputada sigue funcionando
   completa. Se demuestra con los nueve lotes y se explica que el dibujo en vivo está deshabilitado.
   Esta es la razón de ser de toda la arquitectura.
2. **Cloud Run caído** → mismo resultado que el anterior: la lista y sus curvas viven en el build
   de Vercel y no lo notan. Solo se pierde el dibujo en vivo.
3. **Vercel caído** → abrir el repo en el celular y mostrar el JSON de una serie junto con el
   README. Menos vistoso, pero el trabajo se ve igual.
4. **Sin señal en el predio** → **un video de 60 segundos de la demo, descargado en el celular.**
   Es humilde y funciona. Quedarse sin nada que mostrar, no.

El video se graba el día anterior al evento, con la app ya deployada, recorriendo el guion del
productor de [`SPEC.md → Guion del stand`](SPEC.md#9-guion-del-stand). Grabarlo tiene además un
efecto secundario útil: obliga a ensayar el recorrido una vez completo antes de hacerlo en vivo.
