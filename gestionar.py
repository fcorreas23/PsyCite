"""Administración del corpus: indexar, agregar papers, generar fichas y probar el servicio.

Uso (desde la raíz del repositorio; --help en cada comando):
    python gestionar.py indexar                    # índice de Chroma desde datos/corpus/chunks.jsonl
    python gestionar.py agregar paper.pdf          # propone fragmentos y ficha en datos/pendientes/<clave>/
    python gestionar.py revisar datos/pendientes/<clave>   # revalida después de editar, sin API
    python gestionar.py aprobar datos/pendientes/<clave>   # indexa, agrega al corpus y guarda la ficha
    python gestionar.py fichas --pdfs CARPETA      # fichas de las publicaciones del corpus que no tienen
    python gestionar.py probar [URL]               # casos de prueba contra el servicio en marcha

Todos aceptan --simulado (o RAG_SIMULADO=1 en el entorno) para probar sin API.
"""
import argparse
import sys
from pathlib import Path

from servicio import config


def indexar(args) -> int:
    from servicio.rag import indice
    from servicio.rag.corpus import leer_corpus, verificar_integridad
    from servicio.rag.seguridad import detectar_inyeccion

    fragmentos = leer_corpus()
    verificar_integridad(fragmentos)
    sospechosos = [f["id"] for f in fragmentos if detectar_inyeccion(f["text"] + " " + (f.get("limits") or ""))]
    print(f"Corpus OK | fragmentos: {len(fragmentos)} | con alcance (limits): "
          f"{sum(1 for f in fragmentos if f.get('limits'))} | activan el filtro de inyección: "
          f"{sospechosos or 'ninguno'}")
    if args.auditar:
        return 0
    vector_store = indice.indexar(simulado=args.simulado)
    print(f"Índice listo: {vector_store._collection.count()} fragmentos en "
          f"{config.INDICE_SIMULADO if args.simulado else config.INDICE_REAL}")
    return 0


def agregar(args) -> int:
    from servicio.papers import incorporar
    carpeta = incorporar.preparar(args.pdf, args.metadatos, args.simulado)
    print(f"Propuesta escrita en {carpeta}")
    return _informar(carpeta, incorporar.revisar(carpeta))


def revisar(args) -> int:
    from servicio.papers import incorporar
    return _informar(args.carpeta, incorporar.revisar(args.carpeta))


def _informar(carpeta: Path, r) -> int:
    for p in r.bloqueantes:
        print(f"  PROBLEMA: {p}")
    for fid, problemas in r.problemas_fragmentos.items():
        print(f"  PROBLEMA en {fid}: {'; '.join(problemas)}")
    for p in r.avisos:
        print(f"  aviso: {p}")
    print(f"Detalle en {carpeta / 'revision.md'}")
    if r.aprobable:
        print(f"Lista para aprobar:  python gestionar.py aprobar {carpeta}")
        return 0
    print(f"Corrige los JSON y revalida:  python gestionar.py revisar {carpeta}")
    return 1


def aprobar(args) -> int:
    from servicio.papers import incorporar
    try:
        resultado = incorporar.aprobar(args.carpeta, args.simulado)
    except incorporar.NoAprobable as error:
        print(f"No se aprobó: {error}")
        return 1
    print(f"Incorporado {resultado['clave']}: {resultado['fragmentos']} fragmentos indexados"
          f"{', ficha guardada' if resultado['ficha'] else ', sin ficha (no tiene DOI)'}; PDF en {resultado['pdf']}")
    return 0


def fichas(args) -> int:
    from servicio.papers.fichas import generar_fichas_corpus
    carpetas = [c.expanduser() for c in (args.pdfs or [config.CARPETA_PDF]) if c.expanduser().is_dir()]
    if not carpetas:
        print("No encontré la carpeta de PDF: usa --pdfs CARPETA o CARPETA_PDF en .env")
        return 1
    fallidas = generar_fichas_corpus(carpetas, args.doi, args.rehacer, args.simulado)
    print(f"\n{len(fallidas)} sin generar. Revisa {config.ARCHIVO_FICHAS.with_name('revision.md')}")
    return 1 if fallidas else 0


def probar(args) -> int:
    """Ejecuta la tabla de casos (tests/casos.py) contra el servicio en marcha y escribe el registro."""
    import httpx2
    from tests.casos import CASOS, escribir_registro, verificar_cobertura

    errores = verificar_cobertura(CASOS)
    for error in errores:
        print("ERROR:", error)
    if errores:
        return 1
    try:
        cumplidos, total = escribir_registro(httpx2.Client(base_url=args.url, timeout=60), args.url)
    except httpx2.ConnectError:
        print(f"No se pudo conectar a {args.url}. Arranca el servicio.")
        return 1
    print(f"{cumplidos} de {total} casos cumplidos; registro en docs/registro_pruebas.md")
    return 0 if cumplidos == total else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    comandos = parser.add_subparsers(dest="comando", required=True)

    c = comandos.add_parser("indexar", help="indexa todo el corpus en Chroma")
    c.add_argument("--auditar", action="store_true", help="solo revisa el corpus, sin indexar")
    c.set_defaults(funcion=indexar)

    c = comandos.add_parser("agregar", help="prepara un PDF nuevo para revisarlo")
    c.add_argument("pdf", type=Path)
    c.add_argument("--metadatos", type=Path, help="usar este JSON de metadatos en vez de extraerlos con Gemini")
    c.set_defaults(funcion=agregar)

    c = comandos.add_parser("revisar", help="revalida un paper pendiente después de editarlo")
    c.add_argument("carpeta", type=Path)
    c.set_defaults(funcion=revisar)

    c = comandos.add_parser("aprobar", help="incorpora un paper pendiente al corpus, al índice y a las fichas")
    c.add_argument("carpeta", type=Path)
    c.set_defaults(funcion=aprobar)

    c = comandos.add_parser("fichas", help="genera las fichas de las publicaciones del corpus")
    c.add_argument("--pdfs", type=Path, action="append", help="carpeta con los PDF (por defecto CARPETA_PDF)")
    c.add_argument("--doi", help="solo esta publicación")
    c.add_argument("--rehacer", action="store_true", help="regenerar también las que ya tienen ficha")
    c.set_defaults(funcion=fichas)

    c = comandos.add_parser("probar", help="casos de prueba contra el servicio en marcha")
    c.add_argument("url", nargs="?", default=f"http://127.0.0.1:{config.PUERTO}")
    c.set_defaults(funcion=probar)

    for sub in comandos.choices.values():
        sub.add_argument("--simulado", action="store_true", help="sin API, para probar el flujo")
    args = parser.parse_args(argv)
    args.simulado = args.simulado or config.modo_simulado()

    necesita_clave = args.comando in ("agregar", "fichas") or (args.comando == "indexar" and not args.auditar)
    if necesita_clave and not args.simulado and not config.hay_clave():
        print("Falta GEMINI_API_KEY en el archivo .env (o usa --simulado para probar sin API).")
        return 1
    try:
        return args.funcion(args)
    except Exception as error:
        from servicio.papers.gemini import CuotaDiariaAgotada
        from servicio.papers.pdf import SinTextoError
        if isinstance(error, (SinTextoError, CuotaDiariaAgotada, ValueError)):
            print(f"Error: {error}")
            return 1
        raise


if __name__ == "__main__":
    sys.exit(main())
