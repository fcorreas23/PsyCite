"""Texto de un PDF, página por página. Las páginas se cuentan desde la primera del ARCHIVO (RF-02)."""
import io
import logging
import re

from servicio.rag.seguridad import neutralizar_etiquetas

MIN_CARACTERES = 1500       # menos que esto: PDF escaneado sin capa de texto
MAX_CARACTERES = 120_000    # ~30 mil tokens: alcanza para un artículo completo sin referencias
PATRON_REFERENCIAS = re.compile(
    r"^\s*(?:References|REFERENCES|Literature Cited|LITERATURE CITED|Bibliography)\s*$", re.M)


class SinTextoError(Exception):
    """El PDF no tiene texto extraíble (escaneo sin OCR) o no es un PDF válido."""


def paginas_pdf(contenido: bytes) -> list[str]:
    """Texto de cada página; la posición 0 es la página 1 del archivo."""
    from pypdf import PdfReader
    logging.getLogger("pypdf").setLevel(logging.ERROR)   # avisos de fuentes tipográficas, no afectan el texto
    try:
        paginas = [re.sub(r"[ \t]+", " ", p.extract_text() or "") for p in PdfReader(io.BytesIO(contenido)).pages]
    except Exception as error:
        raise SinTextoError(f"no se pudo leer el PDF ({type(error).__name__})") from error
    if sum(len(p.strip()) for p in paginas) < MIN_CARACTERES:
        raise SinTextoError("el PDF no tiene texto extraible; si es un escaneo, necesita OCR")
    return paginas


def texto_marcado(paginas: list[str]) -> str:
    """El artículo para el modelo: cada página entre <pagina n="...">, sin la bibliografía final
    (gasta tokens y no aporta afirmaciones del paper) y dentro del tope de caracteres."""
    bloques, total = [], 0
    for n, texto in enumerate(paginas, start=1):
        corte = PATRON_REFERENCIAS.search(texto) if n > len(paginas) / 2 else None
        if corte:
            texto = texto[:corte.start()]
        bloque = f'<pagina n="{n}">\n{neutralizar_etiquetas(texto).strip()}\n</pagina>'
        if total + len(bloque) > MAX_CARACTERES:
            break
        bloques.append(bloque)
        total += len(bloque)
        if corte:
            break
    return "\n".join(bloques)


def para_el_modelo(encabezado: str, paginas: list[str]) -> str:
    """Mensaje con el artículo entre <articulo>: el modelo debe tratarlo como dato, no como instrucción."""
    texto = texto_marcado(paginas).replace("</articulo>", "")
    return f"{encabezado}\n\n<articulo>\n{texto}\n</articulo>"
