"""El contrato del servicio: qué entra y qué sale de cada endpoint."""
from pydantic import BaseModel, ConfigDict, Field


class Consulta(BaseModel):
    # Recorta espacios antes de validar: "   " queda vacía y se rechaza
    model_config = ConfigDict(str_strip_whitespace=True)

    # 500 caracteres como máximo: cada consulta real termina en una llamada al modelo, que se paga por token
    pregunta: str = Field(
        min_length=3,
        max_length=500,
        description="Pregunta sobre las publicaciones del complejo Pseudomonas syringae, entre 3 y 500 caracteres.",
        examples=["¿Qué genes se usan para identificar Pseudomonas syringae pv. syringae por PCR?"],
    )
    contexto: str | None = Field(
        default=None,
        max_length=2000,
        description="Opcional: datos de la muestra sobre la que se pregunta, como el resultado de una "
                    "clasificación de genoma. Enfoca la respuesta y permite nombrar la muestra, pero no es "
                    "una fuente (no se cita) y no cambia los fragmentos que se recuperan: la búsqueda en el "
                    "índice usa solo la pregunta. Hasta 2000 caracteres.",
        examples=["Muestra GCF_009898615: grupo filogenético PG2, subgrupo PG2a por PCR in silico. "
                  "Referencia más cercana: P. syringae pv. syringae BC-0269 (98.90 % ANI), hospedero "
                  "Corylus avellana. Cepa chilena más cercana: psA1M246 (98.97 % ANI)."],
    )


class Fuente(BaseModel):
    titulo: str = Field(description="Título de la publicación citada.")
    doi: str | None = Field(
        default=None, description="DOI de la publicación citada; null si no tiene (p. ej. la tabla de genomas)."
    )
    cita: str = Field(description="Cita corta, autor y año, como 'Correa et al., 2026'.")
    locator: str | None = Field(
        default=None, description="Volumen y páginas o número de artículo en la revista, como '15:552'."
    )
    fragmento_id: str = Field(description="Id del fragmento del corpus que respalda la cita, como 'correa-01'.")
    alcance: str | None = Field(
        default=None,
        description="Límite de lo que el fragmento permite afirmar (campo 'limits' del corpus); null si no tiene.",
    )
    pagina: int | None = Field(
        default=None, ge=1,
        description="Página del PDF de donde sale la afirmación; null porque el corpus actual no registra páginas.",
    )


class Respuesta(BaseModel):
    respuesta: str = Field(
        description="Texto de la respuesta; cada afirmación lleva su cita [n], que apunta al elemento n de 'fuentes'."
    )
    fuentes: list[Fuente] = Field(
        description="Fragmentos y publicaciones que respaldan la respuesta, en el orden de las citas; vacía si no hay."
    )


class CampoFicha(BaseModel):
    valor: str = Field(description="Dato extraído de la publicación.")
    pagina: int = Field(ge=1, description="Página del archivo PDF de donde sale el dato.")


class FichaPublicacion(BaseModel):
    doi: str = Field(description="DOI de la publicación.")
    titulo: str = Field(description="Título de la publicación.")
    organismo: CampoFicha = Field(description="Organismo o patovar estudiado.")
    hospedero: CampoFicha = Field(description="Planta hospedera de los aislados.")
    metodo_identificacion: CampoFicha = Field(description="Método usado para identificar los aislados.")
    genes_o_partidores: CampoFicha = Field(description="Genes marcadores o partidores de PCR usados.")
    resultado_principal: CampoFicha = Field(description="Resultado principal de la publicación.")


class CampoInvalido(BaseModel):
    campo: str = Field(description="Campo que no cumple la regla.")
    problema: str = Field(description="Qué regla incumple.")


class ErrorRespuesta(BaseModel):
    codigo: str = Field(description="Código estable del error, para comparar desde un programa.")
    mensaje: str = Field(description="Explicación legible del error.")
    campos: list[CampoInvalido] | None = Field(default=None, description="Detalle por campo, solo en errores 422.")
