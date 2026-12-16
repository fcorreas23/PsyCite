# Registro de decisiones

Las elecciones que explican por qué PsyCite es como es y que otra persona podría cuestionar. Cada una dice
qué se decidió, qué alternativas había, cuánto cuesta y dónde se comprueba. Describen lo que está
construido, no lo que planeaba la ficha de diseño (`docs/ficha_diseno_funcional.md`); donde difieren, se dice.

## D-01 Recuperación semántica con Chroma y embeddings de Gemini

- **Contexto:** las preguntas llegan en español y los fragmentos del corpus están en inglés.
- **Decisión:** buscar por similitud de embeddings (`gemini-embedding-001`, coseno) en una colección de
  Chroma (`psyringae_v1`) y entregar al modelo los 4 fragmentos más cercanos.
- **Alternativas:** búsqueda por palabras clave (BM25): no cuesta cuota, pero no cruza idiomas ni reconoce
  sinónimos, y casi ninguna pregunta en español comparte palabras con un fragmento en inglés.
- **Costo:** indexar gasta cuota de embeddings, cada consulta gasta un embedding, y el índice queda atado a
  la versión de `chromadb` fijada en `requirements.txt`. Con solo 4 fragmentos, una pregunta amplia deja
  fuera información (LIM-06).
- **Dónde se comprueba:** `servicio/rag/indice.py`, `servicio/rag/consulta.py` (`K = 4`).

## D-02 Sin clave o sin cuota, 503; nunca otro modelo

- **Decisión:** si falta `GEMINI_API_KEY`, el índice está vacío o la cuota se agotó, `/consultas` responde
  503 con el motivo. El modo simulado (`RAG_SIMULADO=1`, embeddings léxicos y respuesta extractiva) existe
  para las pruebas y la demo, y solo se activa de forma explícita.
- **Alternativas:** caer a otro modelo o al modo simulado sin avisar: el servicio parecería funcionar, con
  respuestas de otra calidad.
- **Costo:** sin clave o sin cuota no hay respuestas (LIM-09).
- **Dónde se comprueba:** `tests/test_seguridad.py::test_r08_sin_clave_responde_503_en_vez_de_usar_otro_modelo`.

## D-03 Errores con una sola forma y sin eco

- **Decisión:** todo error responde `{"codigo", "mensaje", "campos"?}`. Nunca se devuelve el valor recibido
  ni el mensaje de una excepción interna: la pregunta puede traer datos personales y una excepción, rutas o
  claves.
- **Alternativas:** los errores por defecto de FastAPI, que repiten la entrada en `detail`.
- **Costo:** quien llama recibe menos detalle para depurar; el detalle queda en los registros, sin el texto.
- **Dónde se comprueba:** `servicio/errores.py`, `tests/test_api.py` (casos I-01 a I-13),
  `tests/test_seguridad.py::test_r07_un_error_no_repite_lo_enviado`.

## D-04 Sin una cita válida no hay respuesta

- **Decisión:** las citas `[n]` de la respuesta se renumeran según su orden y solo quedan las que apuntan a
  un fragmento entregado al modelo. Si no queda ninguna, la respuesta se reemplaza por «No encuentro esa
  información en las publicaciones del corpus.». `fuentes` trae solo los fragmentos citados.
- **Alternativas:** confiar en que el modelo cite bien, o devolver todos los fragmentos recuperados como
  fuentes aunque no se citen.
- **Costo:** comprueba que la cita exista, no que el fragmento respalde la afirmación (LIM-02).
- **Dónde se comprueba:** `servicio/rag/consulta.py::renumerar_citas`, `tests/test_aceptacion.py`
  (CA-02 y CA-03).

## D-05 El contexto de la muestra enfoca la respuesta, pero no busca ni se cita

- **Decisión:** el campo `contexto` (por ejemplo, la clasificación de un genoma que manda PsyTyper) llega al
  prompt como bloque `<muestra>`, marcado como dato y no como fuente. La búsqueda en el índice usa solo la
  pregunta.
- **Alternativas:** buscar con pregunta y contexto juntos: el contexto, largo y lleno de identificadores,
  desviaría los fragmentos recuperados.
