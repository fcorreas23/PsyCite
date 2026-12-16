"""Mide el guion de la defensa técnica (docs/defensa.md) contra el proyecto.

Uso:
    python -m gate3.medir_guion

Se ejecuta desde la raíz del repositorio. Termina con código 0 solo si se cumplen todas las reglas:
    GUION-1 secciones y tiempo     las cinco partes, en orden, suman 8 minutos.
    GUION-2 palabras               lo que se dice en cada parte cabe a 130 palabras por minuto.
    GUION-3 identificadores        cada R-, D- y LIM- citado existe; la arquitectura cita decisiones y los
                                   riesgos citan riesgos y limitaciones.
    GUION-4 riesgos mayores        la parte de riesgos nombra los de mayor riesgo residual.
    GUION-5 cifras                 las cifras («81 pruebas», «12 riesgos», «29 publicaciones»...) son las reales.
    GUION-6 tecnologías            cada tecnología nombrada está en el código o la configuración.
    GUION-7 diapositivas           de 1 a 8 diapositivas, y al menos una por parte.
    GUION-8 demo                   la sección Demo lista los mismos pasos que gate3/ensayo_demo.py.
    GUION-9 pendientes y secretos  sin marcas de pendiente ni claves.

Adaptado de la guía del Gate 3: PsyCite no tiene matriz de ataques, prueba de transferencia ni ejemplos de
la API generados, así que los identificadores A- y T- y la cifra de «ejemplos» no se miden; en su lugar se
miden las cifras del corpus (fragmentos y publicaciones) y los casos del servicio.
"""
import re
import subprocess
import sys
import textwrap
import unicodedata
from pathlib import Path

from gate3 import riesgos

GUION = Path("docs/defensa.md")
DECISIONES = Path("docs/decisiones.md")
LIMITACIONES = Path("docs/limitaciones.md")
PALABRAS_POR_MINUTO = 130
MINUTOS_TOTALES = 8
CLAVES = ("problema", "arquitectura", "riesgos", "demo", "cierre")
MAX_DIAPOSITIVAS = 8
TECNOLOGIAS = (
    "FastAPI", "Docker", "Gemini", "Chroma", "LangChain", "LangGraph", "Redis", "PostgreSQL",
    "Kubernetes", "uvicorn", "pydantic", "pypdf", "OpenAI", "FAISS", "Streamlit",
)
IGNORAR = {".git", ".venv", "__pycache__", ".pytest_cache", "tests", "datos", "docs", "logs", "gate3"}
SUFIJOS = {".py", ".txt", ".yaml", ".yml", ".toml", ""}
IDENTIFICADOR = re.compile(r"\b(R|D|LIM)-(\d{2})\b")
CIFRA = re.compile(
    r"\b(\d+)\s+(pruebas|riesgos|decisiones|limitaciones|casos|fragmentos|publicaciones)\b"
)
# Mayúsculas a propósito: en español «todo» es una palabra, y «TODO» o «PENDIENTE» son marcas
PENDIENTE = re.compile(r"(?i:\[COMPLETAR\])|\bTODO\b|\bPENDIENTE\b")
SECRETOS = (
    ("clave de Google", re.compile(r"AIza[0-9A-Za-z_\-]{35}")),
    ("valor de secreto", re.compile(r"\b[A-Z_]*(?:KEY|TOKEN|SECRET|PASSWORD)\s*=\s*(?!\.\.\.|su_|your_)\S{8,}")),
)


def normal(texto):
    """Minúsculas y sin tildes, para comparar títulos."""
    sin = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in sin if not unicodedata.combining(c)).lower().strip()


def palabras(texto):
    return len(re.findall(r"\S+", texto))


def hablado(cuerpo):
    """Lo que se dice en voz alta: sin tablas, listas, código ni títulos."""
    lineas = [
        l for l in cuerpo.splitlines()
        if l.strip() and not l.lstrip().startswith(("|", "- ", "```", "#", ">"))
    ]
    return " ".join(lineas)


def secciones_del_guion(texto):
    """Lista de (clave, minutos, cuerpo) en el orden del archivo."""
    patron = re.compile(r"^## \d+\. ([^\n(]+?) \((\d+) min\)\n(.*?)(?=^## |\Z)", re.M | re.S)
    return [(normal(titulo).split()[0], int(minutos), cuerpo) for titulo, minutos, cuerpo in patron.findall(texto)]


def cuerpo_de(texto, clave):
    for c, _, cuerpo in secciones_del_guion(texto):
        if c == clave:
            return cuerpo
    return ""


