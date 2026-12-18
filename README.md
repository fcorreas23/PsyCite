# PsyCite — Literatura cientifica del complejo *Pseudomonas syringae*

API que responde preguntas sobre una colección de publicaciones científicas del complejo
*Pseudomonas syringae*, citando la publicación y el fragmento de cada afirmación, y que entrega la ficha
estructurada de cada publicación (organismo, hospedero, método de identificación, genes o partidores y
resultado principal, cada uno con su página del PDF). Los papers nuevos se incorporan con un comando que
propone los fragmentos y la ficha, y una persona los revisa antes de que entren al corpus.

Nada se afirma sin su cita y sin su alcance: de ahí el nombre. Está pensado para integrarse con
**PsyTyper**, el clasificador de genomas, como el chat de literatura junto al resultado de un análisis.

El diseño (problema, requerimientos, arquitectura, criterios de aceptación y plan por hitos) está en
[docs/ficha_diseno_funcional.md](docs/ficha_diseno_funcional.md).

## Presentación - Defensa del proyecto.

[![Video demostrativo](docs/diagrama/preview.jpg)](https://drive.google.com/file/d/1x_yuN8R2Pp10cdR0xzoXrspHebW9VgjR/view?usp=drive_link)



## Cómo funciona

![Diagrama de flujo de PsyCite: responder una consulta, incorporar un paper y entregar una ficha](docs/diagrama/psycite-diagrama.png)


## Estructura

```
gestionar.py            comandos de administración: indexar, agregar, revisar, aprobar, fichas, probar
servicio/
  main.py               la API (solo lectura): /salud, /consultas, /publicaciones/{doi}/ficha
  esquemas.py           contrato de entrada y salida de la API
  errores.py            formato único de errores {"codigo", "mensaje", "campos"}
  config.py             rutas, modelos y variables de .env
  interacciones.py      registro de cada petición en logs/interacciones/ (sin el texto)
  rag/                  responder preguntas: corpus, índice Chroma, prompt seguro, consulta, logs
  papers/               incorporar PDF: texto por página, metadatos, fragmentos, fichas y el flujo de aprobación
datos/
  corpus/chunks.jsonl   el corpus: un fragmento por línea (89 hoy, de 29 publicaciones y una tabla de genomas)
  fichas/fichas.json    las fichas que sirve la API, y revision.md para revisarlas
  indice/               índice de Chroma, en git para que un clon responda sin indexar (`gestionar.py indexar`)
  pdfs/                 los PDF del corpus (fuera de git; o la carpeta que digas en CARPETA_PDF)
  pendientes/           papers preparados que esperan revisión (fuera de git)
tests/                  pytest: casos de la API, criterios de aceptación, RAG y flujo de papers
  gate3/                 pruebas de las herramientas de gate3/
gate3/                  herramientas del cierre del Gate 3 (curso), aparte del servicio: ver al final
logs/interacciones/     una línea JSON por petición a la API, un archivo por día (fuera de git)
docs/                   ficha de diseño, decisiones, limitaciones, matrices, guion, respaldo de la demo, informe del Gate y diagrama
```

## Instalación

Requiere Python 3.10 o superior. Todos los comandos se ejecutan desde la raíz del repositorio.

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
```

Crea un archivo `.env` en la raíz:

```
GEMINI_API_KEY=...
CARPETA_PDF=~/Documents/Psyringae_publicaciones   # opcional; por defecto datos/pdfs/
```

El índice de Chroma (`datos/indice/`) ya viene en el repositorio, así que no hace falta indexar para
empezar a preguntar. Hay que reindexar solo si cambia el corpus (por ejemplo, al aprobar un paper):

```bash
python gestionar.py indexar
```

Reindexar es seguro: reemplaza por id y borra del índice los fragmentos que ya no están en el corpus. Después
haz commit de `datos/indice/` junto con `datos/corpus/`, para que los clones queden al día.

### Desde un clon, en tres pasos

El repositorio trae el corpus, las fichas y el índice; solo falta tu clave de Gemini, que nunca va en git
(`.env` está en `.gitignore`).

```bash
git clone git@github.com:fcorreas23/PsyCite.git && cd PsyCite
cp .env.example .env               # y pon tu GEMINI_API_KEY
docker compose up -d --build       # o, sin Docker: pip install -r requirements.txt && uvicorn servicio.main:app --port 8001
```

Y pregunta:

```bash
curl -s -X POST http://127.0.0.1:8081/consultas -H "Content-Type: application/json" \
  -d '{"pregunta": "¿Qué genes se usan para identificar Pseudomonas syringae por PCR?"}'
```

Sin clave, `/salud` y las fichas funcionan y `/consultas` responde 503. Para probar sin clave ni cuota,
arranca con `RAG_SIMULADO=1` (respuestas extractivas, solo para probar el flujo).

## Usar la API

```bash
uvicorn servicio.main:app --reload --port 8001
```

La documentación interactiva queda en http://127.0.0.1:8001/docs. Se usa el 8001 porque PsyTyper ocupa
el 8000 en la misma máquina; si cambias el puerto, pon también `PUERTO=...` en `.env` para que
`gestionar.py probar` lo encuentre.

### Con Docker (puerto 8081)

Es la forma en que PsyTyper espera encontrarlo (`PSG_PSYCITE_URL` apunta por defecto a `http://127.0.0.1:8081`):

```bash
docker compose up -d --build     # construir y arrancar en http://127.0.0.1:8081
docker compose logs -f           # ver los logs
docker compose down              # detener
```

- La imagen trae el corpus, las fichas y el índice de Chroma, así que funciona sola: solo necesita la
  clave de Gemini. Los PDF quedan fuera.
- La clave se lee de `.env` al arrancar; el `.env` no se copia a la imagen.
- El compose fija `PUERTO=8081` dentro del contenedor, por encima del `PUERTO` de `.env`.
- Si agregas papers, reindexa en el host (`python gestionar.py indexar`), haz commit de `datos/indice/` y reconstruye con
  `docker compose up -d --build`.

Para compartir la imagen (cada persona usa su propia clave):

```bash
docker save psycite:latest -o psycite.tar                                  # tú
docker load -i psycite.tar                                                 # quien la recibe
docker run -d -p 8081:8081 -e GEMINI_API_KEY=su_clave psycite:latest
```

| Endpoint | Qué hace |
|---|---|
| `GET /salud` | Comprueba que el servicio está arriba. |
| `POST /consultas` | Recibe `{"pregunta": "..."}` (3 a 500 caracteres) y un `contexto` opcional (ver abajo), y devuelve `respuesta` con citas `[n]` y `fuentes` con `titulo`, `doi`, `cita`, `locator`, `fragmento_id` y `alcance`. Responde 503 si falta el índice o la clave, o si se agotó la cuota. |
| `GET /publicaciones/{doi}/ficha` | Ficha de una publicación: 5 campos, cada uno con `valor` y `pagina` del PDF. 404 si el DOI no tiene ficha y 422 si no tiene formato de DOI. |

```bash
curl -s -X POST http://127.0.0.1:8001/consultas -H "Content-Type: application/json" \
     -d '{"pregunta": "¿Qué genes se usan para identificar pv. syringae por PCR?"}'
curl -s http://127.0.0.1:8001/publicaciones/10.3390/plants15040552/ficha
```

### Preguntar sobre una muestra: el campo `contexto`

`POST /consultas` acepta un `contexto` opcional, de hasta 2000 caracteres, con los datos de la muestra
sobre la que se pregunta. Está pensado para un chatbot junto al resultado de una clasificación de genoma:

```bash
curl -s -X POST http://127.0.0.1:8001/consultas -H "Content-Type: application/json" -d '{
  "pregunta": "¿Qué implica para mi muestra pertenecer a ese subgrupo?",
  "contexto": "Muestra psCL123: grupo PG2, subgrupo PG2d por PCR in silico. Hospedero de la referencia
               más cercana: Prunus avium. Cepa chilena más cercana: psA1M246 (98.97 % ANI)."
}'
```

Cómo se comporta:

- **No es una fuente.** Llega al prompt como un bloque `<muestra>` aparte del contexto recuperado, y el
  modelo tiene instruido no citarlo ni deducir de él nada que los fragmentos no digan. Toda afirmación
  sigue llevando su cita `[n]` de una publicación.
- **No cambia lo que se recupera.** La búsqueda en el índice usa solo la pregunta, para que el contexto no
  desvíe los fragmentos. El lado práctico de esto: una pregunta demasiado vaga ("¿y esto qué significa?")
  recupera mal, así que conviene que la pregunta mencione el tema ("subgrupo", "cobre", "hospedero") y el
  contexto aporte el caso concreto. Sin contexto, la misma pregunta vaga responde que no encuentra la
  información, que es lo correcto.
- **Se filtra igual que lo demás.** Si el contexto activa el filtro de inyección, se descarta el bloque y
  la pregunta se responde sin él; no se bloquea la consulta. Del contexto no se registra el texto, solo su
  largo.

### Registro de interacciones: `logs/interacciones/`

Cada petición a `POST /consultas` y `GET /publicaciones/{doi}/ficha` deja una línea JSON en
`logs/interacciones/AAAA-MM-DD.jsonl` (un archivo por día, en UTC). Dice quién preguntó, qué pasos se dieron
y cómo terminó:

```json
{"timestamp": "2026-12-14T23:30:26.191287+00:00", "session_id": "cliente_246", "trace_id": "trace-854e7dc0",
 "metodo": "POST", "endpoint": "/consultas", "entrada_len": 56, "entrada_hash": "575e6faa5050", "contexto_len": 12,
 "acciones": [
   {"herramienta": "filtro_inyeccion", "argumentos": {"objetivo": "pregunta"}, "observacion": "sin patrones"},
   {"herramienta": "filtro_inyeccion", "argumentos": {"objetivo": "contexto"}, "observacion": "sin patrones"},
   {"herramienta": "buscar_fragmentos", "argumentos": {"k": 4}, "observacion": "recuperados: lipps-gr-01, lipps-pp-03, shao-01, correa-09"},
   {"herramienta": "filtro_inyeccion", "argumentos": {"objetivo": "fragmentos"}, "observacion": "descartados: 0 de 4"},
   {"herramienta": "generar_respuesta", "argumentos": {"modelo": "gemini-3.5-flash-lite"}, "observacion": "tokens de entrada: 1277, de salida: 120"},
   {"herramienta": "verificar_citas", "argumentos": {}, "observacion": "citados: lipps-pp-03, shao-01"}],
 "resultado": "respondida", "estado": 200, "fuentes": ["lipps-pp-03", "shao-01"],
 "respuesta_len": 481, "respuesta_hash": "e01978dae12d", "duracion_ms": 1577.0, "simulado": false}
```

- **Sesión:** se toma del encabezado `X-Session-Id` (hasta 64 caracteres: letras, números, `_`, `-`, `.`).
  Sin encabezado, o con uno que no cumple, queda `"anonima"`.
- **Resultado:** `respondida`, `sin_informacion`, `bloqueada`, `no_disponible` (503), `entrada_invalida`
  (422), `encontrada` / `no_encontrada` (fichas) o `error_interno` (500).
- **Privacidad:** no se guarda el texto de la pregunta, del contexto ni de la respuesta, solo su largo y una
  huella (SHA-256 recortado). Con la huella se puede saber si dos consultas fueron iguales, sin leerlas.
- **`trace_id`:** cruza la línea con los logs de eventos de la consola.
- **Configuración:** `PSYCITE_LOGS=ruta` cambia la carpeta; `REGISTRAR_INTERACCIONES=0` lo desactiva. Si el
  archivo no se puede escribir, la petición responde igual.
- **Docker:** el compose monta `./logs` en el contenedor, así que los archivos quedan en el host.
- **Pruebas:** escriben en una carpeta temporal, no en `logs/`.

Para revisarlos, por ejemplo con `jq`:

```bash
jq -c 'select(.resultado == "bloqueada")' logs/interacciones/*.jsonl      # consultas bloqueadas
jq -r '.session_id' logs/interacciones/*.jsonl | sort | uniq -c           # consultas por sesión
```

## Agregar un paper

Tres pasos, con una persona en el medio:

```bash
python gestionar.py agregar paper.pdf                       # 1. propone metadatos, fragmentos y ficha
python gestionar.py revisar datos/pendientes/perez2025      # 2. después de editar, revalida (sin API)
python gestionar.py aprobar datos/pendientes/perez2025      # 3. indexa, agrega al corpus y guarda la ficha
```

1. **`agregar`** lee el PDF y, con Gemini, propone `metadatos.json`, `fragmentos.json` y `ficha.json` en
   `datos/pendientes/<clave>/`, junto con una copia del PDF y un `revision.md`. Son tres llamadas: una
   corta para los metadatos y dos con el artículo completo. No toca el corpus ni el índice. Si ya tienes
   los metadatos, pásalos con `--metadatos meta.json` (formato en [docs/ejemplos/metadatos.json](docs/ejemplos/metadatos.json)).
2. **Revisa** `revision.md` y corrige los JSON. Lo importante:
   - cada cifra lleva su denominador y su ámbito;
   - `limits` dice lo que el fragmento *no* permite afirmar. Es lo que impide que el sistema afirme más
     que la fuente, y el modelo a veces lo omite;
   - el valor de cada campo de la ficha dice lo mismo que su `evidencia`.
3. **`aprobar`** valida otra vez y, si todo cumple, indexa solo los fragmentos nuevos, los agrega al
   final de `chunks.jsonl`, guarda la ficha en `fichas.json`, copia el PDF a `CARPETA_PDF` y borra la
   carpeta pendiente. Si la indexación falla, no se escribe nada.

**Qué bloquea la aprobación:**

| Archivo | Qué no puede tener |
|---|---|
| Metadatos | Campos con `COMPLETAR` o un DOI que ya está en el corpus. |
| Fragmentos | Menos de 50 o más de 230 palabras; frases que remiten a otra parte del texto ("as mentioned above"); un texto sin el apellido del primer autor; ids o textos duplicados; o algo que active el filtro de inyección. |

Un paper sin DOI entra al corpus, pero queda sin ficha.

**Cómo se verifica la ficha:** cada campo trae una frase copiada textual del PDF (`evidencia`). El script
la busca en la página citada. Si está en otra página, corrige el número; si no aparece, deja un aviso.
`gemini-3.5-flash-lite` tiende a citar el resumen en vez de Métodos. Con
`MODELO_GENERACION=gemini-3.6-flash` en `.env` las fichas salen mejores, a mayor costo.

### Fichas de las publicaciones que ya están en el corpus

```bash
python gestionar.py fichas --pdfs ~/Documents/Psyringae_publicaciones   # solo las que no tienen ficha
python gestionar.py fichas --doi 10.3390/plants15040552 --rehacer       # rehace una
```

Cada PDF se encuentra por el nombre de archivo que registra su fuente en el corpus. Hoy hay 28 fichas:
todas las publicaciones con DOI. Scortichini 2003 no tiene DOI y la tabla de genomas no es un paper.
Revisa [datos/fichas/revision.md](datos/fichas/revision.md).

## Cómo funciona el RAG

`servicio/rag/` adapta piezas del Gate 2 del curso (`proyecto_core/src/Gate2`); cada módulo dice de qué
script viene cada función.

| Etapa | Archivo | Qué hace |
|---|---|---|
| Corpus | `corpus.py` | Lee y audita `chunks.jsonl` (ids, textos y fuentes). No hay splitter: cada fragmento ya es autocontenido y entra entero, con su `id` como id en Chroma. |
| Índice | `indice.py` | `gemini-embedding-001` (multilingüe: preguntas en español, corpus en inglés), Chroma en `datos/indice/`, lotes con reintentos ante 429. |
| Prompt | `seguridad.py` | Reglas en el mensaje de sistema, contexto entre `<contexto>`, filtro de inyección. Cada fragmento va como `[n] (cita) texto` y, si trae `limits`, con una línea `Alcance:` que el modelo debe respetar. El `contexto` de quien llama va aparte, entre `<muestra>`. |
| Consulta | `consulta.py` | Recupera 4 fragmentos, descarta los sospechosos, genera con `gemini-3.5-flash-lite` y renumera las citas para que `[n]` sea el elemento n de `fuentes`. |
| Pruebas | `simulado.py` | Con `RAG_SIMULADO=1`, embeddings léxicos y un modelo extractivo, sin API. |

Los logs son JSON de una línea con `trace_id`, sin el texto de la pregunta ni de la respuesta. Para
guardarlos además en un archivo: `RAG_LOGS=logs/rag.jsonl`.

## Pruebas

```bash
python -m pytest -q                                          # todo, en modo simulado (sin API ni costo)
PRUEBAS_REALES=1 python -m pytest tests/test_aceptacion.py   # criterios de aceptación con Gemini real
python gestionar.py probar                                   # casos contra el servicio en marcha
```

`gestionar.py probar` ejecuta la tabla de [tests/casos.py](tests/casos.py) contra el servicio en marcha y
escribe [docs/registro_pruebas.md](docs/registro_pruebas.md). Necesita el servicio arrancado en otra
terminal. Para no gastar cuota, arráncalo con `RAG_SIMULADO=1 uvicorn servicio.main:app --port 8001`. Para otro
puerto: `python gestionar.py probar http://127.0.0.1:PUERTO`.

### Probar a mano con Postman

[docs/psyringae.postman_collection.json](docs/psyringae.postman_collection.json) trae las 18 peticiones
de la API ya armadas, cada una con sus comprobaciones en la pestaña *Tests*, así que *Run collection* las
ejecuta todas. En Postman: **File → Import** y elige el archivo. La variable `base` apunta a
`http://127.0.0.1:8001`.

La colección se genera con `python3 docs/gen_postman.py`, que tiene la tabla de casos: edítala ahí y
vuelve a generarla, en vez de cambiar el JSON a mano.

## Cierre del Gate 3 (curso)

La carpeta `gate3/` no es parte del servicio: genera y comprueba la evidencia de la entrega del curso. Se
ejecuta desde la raíz. Cada comando termina con "N de M comprobaciones cumplidas" (o solo un código de
salida) y sale con 0 si todo cumple.

```bash
python -m gate3.verificar                           # puntaje del Gate sin Docker: resultado PROVISIONAL
python -m gate3.verificar --con-docker --escribir   # con el contenedor; guarda docs/gate3.md

python -m gate3.riesgos --comprobar         # docs/matriz_riesgos.md al día (--escribir la regenera)
python -m gate3.matriz_pruebas --comprobar  # docs/matriz_pruebas.md al día (--escribir la regenera)
python -m gate3.medir_guion                 # el guion docs/defensa.md: tiempo, cifras e identificadores
python -m gate3.ensayo_demo                 # ensaya la demo: dos servicios (8091 y 8092), 7 pasos
python -m gate3.ensayo_demo --respaldo      # además reescribe docs/demo_respaldo.md
python -m gate3.ensayo_demo --comprobar     # el respaldo sigue al día
python -m gate3.probar_en_frio              # clona lo confirmado en git y prueba el clon sin .env (8093)
python -m gate3.verificar_entrega readme    # también ficha, decisiones, transferencia, dockerfile, compose
python -m gate3.verificar_docker stack      # también ejecucion y registro (contenedor arriba)
```

`gate3.verificar` no repite comprobaciones: ejecuta las de arriba y pytest, las agrupa por criterio según
[gate3/rubrica.py](gate3/rubrica.py) y decide APRUEBA (salida 0), NO APRUEBA (1) o PROVISIONAL (2). Con
`--con-docker` maneja el contenedor solo (debe estar apagado al empezar), gasta unas pocas consultas a Gemini
con la clave de `.env` y reescribe [docs/registro_pruebas.md](docs/registro_pruebas.md). El último informe
está en [docs/gate3.md](docs/gate3.md).
