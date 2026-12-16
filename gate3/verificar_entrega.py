"""Comprobaciones estáticas de la entrega: documentos, transferencia y contenedor.

Uso:
    python -m gate3.verificar_entrega ficha           # docs/ficha_diseno_funcional.md
    python -m gate3.verificar_entrega decisiones      # docs/decisiones.md y docs/limitaciones.md
    python -m gate3.verificar_entrega readme          # README.md
    python -m gate3.verificar_entrega transferencia   # lo que necesita otra persona para levantarlo sola
    python -m gate3.verificar_entrega dockerfile      # Dockerfile y .dockerignore
    python -m gate3.verificar_entrega compose         # docker-compose.yml

No ejecuta el servicio ni Docker: lee archivos (y `git ls-files`). Cada grupo imprime una línea PASA o
FALLA por comprobación y termina con "N de M comprobaciones cumplidas"; sale con 0 solo si cumple todo.
gate3/verificar.py usa cada grupo como una fuente de evidencia.
"""
import re
import subprocess
import sys
import textwrap
from pathlib import Path

FICHA = Path("docs/ficha_diseno_funcional.md")
DECISIONES = Path("docs/decisiones.md")
LIMITACIONES = Path("docs/limitaciones.md")
MATRIZ_PRUEBAS = Path("docs/matriz_pruebas.md")
README = Path("README.md")
DOCKERFILE = Path("Dockerfile")
DOCKERIGNORE = Path(".dockerignore")
COMPOSE = Path("docker-compose.yml")
ENV_EJEMPLO = Path(".env.example")
PUERTO = "8081"

PENDIENTE = re.compile(r"(?i:\[COMPLETAR\])|\bTODO\b|\bPENDIENTE\b")
CLAVE_GEMINI = re.compile(r"AIza[0-9A-Za-z_\-]{30,}")
# Rutas de archivo citadas entre comillas invertidas o como destino de un enlace markdown
RUTA = re.compile(r"(?:`|\]\()((?:\.?[\w-]+/)*[\w.-]+\.(?:py|md|png|json|jsonl|yml|yaml|txt|html))(?:::\w+)?[`)]")
CAMPOS_DECISION = ("Decisión", "Alternativas", "Costo", "Dónde se comprueba")
SECCIONES_README = ("Instalación", "Docker", "Usar la API", "Pruebas", "Estructura")
COMANDOS_GATE3 = ("gate3.riesgos", "gate3.matriz_pruebas", "gate3.medir_guion", "gate3.ensayo_demo", "gate3.verificar")


def leer(ruta):
    return ruta.read_text(encoding="utf-8") if ruta.is_file() else ""


def rutas_rotas(texto):
    """Rutas citadas que no existen. Solo cuentan las que nombran su carpeta (un nombre suelto, como
    `consulta.py` en una tabla, depende de la fila); se ignoran las de ejemplo, con mayúsculas de plantilla
    como AAAA, y las de logs/, que se crean al usar el servicio."""
    rotas = []
    for ruta in RUTA.findall(texto):
        if "/" not in ruta or re.search(r"[A-Z]{4}", ruta) or ruta.startswith(("http", "logs/")):
            continue
        if not Path(ruta).exists() and not Path("docs", ruta).exists():
            rotas.append(ruta)
    return sorted(set(rotas))


def resultado(ok, bien, mal):
    return ok, bien if ok else mal


def en_git(patron):
    r = subprocess.run(["git", "ls-files", patron], capture_output=True, text=True, encoding="utf-8")
    return [l for l in r.stdout.splitlines() if l.strip()]


