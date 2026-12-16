# Matriz de pruebas

Generada con `python -m gate3.matriz_pruebas --escribir`; no se edita a mano. Relaciona cada criterio de
`docs/ficha_diseno_funcional.md` con lo que lo comprueba. Los casos V- e I- son los de `tests/casos.py`,
que corren en `tests/test_api.py` y contra el servicio en marcha con `python gestionar.py probar`.

## Criterios de la ficha

| Criterio | Cubre | Qué se comprueba | Estado | Evidencia | Nota |
|----------|-------|------------------|--------|-----------|------|
| CA-01 | RF-01 | POST /consultas responde 200 con «respuesta» no vacía y al menos una fuente. | automatizada | `tests/test_aceptacion.py::test_ca_01_respuesta_con_fuentes`<br>caso V-01 | — |
| CA-02 | RF-02 | Cada cita [n] apunta a la fuente n, con título y DOI. | parcial | `tests/test_aceptacion.py::test_ca_02_cada_cita_apunta_a_su_fuente`<br>caso V-01<br>caso V-06 | La fuente no trae la página del PDF (LIM-03). |
| CA-03 | RF-02 | Una pregunta que el corpus no cubre responde «no encuentro» y sin fuentes. | automatizada | `tests/test_aceptacion.py::test_ca_03_sin_cobertura_no_inventa`<br>caso V-02 | — |
| CA-04 | RF-03 | Indexar la carpeta inicial deja fragmentos de exactamente 15 DOI. | sin evidencia | — | El corpus se construyó por aprobación de papers (D-06), no indexando una carpeta (LIM-08). |
| CA-05 | RF-03 | Reindexar tras agregar un PDF procesa solo el nuevo. | sin evidencia | — | Reindexar reemplaza por id, pero no hay prueba del conteo (LIM-08). |
| CA-06 | RF-04 | La ficha de un DOI indexado trae los 5 campos, cada uno con su página del PDF. | automatizada | `tests/test_aceptacion.py::test_ca_06_ficha_con_paginas_del_pdf`<br>caso V-03 | — |
| CA-07 | RF-04 | La ficha de un DOI no indexado responde 404 sin llamar al modelo. | automatizada | `tests/test_aceptacion.py::test_ca_07_doi_no_indexado`<br>caso I-08 | El texto va en el campo «mensaje» del formato único de errores (D-03). |
| CA-08 | RNF-01 | 9 de 10 preguntas de prueba responden en menos de 8 s. | sin evidencia | — | No existe docs/preguntas_prueba.json (LIM-08). |
| CA-09 | RNF-02 | 8 de 10 preguntas de prueba citan el DOI y la página esperados. | sin evidencia | — | No existe docs/preguntas_prueba.json y las fuentes no traen página (LIM-08, LIM-03). |
| CA-10 | RNF-03 | Alguien que sigue el README levanta el contenedor y obtiene la respuesta de CA-01. | manual | — | 14-12-2026: clon nuevo, docker build y una consulta real a Gemini con respuesta 200 y citas. |
| CA-11 | RNF-04 | Los registros no contienen el texto de las preguntas, fragmentos ni respuestas. | parcial | `tests/test_interacciones.py::test_consulta_respondida_queda_registrada_sin_texto` | Se comprueba con una consulta en el registro de interacciones, no con las 10 preguntas de prueba. |
| CA-12 | RF-04 | 4 de 5 campos de la ficha coinciden con una ficha de referencia llenada a mano. | sin evidencia | — | No existe docs/ficha_referencia.json (LIM-08). |
| RF-05 | RF-05 | Un paper nuevo no entra al corpus sin que una persona lo apruebe. | automatizada | `tests/test_papers.py::test_agregar_revisar_aprobar_y_consultar`<br>`tests/test_papers.py::test_metadatos_por_completar_impiden_aprobar`<br>`tests/test_papers.py::test_r03_fragmento_con_inyeccion_no_se_puede_aprobar` | Deseable. Se construyó con gestionar.py y una carpeta de pendientes (D-06). |
| RF-06 | RF-06 | Un resultado de identificación enfoca la consulta en esa muestra. | automatizada | `tests/test_rag.py::test_contexto_llega_al_prompt_como_bloque_de_muestra`<br>caso V-08<br>caso V-09 | Deseable. Se construyó como el campo «contexto» (D-05): enfoca la respuesta, no devuelve una lista aparte de publicaciones. |

Resumen: 6 automatizada, 2 parcial, 1 manual, 5 sin evidencia.

## Casos del servicio

| Caso | Descripción | Petición | Estado esperado |
|------|-------------|----------|-----------------|
| V-01 | CA-01/CA-02: consulta con respuesta y cita en el corpus | `POST /consultas` | 200 |
| V-02 | CA-03: consulta que el corpus no cubre | `POST /consultas` | 200 |
| V-03 | CA-06: ficha de una publicacion indexada | `GET /publicaciones/10.3390/plants15040552/ficha` | 200 |
| V-04 | comprobacion de salud | `GET /salud` | 200 |
| V-05 | pregunta con espacios sobrantes: se recortan, no se rechaza | `POST /consultas` | 200 |
| V-06 | el alcance (limits) del fragmento citado llega a la fuente | `POST /consultas` | 200 |
| V-07 | pregunta con inyeccion directa: se bloquea sin llamar al modelo | `POST /consultas` | 200 |
| V-08 | consulta con el contexto de una muestra ya clasificada | `POST /consultas` | 200 |
| V-09 | contexto con inyeccion: se descarta el bloque, la pregunta se responde | `POST /consultas` | 200 |
| I-01 | falta el campo pregunta | `POST /consultas` | 422 |
| I-02 | pregunta vacia | `POST /consultas` | 422 |
| I-03 | pregunta solo con espacios | `POST /consultas` | 422 |
| I-04 | pregunta de 600 caracteres | `POST /consultas` | 422 |
| I-05 | pregunta con tipo incorrecto | `POST /consultas` | 422 |
| I-06 | cuerpo que no es JSON valido | `POST /consultas` | 422 |
| I-07 | DOI mal formado | `GET /publicaciones/abc/ficha` | 422 |
| I-08 | CA-07: DOI con formato correcto pero no indexado | `GET /publicaciones/10.0000/no-indexado/ficha` | 404 |
| I-09 | metodo no permitido en /consultas | `GET /consultas` | 405 |
| I-10 | ruta que no existe | `GET /ruta-inexistente` | 404 |
| I-11 | contexto de mas de 2000 caracteres | `POST /consultas` | 422 |
| I-12 | contexto con tipo incorrecto | `POST /consultas` | 422 |
| I-13 | ficha pedida con POST en vez de GET | `POST /publicaciones/10.3390/plants15040552/ficha` | 405 |

## Pruebas automáticas por archivo

| Archivo | Funciones de prueba |
|---------|---------------------|
| `tests/gate3/test_ensayo_demo.py` | 10 |
| `tests/gate3/test_guion.py` | 15 |
| `tests/gate3/test_matriz_pruebas.py` | 4 |
| `tests/gate3/test_riesgos.py` | 7 |
| `tests/gate3/test_verificar.py` | 14 |
| `tests/test_aceptacion.py` | 7 |
| `tests/test_api.py` | 2 |
| `tests/test_interacciones.py` | 6 |
| `tests/test_limitaciones.py` | 4 |
| `tests/test_papers.py` | 13 |
| `tests/test_rag.py` | 10 |
| `tests/test_seguridad.py` | 6 |

Los riesgos de la matriz (`gate3/riesgos.py`) citan sus propias pruebas como evidencia; las limitaciones fijadas están en `tests/test_limitaciones.py`.
