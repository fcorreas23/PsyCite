"""Consulta de punta a punta: recuperar, filtrar, generar, citar y registrar.

Adaptado de Gate2/logging_rag.procesar_consulta y Gate2/servicio_rag.responder. Lo nuevo:
  - el prompt lleva el campo "limits" de cada fragmento como "Alcance:" (seguridad.formatear_contexto);
  - las citas de la respuesta se renumeran para que [n] apunte al elemento n de "fuentes", que solo
    trae los fragmentos efectivamente citados (Gate2 devolvía nombres de archivo ordenados).
"""
import re
import time
import uuid
from functools import lru_cache

from langchain_core.messages import HumanMessage, SystemMessage

from servicio import config
from servicio.interacciones import accion, anotar
from servicio.rag import indice
from servicio.rag.registro import evento, generar_huella, trace_id_var
from servicio.rag.seguridad import SIN_INFORMACION, construir_mensajes, detectar_inyeccion

K = 4
CONSULTA_BLOQUEADA = "La consulta fue bloqueada por el filtro de seguridad."
PATRON_CITA = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")


class ServicioNoDisponible(Exception):
    """El índice no existe, falta la clave o el modelo falló. La API lo traduce a 503."""


def _motivo(error: Exception, por_defecto: str) -> str:
    """Mensaje para el cliente sin exponer el error interno; la cuota agotada se distingue."""
    if "RESOURCE_EXHAUSTED" in str(error) or "429" in str(error):
        return "cuota de la API de Gemini agotada, intenta de nuevo en un minuto"
    return por_defecto


class Motor:
    def __init__(self, vector_store, modelo, simulado: bool):
        self.vector_store = vector_store
        self.modelo = modelo
        self.simulado = simulado


def crear_modelo(simulado: bool):
    if simulado:
        from servicio.rag.simulado import modelo_extractivo
        return modelo_extractivo
    from langchain_google_genai import ChatGoogleGenerativeAI
    return ChatGoogleGenerativeAI(model=config.MODELO_CHAT)


@lru_cache(maxsize=1)
def obtener_motor() -> Motor:
    """Abre el índice una sola vez por proceso. En modo simulado lo crea si falta (no cuesta nada);
    en modo real NO indexa desde una petición: hay que correr antes `python gestionar.py indexar`."""
    simulado = config.modo_simulado()
    if not simulado and not config.hay_clave():
        raise ServicioNoDisponible("falta GEMINI_API_KEY en .env (o usa RAG_SIMULADO=1)")
    vector_store = indice.cargar_vectorstore(simulado)
    if vector_store._collection.count() == 0:
        if not simulado:
            raise ServicioNoDisponible("el indice esta vacio: corre `python gestionar.py indexar`")
        vector_store = indice.indexar(simulado=True)
    return Motor(vector_store, crear_modelo(simulado), simulado)


def renumerar_citas(texto: str, citas: dict[int, dict]) -> tuple[str, list[dict]]:
    """Deja en la respuesta solo citas válidas, numeradas 1..m en orden de aparición,
    y devuelve los metadatos de esos m fragmentos en ese mismo orden."""
    nuevo_numero: dict[int, int] = {}

    def reemplazar(m):
        numeros = [int(n) for n in re.split(r"\s*,\s*", m.group(1)) if int(n) in citas]
        for n in numeros:
            nuevo_numero.setdefault(n, len(nuevo_numero) + 1)
        return "".join(f"[{nuevo_numero[n]}]" for n in dict.fromkeys(numeros))

    texto = PATRON_CITA.sub(reemplazar, texto)
    return texto, [citas[n] for n in nuevo_numero]


def a_fuente(meta: dict) -> dict:
    return {
        "titulo": meta["titulo"],
        "doi": meta.get("doi") or None,
        "cita": meta["cita"],
        "locator": meta.get("locator") or None,
        "fragmento_id": meta["fragmento_id"],
        "alcance": meta.get("limits") or None,
    }


def _nombre_modelo(motor: Motor) -> str:
    return "simulado" if motor.simulado else config.MODELO_CHAT


def _cerrar(texto: str, fuentes: list[dict], resultado: str) -> tuple[str, list[dict]]:
    """Anota cómo terminó la consulta en el registro de interacciones y devuelve la respuesta."""
    anotar(resultado=resultado, fuentes=[f["fragmento_id"] for f in fuentes],
           respuesta_len=len(texto), respuesta_hash=generar_huella(texto))
    return texto, fuentes