def ids_existentes():
    return {
        "R": {r["id"] for r in riesgos.RIESGOS},
        "D": set(re.findall(r"^## (D-\d{2}) ", DECISIONES.read_text(encoding="utf-8"), re.M)),
        "LIM": set(re.findall(r"^\| (LIM-\d{2}) ", LIMITACIONES.read_text(encoding="utf-8"), re.M)),
    }


def citados(cuerpo):
    return {f"{p}-{n}" for p, n in IDENTIFICADOR.findall(cuerpo)}


# --- reglas -------------------------------------------------------------------------------------------

def secciones_y_tiempo(texto):
    hechas = secciones_del_guion(texto)
    claves = [c for c, _, _ in hechas]
    faltan = [c for c in CLAVES if c not in claves]
    if faltan:
        return False, "faltan las secciones: " + ", ".join(faltan)
    if claves != list(CLAVES):
        return False, "el orden debe ser: " + ", ".join(CLAVES)
    total = sum(m for _, m, _ in hechas)
    if total != MINUTOS_TOTALES:
        return False, f"las secciones suman {total} min y la defensa dura {MINUTOS_TOTALES}"
    return True, f"5 secciones, {total} minutos en total"


def palabras_por_seccion(texto):
    problemas, partes = [], []
    for clave, minutos, cuerpo in secciones_del_guion(texto):
        if clave == "demo":
            continue
        n, tope = palabras(hablado(cuerpo)), minutos * PALABRAS_POR_MINUTO
        partes.append(f"{clave} {n}/{tope}")
        if n > tope:
            problemas.append(f"{clave}: {n} palabras y caben {tope} en {minutos} min")
    if not partes:
        return False, "no hay secciones habladas que medir"
    if problemas:
        return False, "; ".join(problemas)
    return True, "; ".join(partes)


def identificadores(texto):
    existen = ids_existentes()
    todos = citados(texto)
    problemas = [f"{i} no existe" for i in sorted(todos) if i not in existen[i.split("-")[0]]]
    for clave, prefijo in (("arquitectura", "D"), ("riesgos", "R"), ("riesgos", "LIM")):
        if not any(i.startswith(prefijo + "-") for i in citados(cuerpo_de(texto, clave))):
            problemas.append(f"{clave} no cita ningun {prefijo}-")
    if problemas:
        return False, "; ".join(problemas)
    return True, f"{len(todos)} identificadores citados, todos existen"


def riesgos_mayores(texto):
    mayor = max(riesgos.residual(r) for r in riesgos.RIESGOS)
    debidos = sorted(r["id"] for r in riesgos.RIESGOS if riesgos.residual(r) == mayor)
    faltan = [i for i in debidos if i not in citados(cuerpo_de(texto, "riesgos"))]
    if faltan:
        return False, f"con residual {mayor}, el mas alto, no se nombra: " + ", ".join(faltan)
    return True, f"se nombran los de residual {mayor}: " + ", ".join(debidos)


def pruebas_que_pasan():
    r = subprocess.run([sys.executable, "-m", "pytest", "-q"], capture_output=True, text=True)
    m = re.search(r"(\d+) passed", r.stdout)
    return int(m.group(1)) if m else 0


def cifras_del_corpus():
    from servicio.rag.corpus import leer_corpus
    fragmentos = leer_corpus()
    publicaciones = {f["source"].get("doi") for f in fragmentos if f["source"].get("type") != "dataset"}
    return len(fragmentos), len(publicaciones)


def cifras(texto):
    citadas = CIFRA.findall(texto)
    if not citadas:
        return False, "el guion no cita ninguna cifra que comprobar"
    from tests.casos import CASOS
    existen = ids_existentes()
    fragmentos, publicaciones = cifras_del_corpus()
    reales = {
        "riesgos": len(existen["R"]), "decisiones": len(existen["D"]), "limitaciones": len(existen["LIM"]),
        "casos": len(CASOS), "fragmentos": fragmentos, "publicaciones": publicaciones,
    }
    if any(s == "pruebas" for _, s in citadas):
        reales["pruebas"] = pruebas_que_pasan()
    problemas = [f"dice {n} {s} y hay {reales[s]}" for n, s in citadas if int(n) != reales[s]]
    if problemas:
        return False, "; ".join(problemas)
    return True, f"{len(citadas)} cifras citadas, todas coinciden"


