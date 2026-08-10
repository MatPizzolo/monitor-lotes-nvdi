# SDD ledger — plan: docs/superpowers/plans/2026-08-04-monitor-ndvi-implementacion.md
Task 0: skipped — git lo maneja el usuario; .gitignore se completa en Task 1
Task 1: fix round 1/5 (1 addressed, 0 open — CORS env parsing)
Task 1: complete (review clean; minor: .gitignore fuera de scope, deliberado)
Task 2: complete (review clean; minor deferred: PuntoFenologia sin redondeo — ruling: es input crudo del cliente, el redondeo aplica a respuestas)
Task 3: complete (review clean; minors deferidos: picos fuera de ventana se descartan silencioso [diseño del spec], medfilt zero-pad en bordes, asume fechas ordenadas [ndvi.py ordena])
Task 4: complete (review clean; minors deferidos: centroide pondera doble el vértice de cierre [check grueso a propósito], _segments_intersect sin type hints [nit, viene del plan])
Task 5: complete (review clean; minor deferido: load_serie/load_lotes sin try/except ante JSON corrupto — candidato al review final)
Task 6: fix round 1/5 (3 addressed, 0 open — filterDate exclusivo, tests de tiles, validación de params)
Task 6: complete (review clean; minors deferidos: tiles sin máscara de nubes [decisión consciente pendiente], corrección EE solo validada por lectura — sin credenciales)
Task 7: complete (review clean; minors deferidos: generado_en con microsegundos [cosmético], sin test automático del exit sin credenciales)
Task 8: complete (spec OK por lectura; PENDIENTE USUARIO: make docker sin daemon disponible; minor deferido: agregar .superpowers/ a .dockerignore)
Task 9: fix round 1/5 en curso (etiqueta cultivo-segunda afirmaba especie — plan enmendado también)
Task 9: minors deferidos: Serie.pipeline como Record laxo [del plan], page.tsx no listado en Files del brief [bookkeeping]
Task 9: fix round 1/5 (1 addressed — etiqueta honesta)
Task 9: complete (review clean)
Task 10: minors deferidos: ticks de mes envuelven en día ~365 (jun→jul), sin ResizeObserver (setSize), sin mensaje para campaña sin puntos, chequeo visual pendiente (sin browser en sandbox)
Task 10: fix round 1/5 (1 addressed — hooks.draw)
Task 10: complete (review clean, minors ya deferidos)
Task 11: minors deferidos: optional-chaining inconsistente en LoteMap (style sí, click no), rebuild completo de capa por selección [escala 8-10 lotes, ok], chequeo visual pendiente
Task 11: fix round 1/5 (1 addressed — guard loteIdRef)
Task 11: complete (review clean)
Task 12: complete (review clean; nota: botón comparar visible con una sola campaña [no-op, mandado por el plan])
Task 13: minors deferidos: campanaActual usa UTC (rollover 1-jul unas horas antes en AR), toolbar de dibujo activa durante carga [mitigado por guard], chequeo visual browser pendiente
Task 13: fix round 1/5 (1 addressed — requestSeq/cargandoRef)
Task 13: complete (review clean; minor deferido: elegirLote sin guard de orden entre fetchSerie de lotes distintos [preexistente, escala baja])
Task 13: complete (ver arriba)
Task 14: fix round 1/5 en curso (meta description registro + tests 503 herméticos ante .env real)
Task 14: parked — LCP 390px/Slow 4G sin medir: no hay browser en el sandbox — ruling: queda como chequeo manual del usuario (checklist INFRA §6); peso medido 140-179 KB gz muy por debajo de 500
NOTA ENV: key EE movida a secrets/, .env creado; proyecto monitor-lotes-nvdi AÚN NO registrado en Earth Engine (error verificado) — acción del usuario
Task 14: fix round 1/5 (2 addressed — meta description, tests herméticos)
Task 14: complete (review clean; LCP parked → usuario)
FINAL: review completo (fable) — 6 FIX-NOW aplicados en una ola, re-review: 6/6 ADDRESSED, sin breakage nuevo. 38 tests, make lint limpio, build frontend limpio. Workspace conservado (no hay git todavía; el usuario commitea). Minors restantes: KEEP-DEFERRED según triage en final-review.md.
POST-CIERRE (9-ago): proyecto EE registrado por el usuario — NDVI real de prueba OK (0.198, Río Cuarto ene-2024). make docker OK vía colima; smoke test del contenedor: GET /lotes → FeatureCollection vacía (sin credenciales adentro de la imagen, correcto), POST /serie → 503 español. Pendiente Task 8 CERRADO.
