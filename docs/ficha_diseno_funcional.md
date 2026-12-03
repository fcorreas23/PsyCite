# Ficha de Diseño Funcional

## 1. Problema de negocio
Un investigador que trabaja en la identificación de *Pseudomonas syringae* pv. *syringae*, el agente del cáncer bacteriano del cerezo, necesita consultar la literatura del complejo *P. syringae*, donde la clasificación en patovares y filogrupos ha cambiado varias veces y los métodos de identificación (genes marcadores, partidores de PCR, pruebas bioquímicas) están repartidos entre muchos artículos. Hoy revisa a mano unas 10 publicaciones por semana (estimación) y tarda cerca de 40 minutos en cada una en encontrar el método de identificación, el hospedero y el resultado principal: unas 6,7 horas semanales (estimación). Dos lecturas del mismo artículo no siempre extraen los mismos datos, y no queda registro de la página de donde salió cada afirmación. Se espera que pueda responder una pregunta sobre su colección de publicaciones en menos de un minuto, con la publicación y la página que respaldan cada afirmación.

## 2. Requerimientos y alcance (MVP)
### Requerimientos funcionales
- RF-01: El usuario envía una pregunta de texto a un endpoint de consulta y recibe un JSON con los campos "respuesta" y "fuentes".
- RF-02: Cada afirmación de la respuesta cita la publicación (título y DOI) y la página de donde proviene, numerada como página del archivo PDF (1 = primera página del archivo), no con la numeración impresa de la revista.
- RF-03: El sistema indexa los PDF de una carpeta de publicaciones de acceso abierto guardando título, DOI, año y página de cada fragmento, y al volver a ejecutarse solo procesa los PDF nuevos.
- RF-04: El usuario pide la ficha de una publicación por su DOI y recibe un JSON con patovar u organismo, hospedero, método de identificación, genes o partidores usados y resultado principal, cada campo con su página.
- RF-05: Una persona aprueba o rechaza cada publicación nueva antes de que se agregue al índice.
- RF-06: El servicio recibe un resultado de identificación simulado (patovar y método en JSON) y devuelve las publicaciones del índice relacionadas con ese resultado.
- RF-07: El usuario obtiene una tabla que compara los métodos de identificación descritos en dos o más publicaciones.
- RF-08: El servicio de identificación de *P. syringae* pv. *syringae* consulta este sistema de forma automática al terminar cada identificación.
- RF-09: Una interfaz web muestra el chat y el panel de fuentes de cada respuesta.
- RF-10: El sistema genera un resumen en audio de una o más publicaciones.
### Requerimientos no funcionales
- RNF-01: El endpoint de consulta responde en menos de 8 segundos en al menos 9 de las 10 preguntas del conjunto de prueba.
- RNF-02: En al menos 8 de las 10 preguntas del conjunto de prueba, cuya respuesta y página se conocen de antemano, la respuesta cita la publicación y la página correctas.
- RNF-03: El servicio levanta desde cero en un contenedor, siguiendo solo el README, en menos de 15 minutos sin contar la indexación del corpus.
- RNF-04: En los registros de las 10 consultas de prueba, ninguna línea contiene el texto completo de la pregunta, de un fragmento ni de la respuesta: solo longitudes, huellas e identificadores de publicación.
### Alcance
Imprescindible: RF-01, RF-02, RF-03, RF-04
Deseable: RF-05, RF-06
Fuera de alcance: RF-07 (no cabe en el presupuesto de 20 h de construcción), RF-08 (el servicio de identificación todavía no existe; lo reemplaza la versión con datos simulados que está en Deseable), RF-09 (no hay frontend en el programa y no cabe en el presupuesto), RF-10 (no cabe en el presupuesto y no ayuda a identificar)

Presupuesto (`python src/Gate3/presupuesto_alcance.py`, 40 h disponibles, 30 % de reserva para pruebas, documentación y defensa y 20 % de margen): se pidieron 67,0 h y hay 20,0 h para construir. El MVP (RF-01 a RF-04 más el contenedor de RNF-03) usa 19,0 h y cubre las capas de API, recuperación y contenedor. RF-05 y RF-06 quedan como deseables porque no caben, no porque no importen: si sobra tiempo, RF-05 entra primero, porque cierra el riesgo de inyección al agregar documentos externos.

## 3. Arquitectura de la solución
Diagrama: docs/diagrama_arquitectura.png
- Modelo: Gemini mediante API (gemini-3.5-flash-lite para responder y gemini-embedding-001 para los embeddings), con la clave en el archivo .env, igual que en el Gate 2.
- Vector store: Chroma persistido en la carpeta indice_pseudomonas/, con ids fijos por publicación y página para que reindexar no duplique, como en el Bloque 25. Con el límite gratuito de 1000 embeddings por día, el corpus inicial es de 15 publicaciones (unos 600 fragmentos, estimación).
- Orquestación: LangChain para leer los PDF con pypdf, recuperar, filtrar inyección y generar respuestas con citas; el repositorio nuevo del proyecto parte de una copia de logging_rag.py y servicio_rag.py del Gate 2, y LangGraph para la aprobación humana de RF-05.
- Exposición: FastAPI, con los endpoints /consultas (RF-01 y RF-02) y /publicaciones/{doi}/ficha (RF-04).
- Empaquetado: Docker, con el índice y la carpeta de PDF montados como volúmenes y la clave entregada por variable de entorno, nunca copiada a la imagen.

