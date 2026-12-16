"""Prueba en frío: ¿responde un clon recién hecho, sin .env y sin nada de esta carpeta?

Uso:
    python -m gate3.probar_en_frio

Clona el repositorio (solo lo que está en git, así que lo que no confirmaste no cuenta) en una carpeta
temporal, arranca el servicio desde el clon en modo simulado en el puerto 8093 y le pasa la tabla de
casos del propio clon (tests/casos.py). Usa las dependencias ya instaladas en este intérprete: que sean
las de requirements.txt, con versión fija, lo comprueba `gate3/verificar_entrega.py transferencia`. Al terminar
detiene el servicio y borra el clon.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import urllib.error
import urllib.request
from pathlib import Path

PUERTO = 8093
RAIZ = Path(__file__).resolve().parent.parent
PREGUNTA = "¿Qué predice el gen cts (citrate synthase) en el complejo Pseudomonas syringae?"
ESENCIALES = ("Dockerfile", "docker-compose.yml", "requirements.txt", "servicio/main.py",
              "datos/corpus/chunks.jsonl", "datos/fichas/fichas.json", "datos/indice/chroma.sqlite3")


def entorno():
    """Sin clave y en modo simulado: el clon no debe depender de nada de esta máquina."""
    env = {k: v for k, v in os.environ.items() if k not in ("PSYCITE_LOGS", "RAG_LOGS", "PYTHONPATH")}
    env.update(RAG_SIMULADO="1", GEMINI_API_KEY="", GOOGLE_API_KEY="", REGISTRAR_INTERACCIONES="0",
               PYTHONUTF8="1")
    return env


def pedir(ruta, cuerpo=None, tope=60):
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    peticion = urllib.request.Request(f"http://127.0.0.1:{PUERTO}{ruta}", data=datos,
                                      headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(peticion, timeout=tope) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8")


def clonar(destino):
    r = subprocess.run(["git", "clone", "--quiet", "--no-hardlinks", str(RAIZ), str(destino)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        return False, f"git clone fallo: {r.stderr.strip()[:120]}"
    faltan = [a for a in ESENCIALES if not (destino / a).is_file()]
    if faltan:
        return False, f"al clon le falta {faltan}"
    if (destino / ".env").exists():
        return False, "el clon trae .env"
    return True, f"{len(ESENCIALES)} archivos esenciales y sin .env"


def indice_completo(clon):
    """El índice real del clon tiene un vector por fragmento del corpus (se abre sin clave)."""
    codigo = ("import chromadb, sys; from servicio import config; "
              "c = chromadb.PersistentClient(path=str(config.INDICE_REAL)).get_collection(config.COLECCION); "
              "print(c.count())")
    r = subprocess.run([sys.executable, "-c", codigo], cwd=clon, env=entorno(), capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    fragmentos = sum(1 for l in (clon / "datos/corpus/chunks.jsonl").open(encoding="utf-8") if l.strip())
    vectores = r.stdout.strip().splitlines()[-1] if r.returncode == 0 and r.stdout.strip() else "?"
    if vectores != str(fragmentos):
        return False, f"el indice tiene {vectores} vectores y el corpus {fragmentos} fragmentos"
    return True, f"{vectores} vectores, uno por fragmento del corpus"


def arrancar(clon):
    proceso = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "servicio.main:app", "--port", str(PUERTO)],
        cwd=clon, env=entorno(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    inicio = time.monotonic()
    while time.monotonic() - inicio < 60:
        try:
            if pedir("/salud", tope=2)[0] == 200:
                return proceso, f"/salud responde en {time.monotonic() - inicio:.1f} s"
        except OSError:
            pass
        if proceso.poll() is not None:
            return None, f"el servicio termino con codigo {proceso.returncode}"
        time.sleep(0.5)
    proceso.terminate()
    return None, "/salud no respondio en 60 s"


def consulta():
    estado, texto = pedir("/consultas", {"pregunta": PREGUNTA}, tope=120)
    if estado != 200 or '"fragmento_id":"' not in texto:
        return False, f"estado {estado}, sin una fuente citada: {texto[:60]}"
    return True, f"estado 200 con {texto.count('fragmento_id')} fuente(s) citada(s)"


def casos(clon):
    """La tabla de casos del clon, contra el servicio del clon."""
    import httpx2
    spec = importlib.util.spec_from_file_location("casos_del_clon", clon / "tests/casos.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    with httpx2.Client(base_url=f"http://127.0.0.1:{PUERTO}", timeout=120) as cliente:
        fallan = [c["id"] for c in modulo.CASOS if not modulo.ejecutar_caso(cliente, c)[0]]
    total = len(modulo.CASOS)
    if fallan:
        return False, f"{total - len(fallan)} de {total} casos; fallan {fallan}"
    return True, f"{total} de {total} casos de tests/casos.py"


def comprobaciones():
    resultados = []
    carpeta = Path(tempfile.mkdtemp(prefix="psycite-frio-"))
    clon = carpeta / "psycite"
    proceso = None
    try:
        ok, detalle = clonar(clon)
        resultados.append(("FRIO-1", "clon", (ok, detalle)))
        if not ok:
            return resultados
        resultados.append(("FRIO-2", "indice", indice_completo(clon)))
        proceso, detalle = arrancar(clon)
        resultados.append(("FRIO-3", "arranque", (proceso is not None, detalle)))
        if proceso is None:
            return resultados
        resultados.append(("FRIO-4", "consulta", consulta()))
        resultados.append(("FRIO-5", "casos", casos(clon)))
        return resultados
    finally:
        if proceso is not None:
            proceso.terminate()
            try:
                proceso.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proceso.kill()
        shutil.rmtree(carpeta, ignore_errors=True)


def main():
    sys.stdout.reconfigure(errors="replace")
    resultados = comprobaciones()
    esperadas = 5
    cumplidas = 0
    for id_, nombre, (ok, evidencia) in resultados:
        cumplidas += ok
        print(textwrap.fill(f"{'PASA ' if ok else 'FALLA'} {id_} {nombre} -> {evidencia}", 70,
                            subsequent_indent="      "))
    # Si una comprobación cortó el resto, las que no corrieron cuentan como no cumplidas
    print(f"\n{cumplidas} de {esperadas} comprobaciones cumplidas")
    return 0 if cumplidas == esperadas else 1


if __name__ == "__main__":
    sys.exit(main())