# ---------------------------------------------------------------------------
# Grupos
# ---------------------------------------------------------------------------
def ficha():
    texto = leer(FICHA)
    secciones = re.findall(r"^## (\d+)\. ", texto, re.M)
    cas_ficha = set(re.findall(r"\bCA-\d{2}\b", texto))
    cas_matriz = set(re.findall(r"\bCA-\d{2}\b", leer(MATRIZ_PRUEBAS)))
    sin_matriz = sorted(cas_ficha - cas_matriz)
    pendientes = PENDIENTE.findall(texto)
    rotas = rutas_rotas(texto)
    return [
        ("FICHA-1", "existe", resultado(bool(texto), str(FICHA), f"no existe {FICHA}")),
        ("FICHA-2", "secciones", resultado(
            secciones == [str(i) for i in range(1, 7)], "seis secciones numeradas, del 1 al 6",
            f"se esperan las secciones 1 a 6 y hay {secciones}")),
        ("FICHA-3", "estado al cierre", resultado(
            "Estado al cierre" in texto, "describe lo construido al cierre",
            "falta la seccion 'Estado al cierre'")),
        ("FICHA-4", "criterios trazados", resultado(
            bool(cas_ficha) and not sin_matriz, f"{len(cas_ficha)} criterios, todos en {MATRIZ_PRUEBAS}",
            f"criterios sin fila en la matriz de pruebas: {sin_matriz or 'la ficha no tiene CA-'}")),
        ("FICHA-5", "rutas", resultado(not rotas, "las rutas citadas existen", f"no existen: {rotas}")),
        ("FICHA-6", "sin pendientes", resultado(
            not pendientes, "sin marcas de pendiente", f"marcas de pendiente: {pendientes}")),
    ]


def bloques(texto, prefijo):
    """{id: cuerpo} de las secciones '## D-0n Titulo'."""
    partes = re.split(rf"^## ({prefijo}-\d{{2}}) ", texto, flags=re.M)
    return dict(zip(partes[1::2], partes[2::2]))


def consecutivos(ids, prefijo):
    return ids == [f"{prefijo}-{i:02d}" for i in range(1, len(ids) + 1)]


def decisiones():
    from gate3 import riesgos
    texto = leer(DECISIONES)
    decs = bloques(texto, "D")
    ids = list(decs)
    sin_campos = [i for i, cuerpo in decs.items()
                  if any(f"**{c}:**" not in cuerpo for c in CAMPOS_DECISION if c != "Contexto")]
    # "Dónde se comprueba" apunta a archivos y a pruebas que deben existir
    rotas = []
    for i, cuerpo in decs.items():
        donde = cuerpo.split("**Dónde se comprueba:**", 1)[-1]
        for archivo, prueba in re.findall(r"`([\w/.-]+\.py)(?:::(\w+))?`", donde):
            if not Path(archivo).is_file():
                rotas.append(f"{i}: {archivo}")
            elif prueba and f"def {prueba}(" not in leer(Path(archivo)):
                rotas.append(f"{i}: {archivo}::{prueba}")
    lims = re.findall(r"^\| (LIM-\d{2}) \|", leer(LIMITACIONES), re.M)
    citadas = set(re.findall(r"\bLIM-\d{2}\b", texto))
    lims_rotas = sorted(citadas - set(lims))
    riesgos_ids = {r["id"] for r in riesgos.RIESGOS}
    r_rotos = sorted(set(re.findall(r"\bR-\d{2}\b", texto)) - riesgos_ids)
    return [
        ("DEC-1", "decisiones", resultado(
            len(ids) >= 5 and consecutivos(ids, "D"), f"{len(ids)} decisiones, de D-01 a D-{len(ids):02d}",
            f"se piden al menos 5 decisiones numeradas sin saltos y hay {ids}")),
        ("DEC-2", "campos", resultado(
            bool(ids) and not sin_campos, "cada una dice decision, alternativas, costo y donde se comprueba",
            f"les falta algun campo a: {sin_campos}")),
        ("DEC-3", "donde se comprueba", resultado(
            not rotas, "los archivos y pruebas citados existen", f"no existen: {rotas}")),
        ("DEC-4", "limitaciones", resultado(
            len(lims) >= 5 and consecutivos(lims, "LIM") and not lims_rotas,
            f"{len(lims)} limitaciones y las citadas existen",
            f"limitaciones {lims}; citadas sin fila: {lims_rotas}")),
        ("DEC-5", "riesgos citados", resultado(
            not r_rotos, "los riesgos citados estan en gate3/riesgos.py", f"no existen: {r_rotos}")),
    ]