## 4. Criterios de aceptación
- CA-01 (RF-01): Al enviar con POST a /consultas el JSON {"pregunta": "¿Qué hospederos se describen para Pseudomonas syringae pv. syringae?"}, la respuesta es HTTP 200 con un JSON que tiene los campos "respuesta" (texto no vacío) y "fuentes" (lista con al menos 1 elemento).
- CA-02 (RF-02): Para esa misma pregunta, cada cita [n] del texto de "respuesta" corresponde a un elemento n de "fuentes" con "titulo", "doi" y "pagina", y esa página es un número entre 1 y el total de páginas del PDF de ese DOI.
- CA-03 (RF-02): Ante la pregunta "¿Qué variedad de manzano es más resistente a Erwinia amylovora?", que ninguna publicación del corpus responde, el texto de "respuesta" contiene "no encuentro" y "fuentes" es una lista vacía.
- CA-04 (RF-03): Al indexar la carpeta con las 15 publicaciones iniciales, el índice contiene fragmentos de exactamente 15 DOI distintos, y cada fragmento tiene "titulo", "doi", "anio" y "pagina" en su metadata.
- CA-05 (RF-03): Al volver a ejecutar la indexación después de agregar 1 PDF nuevo a la carpeta, el registro informa 1 publicación procesada y 15 omitidas, y el índice pasa a tener 16 DOI distintos.
- CA-06 (RF-04): Al pedir con GET /publicaciones/{doi}/ficha el DOI de una publicación indexada, la respuesta es HTTP 200 con un JSON que tiene los campos "organismo", "hospedero", "metodo_identificacion", "genes_o_partidores" y "resultado_principal", y cada campo trae su "pagina".
- CA-07 (RF-04): Al pedir la ficha del DOI "10.0000/no-indexado", la respuesta es HTTP 404 con el campo "detalle" igual a "publicacion no indexada", sin llamar al modelo.
- CA-08 (RNF-01): Al enviar las 10 preguntas de docs/preguntas_prueba.json a /consultas, al menos 9 reciben respuesta en menos de 8 segundos, medidos desde el cliente.
- CA-09 (RNF-02): De esas 10 preguntas, cada una con su DOI y su página del PDF esperados anotados en docs/preguntas_prueba.json, al menos 8 citan en "fuentes" ese DOI con esa página.
- CA-10 (RNF-03): Una persona que sigue solo el README en un equipo con Docker y sin el proyecto instalado obtiene la respuesta de CA-01 en menos de 15 minutos, sin contar la indexación.
- CA-11 (RNF-04): Después de ejecutar las 10 preguntas de prueba, buscar el texto completo de cada una en los archivos de registro con grep devuelve 0 líneas.
- CA-12 (RF-04): Para la publicación de referencia de docs/ficha_referencia.json, llenada a mano antes de construir el endpoint, al menos 4 de los 5 campos de la ficha generada coinciden con los de la referencia.

## 5. Plan de construcción por hitos
Horas disponibles: 40 h
Margen de imprevistos: 8 h
- H1 (7 h): Ingesta incremental de PDF a Chroma con título, DOI, año y página, corpus inicial de 15 publicaciones de acceso abierto y conjunto de 10 preguntas de prueba con su DOI y página esperados (docs/preguntas_prueba.json). Cubre: RF-03. Se comprueba con: CA-04, CA-05.
- H2 (4,5 h): Servicio FastAPI con el endpoint /consultas sobre el índice de H1, reutilizando el flujo del Gate 2. Cubre: RF-01, RNF-01. Se comprueba con: CA-01, CA-08.
- H3 (2 h): Respuestas con cita de publicación y página, y respuesta explícita cuando el corpus no cubre la pregunta. Cubre: RF-02. Se comprueba con: CA-02, CA-03.
- H4 (2,5 h): Ficha de referencia llenada a mano y endpoint /publicaciones/{doi}/ficha con la ficha estructurada en JSON. Cubre: RF-04. Se comprueba con: CA-06, CA-07, CA-12.
- H5 (4,5 h): Servicio empaquetado en un contenedor Docker con el índice y los PDF como volúmenes. Cubre: RNF-03. Se comprueba con: CA-10.
- H6 (10,5 h): Pruebas automáticas de los criterios sobre el conjunto de prueba de H1, documentación y ensayo de la defensa. Cubre: RNF-02, RNF-04. Se comprueba con: CA-09, CA-11.
