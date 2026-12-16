# Informe del Gate 3

Generado con `python -m gate3.verificar --con-docker --escribir`. No editar a mano.

Fecha: 2026-12-16
Modo: con Docker
Huella de la evidencia: db3d88fcf17c
Puntaje: 100.0 de 100 (umbral 60)
Nota: 7.0 (escala 1 a 7; 60 puntos dan 4.0)
Resultado: APRUEBA (puntaje de al menos 60 y nada que falle)

## Criterios

| ID | Criterio | Peso | Puntos | Evidencia |
|----|----------|------|--------|-----------|
| C1 | Problema, requerimientos y arquitectura | 10 | 10.0 | ficha 6/6, decisiones 5/5 |
| C2 | Funcionamiento end-to-end | 25 | 25.0 | frio 5/5, demo 8/8, stack 6/6, ejecucion 4/4 |
| C3 | Integracion IA, orquestacion y RAG | 15 | 15.0 | mitigaciones 10/10, ia 24/24 |
| C4 | Backend FastAPI y Docker | 15 | 15.0 | servicio 36/36, api_md 1/1, dockerfile 7/7, compose 7/7 |
| C5 | QA, pruebas y evaluacion de calidad | 10 | 10.0 | pytest 120/120, matriz 1/1, parciales 50/50 |
| C6 | Seguridad, riesgos y trazabilidad | 10 | 10.0 | riesgos 1/1, secretos 2/2, registro 4/4 |
| C7 | Documentacion tecnica | 5 | 5.0 | readme 8/8, transferencia 6/6 |
| C8 | Demo y defensa tecnica | 10 | 10.0 | guion 9/9, demo 8/8, respaldo 8/8 |

## Fuentes

| Fuente | Orden | Cumplidas |
|--------|-------|-----------|
| ficha | `python -m gate3.verificar_entrega ficha` | 6 de 6 |
| decisiones | `python -m gate3.verificar_entrega decisiones` | 5 de 5 |
| frio | `python -m gate3.probar_en_frio` | 5 de 5 |
| demo | `python -m gate3.ensayo_demo` | 8 de 8 |
| respaldo | `python -m gate3.ensayo_demo --comprobar` | 8 de 8 |
| mitigaciones | `python -m pytest -q -p no:cacheprovider tests/test_seguridad.py tests/test_limitaciones.py` | 10 de 10 |
| ia | `python -m pytest -q -p no:cacheprovider tests/test_rag.py tests/test_papers.py` | 24 de 24 |
| servicio | `python -m pytest -q -p no:cacheprovider tests/test_api.py tests/test_aceptacion.py tests/test_interacciones.py` | 36 de 36 |
| api_md | `python docs/gen_postman.py --comprobar` | 1 de 1 |
| dockerfile | `python -m gate3.verificar_entrega dockerfile` | 7 de 7 |
| compose | `python -m gate3.verificar_entrega compose` | 7 de 7 |
| pytest | `python -m pytest -q -p no:cacheprovider` | 120 de 120 |
| matriz | `python -m gate3.matriz_pruebas --comprobar` | 1 de 1 |
| parciales | `python -m pytest -q -p no:cacheprovider tests/gate3` | 50 de 50 |
| riesgos | `python -m gate3.riesgos --comprobar` | 1 de 1 |
| secretos | `python -m pytest -q -p no:cacheprovider tests/test_seguridad.py -k r05 or r11` | 2 de 2 |
| readme | `python -m gate3.verificar_entrega readme` | 8 de 8 |
| transferencia | `python -m gate3.verificar_entrega transferencia` | 6 de 6 |
| guion | `python -m gate3.medir_guion` | 9 de 9 |
| stack | `python -m gate3.verificar_docker stack` | 6 de 6 |
| ejecucion | `python -m gate3.verificar_docker ejecucion` | 4 de 4 |
| registro | `python -m gate3.verificar_docker registro` | 4 de 4 |

## No compensables

| ID | Criterio | Estado |
|----|----------|--------|
| NC-1 | La solucion se ejecuta de punta a punta en el entorno contenerizado | cumple |
| NC-2 | El servicio expone endpoints funcionales y validados | cumple |
| NC-3 | La demo se ejecuta en vivo sobre la solucion construida, no sobre material grabado | lo confirma el evaluador |
| NC-4 | Sin credenciales ni datos reales en el repositorio ni en el corpus | cumple |

## Lo que confirma el evaluador

| ID | Que confirma |
|----|--------------|
| NC-3 | Que la demostracion corra en vivo, en la defensa. |
| NC-4 | Que el corpus sea aceptable: son publicaciones cientificas reales de acceso abierto, sin datos personales ni de clientes, no datos simulados (LIM-05). |

## Entregables

| Entregable | Archivos |
|------------|----------|
| Codigo y contenedor | Dockerfile, docker-compose.yml, servicio/main.py |
| README tecnico | README.md |
| Matrices de prueba y riesgo | docs/matriz_pruebas.md, docs/matriz_riesgos.md |
| Demo en vivo | gate3/ensayo_demo.py, docs/demo_respaldo.md |
| Presentacion ejecutiva | docs/defensa.md |

## Lo que este informe no demuestra

- Que la presentacion se haya construido: solo se mide el guion.
- Que el tiempo de la demo sea el de una persona real: es una estimacion con 130 palabras por minuto.
- Que las respuestas sean ciertas: las pruebas miran el estado, las citas y la forma, no si el fragmento citado respalda lo que se afirma (LIM-02).
- Que el servicio se instale en otra maquina: la prueba en frio clona el repositorio pero usa las dependencias ya instaladas.
- Que los criterios no compensables sean los definitivos: son una propuesta del equipo de diseno instruccional que el validador debe confirmar.
- Lo que solo confirma el evaluador (ver la seccion anterior).
- Lo que viva en el contenedor, si el modo fue sin Docker.