def readme():
    texto = leer(README)
    titulos = re.findall(r"^#{2,3} (.+)$", texto, re.M)
    faltan = [s for s in SECCIONES_README if not any(s in t for t in titulos)]
    rotas = rutas_rotas(texto)
    scripts = sorted({s for s in re.findall(r"python3? ([\w/]+\.py)", texto) if not Path(s).is_file()})
    sin_comando = [c for c in COMANDOS_GATE3 if c not in texto]
    return [
        ("README-1", "existe", resultado(bool(texto), str(README), "no existe README.md")),
        ("README-2", "secciones", resultado(not faltan, "instalacion, Docker, uso, pruebas y estructura",
                                            f"faltan secciones: {faltan}")),
        ("README-3", "rutas", resultado(not rotas, "las rutas citadas existen", f"no existe {', '.join(rotas)}")),
        ("README-4", "comandos", resultado(not scripts, "los scripts citados existen", f"no existen: {scripts}")),
        ("README-5", "comandos del gate", resultado(
            not sin_comando, "nombra los comandos de riesgos, pruebas, guion, demo y verificador",
            f"no nombra: {sin_comando}")),
        ("README-6", "puerto", resultado(
            f"localhost:{PUERTO}" in texto or f"127.0.0.1:{PUERTO}" in texto,
            f"el puerto de Docker es {PUERTO}, el de docker-compose.yml",
            f"el README no dice el puerto {PUERTO} de Docker")),
        ("README-7", "sin claves", resultado(not CLAVE_GEMINI.search(texto), "sin claves",
                                             "el README contiene una clave")),
        ("README-8", "sin pendientes", resultado(not PENDIENTE.search(texto), "sin marcas de pendiente",
                                                 "tiene marcas de pendiente")),
    ]


def transferencia():
    ejemplo = leer(ENV_EJEMPLO)
    codigo = "\n".join(leer(p) for p in Path("servicio").rglob("*.py"))
    variables = set(re.findall(r'getenv\("([A-Z_]+)"', codigo))
    documentadas = ejemplo + leer(README)
    sin_documentar = sorted(v for v in variables if v not in documentadas)
    requisitos = [l for l in leer(Path("requirements.txt")).splitlines() if l.strip() and not l.startswith("#")]
    sueltos = [l for l in requisitos if "==" not in l]
    datos = {"indice": en_git("datos/indice"), "corpus": en_git("datos/corpus/chunks.jsonl"),
             "fichas": en_git("datos/fichas/fichas.json")}
    faltan_datos = [n for n, archivos in datos.items() if not archivos]
    env_en_git = en_git(".env")
    return [
        ("T-1", "clave de ejemplo", resultado(
            "GEMINI_API_KEY=" in ejemplo and not CLAVE_GEMINI.search(ejemplo),
            ".env.example pide GEMINI_API_KEY sin traer una clave real",
            ".env.example falta, no pide GEMINI_API_KEY o trae una clave real")),
        ("T-2", "variables documentadas", resultado(
            not sin_documentar, f"las {len(variables)} variables que lee servicio/ estan documentadas",
            f"sin documentar en .env.example ni README: {sin_documentar}")),
        ("T-3", "versiones fijas", resultado(
            bool(requisitos) and not sueltos, f"{len(requisitos)} dependencias con version fija",
            f"sin version fija: {sueltos}")),
        ("T-4", "datos en el clon", resultado(
            not faltan_datos, "indice, corpus y fichas estan en git: un clon responde sin indexar",
            f"no estan en git: {faltan_datos}")),
        ("T-5", ".env fuera de git", resultado(
            not env_en_git and ".env" in leer(Path(".gitignore")).split(),
            ".env esta en .gitignore y no en git", ".env esta en git o falta en .gitignore")),
        ("T-6", "pasos desde un clon", resultado(
            "Desde un clon" in leer(README), "el README explica como levantarlo desde un clon",
            "el README no tiene la seccion 'Desde un clon'")),
    ]