def archivos_de_codigo():
    for ruta in Path(".").rglob("*"):
        if not ruta.is_file() or IGNORAR & set(ruta.parts) or ruta.name == Path(__file__).name:
            continue
        if ruta.suffix in SUFIJOS:
            yield ruta


def tecnologias(texto):
    mencionadas = [t for t in TECNOLOGIAS if re.search(rf"\b{t}\b", texto, re.I)]
    if not mencionadas:
        return False, "el guion no nombra ninguna tecnologia"
    codigo = "\n".join(r.read_text(encoding="utf-8", errors="ignore").lower() for r in archivos_de_codigo())
    ausentes = [t for t in mencionadas if t.lower() not in codigo]
    if ausentes:
        return False, ", ".join(ausentes) + " no aparece en el codigo ni en la configuracion"
    return True, "todas existen en el proyecto: " + ", ".join(mencionadas)


def diapositivas(texto):
    m = re.search(r"^## Diapositivas\n(.*)", texto, re.M | re.S)
    if not m:
        return False, "falta la seccion Diapositivas"
    filas = re.findall(r"^\| (\d+) \| ([^|]+?) \| ([^|]+?) \|$", m.group(1), re.M)
    if not filas:
        return False, "la tabla de diapositivas esta vacia"
    if len(filas) > MAX_DIAPOSITIVAS:
        return False, f"{len(filas)} diapositivas y el maximo es {MAX_DIAPOSITIVAS}"
    sin = [c for c in CLAVES if c not in {normal(s).split()[0] for _, s, _ in filas}]
    if sin:
        return False, "ninguna diapositiva para: " + ", ".join(sin)
    return True, f"{len(filas)} diapositivas cubren las 5 secciones"


def demo_coincide(texto):
    from gate3 import ensayo_demo  # aquí, para no crear un ciclo: ensayo_demo importa de este módulo
    listados = re.findall(r"^- (PASO-\d+) (.+)$", cuerpo_de(texto, "demo"), re.M)
    if not listados:
        return False, "la seccion Demo no lista pasos PASO-n"
    reales = [(p["id"], p["titulo"]) for p in ensayo_demo.PASOS]
    if len(listados) != len(reales):
        return False, f"el guion lista {len(listados)} pasos y la demo tiene {len(reales)}"
    for (id_g, t_g), (id_d, t_d) in zip(listados, reales):
        if id_g != id_d or normal(t_g) != normal(t_d):
            return False, f"{id_g} dice '{t_g.strip()}' y la demo '{t_d}'"
    return True, f"los {len(reales)} pasos coinciden con gate3/ensayo_demo.py"


def sin_secretos(texto):
    """Dice en qué línea hay un secreto, nunca cuál es."""
    hallados = [f"linea {n}: {nombre}" for n, linea in enumerate(texto.splitlines(), 1)
                for nombre, patron in SECRETOS if patron.search(linea)]
    if hallados:
        return False, "; ".join(hallados)
    return True, "ninguna clave ni valor de secreto"


def pendientes_y_secretos(texto):
    if PENDIENTE.search(texto):
        return False, "quedan marcas de pendiente en el guion"
    ok, evidencia = sin_secretos(texto)
    return ok, "sin pendientes; " + evidencia if ok else evidencia


def comprobaciones(texto):
    return [
        ("GUION-1", "secciones y tiempo", secciones_y_tiempo(texto)),
        ("GUION-2", "palabras", palabras_por_seccion(texto)),
        ("GUION-3", "identificadores", identificadores(texto)),
        ("GUION-4", "riesgos mayores", riesgos_mayores(texto)),
        ("GUION-5", "cifras", cifras(texto)),
        ("GUION-6", "tecnologias", tecnologias(texto)),
        ("GUION-7", "diapositivas", diapositivas(texto)),
        ("GUION-8", "demo", demo_coincide(texto)),
        ("GUION-9", "pendientes y secretos", pendientes_y_secretos(texto)),
    ]


def main():
    if not GUION.exists():
        print(f"no existe {GUION}")
        return 1
    resultados = comprobaciones(GUION.read_text(encoding="utf-8"))
    cumplidas = 0
    for id_, nombre, (ok, evidencia) in resultados:
        cumplidas += ok
        print(textwrap.fill(f"{'PASA ' if ok else 'FALLA'} {id_} {nombre} -> {evidencia}", 70,
                            subsequent_indent="    "))
    print(f"\n{cumplidas} de {len(resultados)} comprobaciones cumplidas")
    return 0 if cumplidas == len(resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
