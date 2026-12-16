"""Calcula el puntaje del Gate 3 con la evidencia del proyecto.

Uso:
    python -m gate3.verificar                 # sin Docker: provisional
    python -m gate3.verificar --con-docker    # también lo que vive en el contenedor
    python -m gate3.verificar --escribir      # guarda docs/gate3.md

Se ejecuta desde la raíz del repositorio. No repite ninguna comprobación: ejecuta las que ya existen
(pytest, gate3/riesgos.py, gate3/matriz_pruebas.py, gate3/medir_guion.py, gate3/ensayo_demo.py, gate3/probar_en_frio.py,
gate3/verificar_entrega.py, gate3/verificar_docker.py, docs/gen_postman.py), lee cuántas cumplieron y las agrupa por
criterio según gate3/rubrica.py.

Con --con-docker, el propio verificador maneja el contenedor: parte con todo apagado, la fuente "stack"
levanta y apaga la solución, y se vuelve a levantar para "ejecucion" y "registro". Al terminar deja todo
apagado. "ejecucion" usa la clave de .env (unas pocas consultas a Gemini) y reescribe
docs/registro_pruebas.md.
"""
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path

from gate3.rubrica import CRITERIOS, ENTREGABLES, NO_COMPENSABLES, UMBRAL

INFORME = Path("docs/gate3.md")
TOPE_DE_UNA_FUENTE = 300
PY = sys.executable
PYTEST = [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
IA = ["tests/test_rag.py", "tests/test_papers.py"]
MITIGACIONES = ["tests/test_seguridad.py", "tests/test_limitaciones.py"]
SERVICIO = ["tests/test_api.py", "tests/test_aceptacion.py", "tests/test_interacciones.py"]
# fuente -> (orden, requiere Docker). El orden importa con Docker: "stack" apaga y las dos siguientes
# necesitan la solución arriba.
FUENTES = {
    "ficha": ([PY, "-m", "gate3.verificar_entrega", "ficha"], False),
    "decisiones": ([PY, "-m", "gate3.verificar_entrega", "decisiones"], False),
    "frio": ([PY, "-m", "gate3.probar_en_frio"], False),
    "demo": ([PY, "-m", "gate3.ensayo_demo"], False),
    "respaldo": ([PY, "-m", "gate3.ensayo_demo", "--comprobar"], False),
    "mitigaciones": ([*PYTEST, *MITIGACIONES], False),
    "ia": ([*PYTEST, *IA], False),
    "servicio": ([*PYTEST, *SERVICIO], False),
    "api_md": ([PY, "docs/gen_postman.py", "--comprobar"], False),
    "dockerfile": ([PY, "-m", "gate3.verificar_entrega", "dockerfile"], False),
    "compose": ([PY, "-m", "gate3.verificar_entrega", "compose"], False),
    "pytest": ([*PYTEST], False),
    "matriz": ([PY, "-m", "gate3.matriz_pruebas", "--comprobar"], False),
    "parciales": ([*PYTEST, "tests/gate3"], False),
    "riesgos": ([PY, "-m", "gate3.riesgos", "--comprobar"], False),
    "secretos": ([*PYTEST, "tests/test_seguridad.py", "-k", "r05 or r11"], False),
    "readme": ([PY, "-m", "gate3.verificar_entrega", "readme"], False),
    "transferencia": ([PY, "-m", "gate3.verificar_entrega", "transferencia"], False),
    "guion": ([PY, "-m", "gate3.medir_guion"], False),
    "stack": ([PY, "-m", "gate3.verificar_docker", "stack"], True),
    "ejecucion": ([PY, "-m", "gate3.verificar_docker", "ejecucion"], True),
    "registro": ([PY, "-m", "gate3.verificar_docker", "registro"], True),
}
LIMITES_DEL_INFORME = [
    "Que la presentacion se haya construido: solo se mide el guion.",
    "Que el tiempo de la demo sea el de una persona real: es una estimacion con 130 palabras por minuto.",
    "Que las respuestas sean ciertas: las pruebas miran el estado, las citas y la forma, no si el "
    "fragmento citado respalda lo que se afirma (LIM-02).",
    "Que el servicio se instale en otra maquina: la prueba en frio clona el repositorio pero usa las "
    "dependencias ya instaladas.",
    "Que los criterios no compensables sean los definitivos: son una propuesta del equipo de diseno "
    "instruccional que el validador debe confirmar.",
    "Lo que solo confirma el evaluador (ver la seccion anterior).",
    "Lo que viva en el contenedor, si el modo fue sin Docker.",
]
CUMPLIDAS = re.compile(r"(\d+) de (\d+) (?:comprobaciones|reglas|pasos)")


def cifras_de_pytest(salida):
    cuentas = {}
    for clave in ("passed", "failed", "error"):
        hallados = re.findall(rf"(\d+) {clave}", salida)
        cuentas[clave] = sum(int(n) for n in hallados)
    return cuentas["passed"], sum(cuentas.values())


def leer_cifras(salida, codigo, es_pytest=False):
    """(cumplidas, total) de lo que imprime un verificador."""
    if es_pytest:
        cumplidas, total = cifras_de_pytest(salida)
        if total:
            return cumplidas, total
    vistas = CUMPLIDAS.findall(salida)
    if vistas:
        cumplidas, total = map(int, vistas[-1])
        if codigo != 0 and cumplidas == total:
            total += 1  # algo fallo despues de la cuenta
        return cumplidas, total
    return (1, 1) if codigo == 0 else (0, 1)


def primera_causa(salida, codigo):
    """La primera línea que explica un fallo, ya sin sangrías."""
    lineas = salida.splitlines()
    for i, linea in enumerate(lineas):
        if linea.startswith(("FALLA", "FAILED")):
            causa = [linea.split(" ", 1)[1].strip()]
            for siguiente in lineas[i + 1:]:
                if not siguiente.startswith("    "):
                    break
                causa.append(siguiente.strip())
            return " ".join(causa)
    utiles = [l.strip() for l in lineas if l.strip()]
    return utiles[-1] if codigo != 0 and utiles else ""


def correr_fuente(nombre):
    """(cumplidas, total, causa del primer fallo o cadena vacía)."""
    orden, _ = FUENTES[nombre]
    try:
        r = subprocess.run(
            orden, capture_output=True, text=True, encoding="utf-8", errors="replace",
            env={**os.environ, "PYTHONUTF8": "1"}, timeout=TOPE_DE_UNA_FUENTE,
        )
    except subprocess.TimeoutExpired:
        return 0, 1, f"tardo mas de {TOPE_DE_UNA_FUENTE} s"
    salida = r.stdout + r.stderr
    cumplidas, total = leer_cifras(salida, r.returncode, "pytest" in orden)
    causa = primera_causa(salida, r.returncode)
    return cumplidas, total, causa if cumplidas != total else ""


def puntuar(resultados):
    """[(criterio, puntos, evidencia)] con la media por fuente."""
    filas = []
    for c in CRITERIOS:
        usadas = [f for f in c["fuentes"] if f in resultados]
        if not usadas:
            filas.append((c, 0.0, "sin evidencia"))
            continue
        fracciones = [resultados[f][0] / resultados[f][1] for f in usadas]
        puntos = c["peso"] * sum(fracciones) / len(fracciones)
        evidencia = ", ".join(f"{f} {resultados[f][0]}/{resultados[f][1]}" for f in usadas)
        filas.append((c, puntos, evidencia))
    return filas


def no_compensables_que_fallan(resultados):
    fallan = []
    for nc in NO_COMPENSABLES:
        if not nc["fuentes"]:
            continue  # solo lo confirma el evaluador
        usadas = [f for f in nc["fuentes"] if f in resultados]
        rotas = [f for f in usadas if resultados[f][0] != resultados[f][1]]
        if not usadas:
            fallan.append((nc, "sin evidencia"))
        elif rotas:
            fallan.append((nc, "falla " + ", ".join(rotas)))
    return fallan


def decidir(puntaje, fallan, omitidas):
    if fallan:
        return "NO APRUEBA", "un criterio no compensable falla"
    if puntaje < UMBRAL:
        return "NO APRUEBA", f"el puntaje no llega a {UMBRAL}"
    if omitidas:
        return "PROVISIONAL", "faltan las comprobaciones con Docker: " + ", ".join(omitidas)
    return "APRUEBA", f"puntaje de al menos {UMBRAL} y nada que falle"


def nota(puntaje):
    """Nota de 1,0 a 7,0 con 60 % de exigencia: UMBRAL puntos dan 4,0."""
    if puntaje < UMBRAL:
        return 1.0 + 3.0 * puntaje / UMBRAL
    return 4.0 + 3.0 * (puntaje - UMBRAL) / (100 - UMBRAL)


def confirma_el_evaluador():
    """[(id, qué confirma)] de lo que ningún programa puede comprobar."""
    return [(nc["id"], nc["evaluador"]) for nc in NO_COMPENSABLES if "evaluador" in nc]


def entregables_que_faltan():
    faltan = []
    for nombre, archivos in ENTREGABLES:
        ausentes = [a for a in archivos if not Path(a).is_file()]
        if ausentes:
            faltan.append((nombre, ausentes))
    return faltan


def huella(resultados):
    texto = json.dumps(resultados, sort_keys=True)
    return hashlib.sha256(texto.encode()).hexdigest()[:12]


def informe(modo, resultados, filas, puntaje, fallan, veredicto):
    rotos = {nc["id"]: motivo for nc, motivo in fallan}
    lineas = [
        "# Informe del Gate 3", "",
        "Generado con `python -m gate3.verificar"
        + (" --con-docker" if modo == "con Docker" else "") + " --escribir`. No editar a mano.", "",
        f"Fecha: {datetime.date.today().isoformat()}",
        f"Modo: {modo}",
        f"Huella de la evidencia: {huella(resultados)}",
        f"Puntaje: {puntaje:.1f} de 100 (umbral {UMBRAL})",
        f"Nota: {nota(puntaje):.1f} (escala 1 a 7; {UMBRAL} puntos dan 4.0)",
        f"Resultado: {veredicto[0]} ({veredicto[1]})", "",
        "## Criterios", "",
        "| ID | Criterio | Peso | Puntos | Evidencia |",
        "|----|----------|------|--------|-----------|",
    ]
    for c, puntos, evidencia in filas:
        lineas.append(f"| {c['id']} | {c['nombre']} | {c['peso']} | {puntos:.1f} | {evidencia} |")
    lineas += ["", "## Fuentes", "", "| Fuente | Orden | Cumplidas |", "|--------|-------|-----------|"]
    for nombre, (orden, _) in FUENTES.items():
        comando = " ".join(["python", *orden[1:]]).replace("|", "/")
        cuenta = f"{resultados[nombre][0]} de {resultados[nombre][1]}" if nombre in resultados else "omitida"
        lineas.append(f"| {nombre} | `{comando}` | {cuenta} |")
    lineas += ["", "## No compensables", "", "| ID | Criterio | Estado |", "|----|----------|--------|"]
    for nc in NO_COMPENSABLES:
        sin_programa = "cumple" if nc["fuentes"] else "lo confirma el evaluador"
        estado = rotos.get(nc["id"], sin_programa)
        lineas.append(f"| {nc['id']} | {nc['nombre']} | {estado} |")
    lineas += ["", "## Lo que confirma el evaluador", "", "| ID | Que confirma |", "|----|--------------|"]
    for id_, que in confirma_el_evaluador():
        lineas.append(f"| {id_} | {que} |")
    lineas += ["", "## Entregables", "", "| Entregable | Archivos |", "|------------|----------|"]
    for nombre, archivos in ENTREGABLES:
        lineas.append(f"| {nombre} | {', '.join(archivos)} |")
    lineas += ["", "## Lo que este informe no demuestra", ""]
    lineas += [f"- {limite}" for limite in LIMITES_DEL_INFORME]
    return "\n".join(lineas) + "\n"


def imprimir(marca, nombre, detalle):
    print(textwrap.fill(f"{marca} {nombre} {detalle}", 70, subsequent_indent="      "))


def bajar():
    subprocess.run(["docker", "compose", "down"], capture_output=True, text=True, encoding="utf-8",
                   errors="replace")


def levantar():
    """Vuelve a levantar la solución; devuelve la causa si no pudo."""
    r = subprocess.run(
        ["docker", "compose", "up", "-d", "--build", "--wait", "--wait-timeout", "180"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if r.returncode == 0:
        return ""
    lineas = [x for x in (r.stdout + r.stderr).splitlines() if x.strip()]
    return lineas[-1][:150] if lineas else "sin mensaje"


def correr_todas(con_docker):
    resultados, omitidas = {}, []
    if con_docker:
        bajar()
    try:
        _correr(con_docker, resultados, omitidas)
    finally:
        if con_docker:
            bajar()
    return resultados, omitidas


def _correr(con_docker, resultados, omitidas):
    for nombre, (_, docker) in FUENTES.items():
        if docker and not con_docker:
            omitidas.append(nombre)
            imprimir("OMITE", nombre, "-> requiere Docker")
            continue
        cumplidas, total, causa = correr_fuente(nombre)
        resultados[nombre] = (cumplidas, total)
        marca = "PASA " if cumplidas == total else "FALLA"
        detalle = f"-> {cumplidas} de {total}"
        if causa:
            detalle += f": {causa}"
        imprimir(marca, nombre, detalle)
        if con_docker and nombre == "stack":
            causa = levantar()
            if causa:
                imprimir("FALLA", "levantar", "-> " + causa)


def main(argumentos):
    # La consola de Windows no escribe todos los caracteres.
    sys.stdout.reconfigure(errors="replace")
    con_docker = "--con-docker" in argumentos
    faltan = entregables_que_faltan()
    if faltan:
        for nombre, ausentes in faltan:
            imprimir("FALTA", nombre, "-> " + ", ".join(ausentes))
        print(f"\n{len(faltan)} de {len(ENTREGABLES)} entregables incompletos: no hay nada que evaluar")
        return 1
    resultados, omitidas = correr_todas(con_docker)
    filas = puntuar(resultados)
    puntaje = sum(p for _, p, _ in filas)
    print()
    for c, puntos, _ in filas:
        print(f"{c['id']} {c['nombre']:<40} {puntos:>4.1f} / {c['peso']}")
    print(f"\nPuntaje: {puntaje:.1f} de 100 (umbral {UMBRAL})")
    print(f"Nota: {nota(puntaje):.1f} (escala 1 a 7; {UMBRAL} puntos dan 4.0)")
    fallan = no_compensables_que_fallan(resultados)
    rotos = {nc["id"]: motivo for nc, motivo in fallan}
    for nc in NO_COMPENSABLES:
        if not nc["fuentes"]:
            continue
        motivo = rotos.get(nc["id"])
        detalle = nc["nombre"] + (f" -> {motivo}" if motivo else "")
        imprimir("FALLA" if motivo else "PASA ", nc["id"], detalle)
    for id_, que in confirma_el_evaluador():
        imprimir("EVALUA", id_, "-> " + que)
    veredicto = decidir(puntaje, fallan, omitidas)
    print()
    imprimir("Resultado:", veredicto[0], f"({veredicto[1]})")
    if "--escribir" in argumentos:
        modo = "con Docker" if con_docker else "sin Docker"
        INFORME.write_text(informe(modo, resultados, filas, puntaje, fallan, veredicto), encoding="utf-8")
        print(f"escrito {INFORME}")
    return {"APRUEBA": 0, "PROVISIONAL": 2}.get(veredicto[0], 1)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