- **Costo:** una pregunta vaga («¿y esto qué significa?») recupera mal aunque el contexto sea rico (LIM-06).
- **Dónde se comprueba:** `tests/test_rag.py::test_la_busqueda_usa_solo_la_pregunta_no_el_contexto`.

## D-06 Los papers entran por línea de comandos, con revisión humana

- **Decisión:** la API solo lee. Un paper se incorpora en tres pasos de `gestionar.py`: `agregar` (Gemini
  propone metadatos, fragmentos y ficha en `datos/pendientes/`), una persona revisa y corrige, y `aprobar`
  valida de nuevo, indexa y escribe. Nada llega al corpus sin aprobación (RF-05).
- **Diferencia con el diseño:** la ficha planeaba orquestar la aprobación con LangGraph. Se construyó con
  tres comandos y una carpeta de pendientes: la aprobación es un paso humano fuera de línea, sin estado que
  orquestar, y no hacía falta la dependencia.
- **Alternativas:** un endpoint `POST /papers` en la API: volvería escribible un servicio sin
  autenticación (LIM-07) y dejaría entrar texto al corpus sin que nadie lo lea antes. O la orquestación
  con LangGraph que planeaba la ficha (ver arriba).
- **Costo:** no hay interfaz de aprobación; quien aprueba necesita el repositorio.
- **Dónde se comprueba:** `servicio/papers/incorporar.py`,
  `tests/test_papers.py::test_agregar_revisar_aprobar_y_consultar`.

## D-07 Las fichas se generan de antemano

- **Decisión:** `GET /publicaciones/{doi}/ficha` lee `datos/fichas/fichas.json` y no llama al modelo. Cada
  campo de la ficha trae su página del PDF y una frase de evidencia que se comprueba en esa página antes de
  guardarla.
- **Alternativas:** extraer la ficha con el modelo en cada petición: más lento, gasta cuota y puede dar dos
  fichas distintas para el mismo paper.
- **Costo:** una ficha solo existe si se generó (`gestionar.py fichas`); hoy hay 2 fichas.
- **Dónde se comprueba:** `servicio/papers/fichas.py`, `tests/test_aceptacion.py` (CA-06 y CA-07).

## D-08 Registros sin texto

- **Decisión:** los logs de eventos y el registro de interacciones (`logs/interacciones/`) guardan largos,
  huellas SHA-256 recortadas e ids de fragmento; nunca el texto de la pregunta, del contexto ni de la
  respuesta.
- **Alternativas:** registrar el texto para depurar mejor.
- **Costo:** no se puede releer qué preguntó alguien; solo saber si dos consultas fueron iguales.
- **Dónde se comprueba:** `tests/test_interacciones.py::test_consulta_respondida_queda_registrada_sin_texto`.

## D-09 Defensa contra inyección en capas, con un filtro barato

- **Decisión:** roles separados (reglas en el mensaje de sistema), contenido entre etiquetas `<contexto>` y
  `<muestra>` neutralizadas, y un filtro de patrones sobre texto normalizado en la pregunta (bloquea sin
  gastar el embedding), el contexto (lo descarta) y los fragmentos (los descarta).
- **Alternativas:** un clasificador con otro modelo: más cobertura, pero una llamada más por consulta.
- **Costo:** el filtro se evade con reformulaciones, otros idiomas y caracteres ocultos (LIM-01, LIM-04).
  Lo que contiene el daño es D-04 y que el modelo no tiene herramientas ni datos privados.
- **Dónde se comprueba:** `servicio/rag/seguridad.py`, `tests/test_limitaciones.py`.

## D-10 El índice va en git y dentro de la imagen

- **Decisión:** `datos/indice/` (3,2 MB) está en el repositorio y la imagen Docker lo copia. Quien clona
  solo necesita su clave de Gemini.
- **Alternativas:** generar el índice en cada clon: gasta la cuota de embeddings de cada persona y el
  primer arranque no responde.
- **Costo:** al aprobar un paper hay que hacer commit del corpus y del índice juntos, y reconstruir la imagen
  (LIM-10).
- **Dónde se comprueba:** `tests/test_seguridad.py::test_r10_el_indice_en_git_coincide_con_el_corpus`.
