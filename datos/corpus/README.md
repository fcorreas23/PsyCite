# Corpus RAG — *Pseudomonas syringae*

Corpus de afirmaciones atómicas sobre el complejo de *Pseudomonas syringae*, armado para responder consultas por recuperación. Versión `psyringae-v1`, 2026-12-02.

**89 fragmentos** a partir de 29 publicaciones y de la tabla de 220 genomas `GENOMES_PSEUDOMONAS_COMPLEX.tsv`. Los 82 primeros se armaron a mano (8.446 palabras, mediana de 102 por fragmento); los de Berge et al. (2014) se agregaron con `gestionar.py agregar`.

## Archivos

`chunks.jsonl` es **el corpus**: un fragmento por línea, JSON válido, listo para indexar. Es la única
fuente: los papers nuevos se agregan al final con `python gestionar.py aprobar` (ver el README de la raíz),
y `python gestionar.py indexar` lo indexa completo. Se puede editar a mano una línea si hace falta
corregir un fragmento; después hay que reindexar.

El corpus original (82 fragmentos) se armó a mano a partir de las 28 publicaciones y la tabla de genomas;
el generador que se usó para eso está en el historial de git (commit `8ef6c81` y anteriores).

## Principios de diseño

Cada fragmento cumple cuatro reglas, que `servicio/papers/fragmentos.py` verifica para todo paper nuevo:

1. **Autocontenido.** Se entiende solo, sin el fragmento anterior ni el documento completo. Nada de "como se dijo antes", "ver arriba" o "en la sección previa": la validación rechaza esas expresiones.
2. **La cita va dentro del texto recuperable.** El apellido del primer autor y el año aparecen en el cuerpo del fragmento, no solo en los metadatos, para que el modelo que genera la respuesta pueda atribuir sin depender de que el pipeline le pase los metadatos. La validación falla si el apellido no está en el texto.
3. **Las cifras viajan con su afirmación.** Si un fragmento dice que una proporción es del 97%, el denominador, el método y el ámbito están en el mismo fragmento. Nunca se separa un número de su contexto.
4. **Tamaño parejo.** Entre 50 y 230 palabras. Suficiente para que la afirmación sea completa, corto para que la recuperación sea precisa.

## Esquema de `chunks.jsonl`

```
id                  identificador estable, p. ej. "correa-07", "synth-04"
text                el fragmento (el campo que se indexa y se embebe)
n_words             largo en palabras
claim_type          finding | method | definition | caveat | synthesis | data
evidence_type       genomic | phenotypic | functional | in-silico | field | dataset | review
topics              lista de temas, p. ej. ["copper resistance","plasmids"]
phylogroups         lista, p. ej. ["PG2","PG2d"]  (vacía si no aplica)
hosts               lista de hospederos o fuentes
limits              advertencia sobre el alcance de la afirmación, o null
source              fuente principal: key, cite, authors, year, title, journal,
                    locator, doi, type, in_collection, file, reference
supporting_sources  fuentes adicionales citadas en el fragmento (lista, puede estar vacía)
corpus              "psyringae-v1"
```

### Cómo usar los metadatos

- **`limits` es la razón de ser de este corpus.** 18 de los 82 fragmentos lo traen. Dice, por ejemplo, que la presencia de un clúster biosintético no demuestra producción de la toxina, o que una cifra de prevalencia vale solo para la región muestreada. **Conviene pasarlo al prompt junto con `text`**, no descartarlo: es lo que evita que el sistema afirme más de lo que dice la fuente.
- **`claim_type`** permite filtrar o ponderar. Los `finding` son resultados de un trabajo; los `synthesis` cruzan varias fuentes; los `caveat` son advertencias metodológicas; los `data` son recuentos de la tabla de genomas; los `definition` son conceptos.
- **`evidence_type`** distingue el nivel de evidencia. Para una pregunta del tipo "¿produce esta cepa syringomicina?", un fragmento `phenotypic` o `functional` vale más que uno `genomic`.
- **`phylogroups` y `hosts`** sirven como filtros de metadatos antes de la búsqueda vectorial, útiles en consultas como "efectores en PG2d" o "canker en cerezo".

## Lo que este corpus no cubre

El vacío sobre Berge et al. (2014), que definían el marco de 13 filogrupos, se cerró al incorporar ese
paper al corpus; `gap-01` todavía lo menciona. Los demás siguen abiertos.

El fragmento `gap-01` lo declara de forma recuperable, para que una consulta sobre esos temas devuelva la advertencia en vez de nada o, peor, una respuesta inventada a partir de material tangencial:

- Arquitectura estructural de las proteínas de nucleación de hielo: motivos repetidos, variación en número de repetidos, dominios terminales, clases A/B/C.
- Relación entre la arquitectura de secuencia de las INP y la temperatura de nucleación medida.
- Genómica y aptitud epífita de la cepa B728a.
- Dos cifras que aparecían en borradores anteriores sin fuente recuperable: 139 mecanismos de defensa en 587 genomas (estudio de 2026), y 47,5% de resistencia a cobre en una población de Pss de California.

Si el RAG va a responder sobre nucleación de hielo a nivel de proteína, hay que incorporar literatura primaria que hoy no está en la colección.

## Advertencias para el armado del índice

- **La tabla de genomas conviene consultarla, no recuperarla.** Los 7 fragmentos `genometable-*` resumen lo que se puede decir en prosa (recuentos por filogrupo, hospederos, sesgo de muestreo), pero una pregunta como "¿qué accession tiene la cepa X?" o "cuántos genomas de PG3 vienen de *Prunus domestica*" se responde mejor consultando el TSV con SQL o pandas que recuperando texto. Vale la pena darle al sistema una herramienta de consulta sobre `GENOMES_PSEUDOMONAS_COMPLEX.tsv` además del índice vectorial.
- **Los fragmentos `synth-*` cruzan fuentes a propósito** y por eso comparten vocabulario con los fragmentos primarios que resumen. Si la recuperación devuelve resultados redundantes, conviene bajar su peso o recuperarlos solo cuando la consulta es comparativa.
- **Los dos reviews en Markdown de la carpeta superior quedan como capa de síntesis para lectura humana, no como corpus.** Su contenido ya está acá en forma atómica; indexarlos además duplicaría todo y competiría en la recuperación.
- Los fragmentos están en inglés, igual que las fuentes, aunque las consultas sean en español. Si el modelo de embeddings no es multilingüe, conviene traducir la consulta o usar un modelo que sí lo sea.

## Trazabilidad

Todo fragmento proviene del PDF o del TSV indicado en `source.file`, todos en `Psyringae_publicaciones/`. Los metadatos bibliográficos (revista, volumen, páginas, DOI) se verificaron contra cada PDF. Dos observaciones que surgieron de esa verificación: Correa et al. es **2026** (*Plants* 15, 552; publicado el 10 de febrero de 2026), y Lipps y Samac es **2022** (*Mol Plant Pathol* 23, 3–15) aunque el PDF se descargó con año 2021.