def dockerfile():
    texto = leer(DOCKERFILE)
    ignorados = leer(DOCKERIGNORE).split()
    base = re.search(r"^FROM (\S+)", texto, re.M)
    usuario = re.search(r"^USER (\S+)", texto, re.M)
    copias = re.findall(r"^COPY (\S+)", texto, re.M)
    sin_origen = [c for c in copias if not Path(c).exists()]
    deben_ignorarse = (".env", ".git", "datos/guias", "datos/pdfs")
    sin_ignorar = [i for i in deben_ignorarse if i not in ignorados]
    return [
        ("DOCKER-1", "imagen base fija", resultado(
            bool(base) and ":" in base.group(1) and not base.group(1).endswith(":latest"),
            f"FROM {base.group(1) if base else ''}", "la imagen base no tiene una etiqueta fija")),
        ("DOCKER-2", "usuario sin privilegios", resultado(
            bool(usuario) and usuario.group(1) not in ("root", "0"), f"USER {usuario.group(1) if usuario else ''}",
            "el contenedor corre como root")),
        ("DOCKER-3", "healthcheck", resultado(
            "HEALTHCHECK" in texto and "/salud" in texto, "HEALTHCHECK contra /salud", "no hay HEALTHCHECK a /salud")),
        ("DOCKER-4", "puerto", resultado(
            f"EXPOSE {PUERTO}" in texto and f"PUERTO={PUERTO}" in texto, f"expone y escucha en {PUERTO}",
            f"no expone o no escucha en {PUERTO}")),
        ("DOCKER-5", "copias explicitas", resultado(
            "." not in copias and not sin_origen, "copia carpetas que existen, nunca todo el repositorio",
            f"COPY . o rutas que no existen: {sin_origen}")),
        ("DOCKER-6", "dockerignore", resultado(
            not sin_ignorar, "deja fuera .env, .git, las guias y los PDF", f".dockerignore no excluye {sin_ignorar}")),
        ("DOCKER-7", "sin claves", resultado(
            not re.search(r"(?i)^\s*(ENV|ARG).*(KEY|TOKEN|SECRET)", texto, re.M) and not CLAVE_GEMINI.search(texto),
            "ninguna clave en la imagen: llega por env_file", "el Dockerfile define una clave")),
    ]


def compose():
    import yaml
    try:
        datos = yaml.safe_load(leer(COMPOSE)) or {}
    except yaml.YAMLError as error:
        datos = {"_error": str(error)}
    servicios = datos.get("services") or {}
    s = next(iter(servicios.values()), {}) if len(servicios) == 1 else {}
    entorno = s.get("environment") or {}
    claves_en_linea = [k for k in entorno if re.search(r"KEY|TOKEN|SECRET", k)]
    volumenes = s.get("volumes") or []
    return [
        ("ENT-1", "un servicio", resultado(
            len(servicios) == 1, f"servicio {next(iter(servicios), '')}",
            f"se espera un servicio y hay {len(servicios)} {datos.get('_error', '')}")),
        ("ENT-2", "construye el Dockerfile", resultado(
            s.get("build") in (".", {"context": "."}), "build: . con el Dockerfile de la raiz",
            "no construye desde la raiz")),
        ("ENT-3", "puerto", resultado(
            f"{PUERTO}:{PUERTO}" in (s.get("ports") or []), f"publica {PUERTO}:{PUERTO}",
            f"no publica {PUERTO}:{PUERTO}")),
        ("ENT-4", "clave por env_file", resultado(
            s.get("env_file") in (".env", [".env"]) and not claves_en_linea,
            "la clave llega desde .env, fuera de git", f"sin env_file .env o claves en linea: {claves_en_linea}")),
        ("ENT-5", "registro persistente", resultado(
            "./logs:/app/logs" in volumenes, "logs/ del host recibe el registro de interacciones",
            "no monta ./logs:/app/logs")),
        ("ENT-6", "reinicio", resultado(
            bool(s.get("restart")), f"restart: {s.get('restart')}", "sin politica de reinicio")),
        ("ENT-7", "archivos citados existen", resultado(
            not rutas_rotas(leer(README)) and DOCKERFILE.is_file(),
            "el Dockerfile y lo que cita el README existen",
            f"el README cita archivos que no existen: {rutas_rotas(leer(README))}")),
    ]


GRUPOS = {"ficha": ficha, "decisiones": decisiones, "readme": readme, "transferencia": transferencia,
          "dockerfile": dockerfile, "compose": compose}


def main(argumentos):
    sys.stdout.reconfigure(errors="replace")
    if len(argumentos) != 1 or argumentos[0] not in GRUPOS:
        print(f"uso: python -m gate3.verificar_entrega {{{'|'.join(GRUPOS)}}}")
        return 2
    resultados = GRUPOS[argumentos[0]]()
    cumplidas = 0
    for id_, nombre, (ok, evidencia) in resultados:
        cumplidas += ok
        print(textwrap.fill(f"{'PASA ' if ok else 'FALLA'} {id_} {nombre} -> {evidencia}", 70,
                            subsequent_indent="      "))
    print(f"\n{cumplidas} de {len(resultados)} comprobaciones cumplidas")
    return 0 if cumplidas == len(resultados) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
