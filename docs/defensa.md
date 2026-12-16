# Guion de la defensa técnica

Duración: 8 minutos, más las preguntas. Se habla a 130 palabras por minuto; la demo se hace, no se lee.
Se mide con `python -m gate3.medir_guion`.

## 1. Problema (1 min)

Un investigador que identifica Pseudomonas syringae, el agente del cáncer bacteriano del cerezo, revisa
a mano unas diez publicaciones por semana. Tarda cerca de cuarenta minutos en cada una para encontrar el
método de identificación, el hospedero y el resultado, y dos lecturas del mismo artículo no siempre
extraen lo mismo. PsyCite responde una pregunta sobre esa literatura en segundos, citando la publicación
de cada afirmación. Lo que más pesa del requisito no es la velocidad: es que no invente. Si el corpus no
lo dice, responde que no lo encuentra. El alcance es acotado: 89 fragmentos de 29 publicaciones de
acceso abierto, y cita la publicación, pero todavía no la página del PDF.

## 2. Arquitectura (2 min)

Es una API con FastAPI y tres operaciones: salud, consultas y la ficha de una publicación. Corre en
Docker, y PsyTyper, el clasificador de genomas, la consulta desde su chat. Una pregunta pasa por cinco
pasos. Primero, un filtro de inyección la bloquea antes de gastar nada (D-09). Segundo, Gemini la
convierte en un vector y Chroma recupera los cuatro fragmentos más cercanos, porque las preguntas llegan en
español y el corpus está en inglés (D-01). Tercero, se descartan los fragmentos contaminados. Cuarto,
Gemini redacta con citas y respetando el alcance de cada fragmento. Quinto, solo quedan las citas que
apuntan a un fragmento entregado, y si no queda ninguna, responde que no encuentra la información (D-04).
El contexto de la muestra que manda PsyTyper enfoca la respuesta, pero no entra en la búsqueda (D-05).
Sin clave o sin cuota, el servicio responde 503 en vez de contestar con otro modelo (D-02). Los papers
nuevos no entran por la API: los propone Gemini y una persona los aprueba (D-06). Los registros guardan
huellas, nunca el texto (D-08). El índice va dentro de la imagen, así que un clon solo necesita su
clave (D-10). En total hay 120 pruebas automáticas.

## 3. Riesgos y límites (2 min)

La matriz tiene 12 riesgos. Dos siguen altos aunque tienen mitigación, y empiezo por ellos. R-02, una
respuesta con algo que el corpus no respalda: compruebo que cada cita exista, no que el fragmento
respalde la afirmación (LIM-02), y las fuentes no traen la página (LIM-03). Además, el tiempo y la
precisión sobre un conjunto de preguntas de prueba no se midieron (LIM-08). R-01, la inyección de
prompt: el filtro bloquea los ataques que probé, pero en una revisión ocho de diez reformulaciones lo
evadieron, con sinónimos, portugués o caracteres invisibles (LIM-01). Lo contiene que sin cita no hay
respuesta y que el modelo no tiene herramientas ni datos privados. Dos riesgos quedaron aceptados: una
pregunta vaga recupera mal (R-09, LIM-06) y la API no tiene autenticación (R-12, LIM-07). Y una
declaración: el corpus es literatura real de acceso abierto, no datos simulados, aunque sin datos
personales (LIM-05). En total son 10 limitaciones declaradas, cada una con su origen y lo que se decidió.

## 4. Demo (2 min)

- PASO-1 Servicio vivo
- PASO-2 Una respuesta con su fuente
- PASO-3 La ficha de una publicación
- PASO-4 Un error uniforme
- PASO-5 Un ataque rechazado
- PASO-6 Una limitación a la vista
- PASO-7 Una falla honesta sin modelo

## 5. Cierre (1 min)

Lo que entrego funciona de punta a punta en un contenedor, está probado y dice con claridad lo que no
hace. Con una semana más, haría primero el conjunto de diez preguntas con su respuesta conocida, para
medir el tiempo y la precisión que prometí y no medí, y guardaría la página de cada fragmento para cumplir
del todo la cita al PDF. Lo que no cambiaría es la regla de que sin una cita válida el sistema diga que
no lo encuentra, en vez de responder algo que suena bien. Quedo abierto a preguntas: cada decisión está
en el registro de decisiones con sus alternativas y su costo.

## Diapositivas

| N | Sección | Qué muestra |
|---|---------|-------------|
| 1 | Problema | Diez publicaciones por semana y cuarenta minutos cada una |
| 2 | Arquitectura | El diagrama de flujo: los cinco pasos de una pregunta |
| 3 | Arquitectura | Las decisiones citadas y lo que cuesta cada una |
| 4 | Riesgos | Los dos riesgos altos y sus limitaciones |
| 5 | Demo | Siete pasos en la terminal |
| 6 | Cierre | Qué sigue y preguntas |
