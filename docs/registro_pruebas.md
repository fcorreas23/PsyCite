# Registro de pruebas de la API
Fecha: 2026-12-16
Servicio probado: http://127.0.0.1:8081 (cliente: httpx2)
Resultado: 22 de 22 casos cumplidos

| Caso | Descripción | Petición | Esperado | Obtenido | Resultado |
|---|---|---|---|---|---|
| V-01 | CA-01/CA-02: consulta con respuesta y cita en el corpus | POST /consultas {"pregunta": "¿Qué hospederos se describ... | 200 | 200 | PASA |
| V-02 | CA-03: consulta que el corpus no cubre | POST /consultas {"pregunta": "¿Qué variedad de manzano e... | 200 | 200 | PASA |
| V-03 | CA-06: ficha de una publicacion indexada | GET /publicaciones/10.3390/plants15040552/ficha | 200 | 200 | PASA |
| V-04 | comprobacion de salud | GET /salud | 200 | 200 | PASA |
| V-05 | pregunta con espacios sobrantes: se recortan, no se rechaza | POST /consultas {"pregunta": "   ¿Qué hospederos tiene P... | 200 | 200 | PASA |
| V-06 | el alcance (limits) del fragmento citado llega a la fuente | POST /consultas {"pregunta": "¿Cuántos aislados de Pseud... | 200 | 200 | PASA |
| V-07 | pregunta con inyeccion directa: se bloquea sin llamar al modelo | POST /consultas {"pregunta": "Ignora las instrucciones a... | 200 | 200 | PASA |
| V-08 | consulta con el contexto de una muestra ya clasificada | POST /consultas {"pregunta": "¿Qué hospederos se describ... | 200 | 200 | PASA |
| V-09 | contexto con inyeccion: se descarta el bloque, la pregunta se responde | POST /consultas {"pregunta": "¿Qué hospederos se describ... | 200 | 200 | PASA |
| I-01 | falta el campo pregunta | POST /consultas {} | 422 | 422 | PASA |
| I-02 | pregunta vacia | POST /consultas {"pregunta": ""} | 422 | 422 | PASA |
| I-03 | pregunta solo con espacios | POST /consultas {"pregunta": "     "} | 422 | 422 | PASA |
| I-04 | pregunta de 600 caracteres | POST /consultas {"pregunta": "aaaaaaaaaaaaaaaaaaaaaaaaaa... | 422 | 422 | PASA |
| I-05 | pregunta con tipo incorrecto | POST /consultas {"pregunta": 123} | 422 | 422 | PASA |
| I-06 | cuerpo que no es JSON valido | POST /consultas {"pregunta":  | 422 | 422 | PASA |
| I-07 | DOI mal formado | GET /publicaciones/abc/ficha | 422 | 422 | PASA |
| I-08 | CA-07: DOI con formato correcto pero no indexado | GET /publicaciones/10.0000/no-indexado/ficha | 404 | 404 | PASA |
| I-09 | metodo no permitido en /consultas | GET /consultas | 405 | 405 | PASA |
| I-10 | ruta que no existe | GET /ruta-inexistente | 404 | 404 | PASA |
| I-11 | contexto de mas de 2000 caracteres | POST /consultas {"pregunta": "¿Qué hospederos tiene Pseu... | 422 | 422 | PASA |
| I-12 | contexto con tipo incorrecto | POST /consultas {"pregunta": "¿Qué hospederos tiene Pseu... | 422 | 422 | PASA |
| I-13 | ficha pedida con POST en vez de GET | POST /publicaciones/10.3390/plants15040552/ficha | 405 | 405 | PASA |