def responder(pregunta: str, contexto: str | None = None,
              motor: Motor | None = None) -> tuple[str, list[dict]]:
    """Devuelve (texto con citas [n], fuentes). Lanza ServicioNoDisponible si no se puede responder.

    `contexto` es opcional y lo manda quien llama (p. ej. el resultado de clasificar un genoma). Llega al
    prompt como bloque <muestra> para enfocar la respuesta, pero NO entra en la búsqueda: lo que se busca
    en el índice es solo la pregunta, para que el contexto no desvíe los fragmentos recuperados.
    """
    token = trace_id_var.set(f"trace-{uuid.uuid4().hex[:8]}")
    tiempos = {}
    contexto = (contexto or "").strip() or None
    try:
        evento("consulta_recibida", pregunta_len=len(pregunta), query_hash=generar_huella(pregunta),
               contexto_len=len(contexto) if contexto else 0)
        anotar(trace_id=trace_id_var.get(), entrada_len=len(pregunta), entrada_hash=generar_huella(pregunta),
               contexto_len=len(contexto) if contexto else 0)

        # Inyección directa: se bloquea antes de buscar, así no gasta ni el embedding
        if patrones := detectar_inyeccion(pregunta):
            evento("pregunta_bloqueada_por_inyeccion", n_patrones=len(patrones))
            accion("filtro_inyeccion", {"objetivo": "pregunta"},
                   f"{len(patrones)} patron(es) detectado(s): consulta bloqueada")
            return _cerrar(CONSULTA_BLOQUEADA, [], "bloqueada")
        accion("filtro_inyeccion", {"objetivo": "pregunta"}, "sin patrones")

        # En el contexto se descarta el bloque, no la consulta: la pregunta sigue siendo legítima
        # (mismo criterio que con un fragmento contaminado, más abajo)
        if contexto and (patrones := detectar_inyeccion(contexto)):
            evento("contexto_descartado_por_inyeccion", n_patrones=len(patrones))
            accion("filtro_inyeccion", {"objetivo": "contexto"},
                   f"{len(patrones)} patron(es) detectado(s): contexto descartado")
            contexto = None
        elif contexto:
            accion("filtro_inyeccion", {"objetivo": "contexto"}, "sin patrones")

        motor = motor or obtener_motor()
        inicio = time.perf_counter()
        try:
            recuperados = motor.vector_store.similarity_search(pregunta, k=K)
        except Exception as error:
            evento("error_recuperacion", tipo_error=type(error).__name__)
            accion("buscar_fragmentos", {"k": K}, f"error: {type(error).__name__}")
            raise ServicioNoDisponible(_motivo(error, "no se pudo consultar el indice")) from error
        tiempos["recuperacion_ms"] = round((time.perf_counter() - inicio) * 1000, 1)
        accion("buscar_fragmentos", {"k": K},
               "recuperados: " + (", ".join(d.metadata.get("fragmento_id", "?") for d in recuperados) or "ninguno"))

        # Inyección indirecta: se descarta el fragmento contaminado, no la consulta
        limpios = [d for d in recuperados if not detectar_inyeccion(d.page_content)]
        evento("contexto_filtrado", recuperados=[d.metadata.get("fragmento_id") for d in recuperados],
               n_descartados=len(recuperados) - len(limpios),
               n_con_alcance=sum(1 for d in limpios if d.metadata.get("limits")))
        accion("filtro_inyeccion", {"objetivo": "fragmentos"},
               f"descartados: {len(recuperados) - len(limpios)} de {len(recuperados)}")
        if not limpios:
            return _cerrar(SIN_INFORMACION, [], "sin_informacion")

        system, humano, citas = construir_mensajes(pregunta, limpios, contexto)
        inicio = time.perf_counter()
        try:
            respuesta = motor.modelo.invoke([SystemMessage(content=system), HumanMessage(content=humano)])
        except Exception as error:
            evento("error_generacion", tipo_error=type(error).__name__)
            accion("generar_respuesta", {"modelo": _nombre_modelo(motor)}, f"error: {type(error).__name__}")
            raise ServicioNoDisponible(_motivo(error, "el modelo no pudo generar una respuesta")) from error
        tiempos["generacion_ms"] = round((time.perf_counter() - inicio) * 1000, 1)

        uso = respuesta.usage_metadata or {}
        accion("generar_respuesta", {"modelo": _nombre_modelo(motor)},
               f"tokens de entrada: {uso.get('input_tokens')}, de salida: {uso.get('output_tokens')}")
        texto, citados = renumerar_citas(respuesta.text.strip(), citas)
        if not citados:
            # Sin ninguna cita válida no hay respaldo: se responde que no hay información
            texto = SIN_INFORMACION
            accion("verificar_citas", {}, "ninguna cita valida: respuesta reemplazada")
        else:
            accion("verificar_citas", {}, "citados: " + ", ".join(m["fragmento_id"] for m in citados))
        evento("respuesta_generada", **tiempos, input_tokens=uso.get("input_tokens"),
               output_tokens=uso.get("output_tokens"), chars_respuesta=len(texto),
               respuesta_hash=generar_huella(texto), citados=[m["fragmento_id"] for m in citados],
               con_contexto=bool(contexto), simulado=motor.simulado)
        anotar(simulado=motor.simulado)
        return _cerrar(texto, [a_fuente(m) for m in citados],
                       "respondida" if citados else "sin_informacion")
    finally:
        trace_id_var.reset(token)
