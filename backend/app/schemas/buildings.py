"""Schemas: Edificaciones: búsqueda, registro, edición, consulta y PDF (MOD-02, MOD-04)."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.enums import (
    MAX_COMUNA,
    RURAL_COMUNA,
    AgeRange,
    PopulationType,
    Sector,
    SpecialCondition,
    Sticker,
    Tenure,
)
from app.schemas.inspections import InspectionOut
from app.schemas.people import PersonOut

# Texto obligatorio: sin espacios sobrantes y no vacío
RequiredText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
# Comuna de Cali: 1..22; 0 = Rural (DATA-MODEL §2)
Comuna = Annotated[int, Field(ge=RURAL_COMUNA, le=MAX_COMUNA)]
# RF-02-02 CA-4: entero ≥ 1. La cota superior es la de la columna `smallint`
Floors = Annotated[int, Field(ge=1, le=32767)]


class BuildingCreate(BaseModel):
    """RF-02-02: edificación nueva. Campos desconocidos → 422: el sticker vigente no se envía,
    solo cambia registrando una inspección (RN-03)."""

    model_config = ConfigDict(extra="forbid")

    cadastral_code: RequiredText
    address: RequiredText
    comuna: Comuna
    neighborhood: RequiredText
    sector: Sector
    floors: Floors
    # RN-08 / RF-02-02 CA-3: coberturas independientes, por defecto "No"
    is_insured: bool = False
    has_mortgage: bool = False
    has_leasing: bool = False


class BuildingUpdate(BaseModel):
    """RF-02-03: edición parcial. `cadastral_code` (CA-1) y el sticker (CA-2, RN-03) no son
    campos de este schema: enviarlos responde 422."""

    model_config = ConfigDict(extra="forbid")

    address: RequiredText | None = None
    comuna: Comuna | None = None
    neighborhood: RequiredText | None = None
    sector: Sector | None = None
    floors: Floors | None = None
    is_insured: bool | None = None
    has_mortgage: bool | None = None
    has_leasing: bool | None = None

    @model_validator(mode="after")
    def _fields_not_null(self) -> Self:
        """Un campo puede omitirse, pero no enviarse en `null`: todos son obligatorios."""
        for name in self.model_fields_set:
            if getattr(self, name) is None:
                raise ValueError(f"El campo {name} no puede ser nulo.")
        return self


class BuildingOut(BaseModel):
    """Edificación con su cobertura y sticker vigente (`None` = sin inspeccionar, RF-02-05 CA-2)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    cadastral_code: str
    address: str
    comuna: int
    neighborhood: str
    sector: Sector
    floors: int
    is_insured: bool
    has_mortgage: bool
    has_leasing: bool
    current_sticker: Sticker | None
    last_inspection_at: datetime | None
    created_at: datetime
    updated_at: datetime


class BuildingDetailOut(BuildingOut):
    """RF-04-03: ficha de la edificación con el historial de inspecciones, de la más reciente a
    la más antigua (RF-02-05 CA-3)."""

    inspections: list[InspectionOut]
    people: list[PersonOut]


# ---------------------------------------------------------------------------
# Consulta con filtros (RF-04-01, RF-04-02, API §3.2)
# ---------------------------------------------------------------------------

# Página de resultados (API §1; RF-04-02 CA-2)
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100

# "none" = "Sin inspeccionar" (`current_sticker IS NULL`); no es un valor del sticker
NO_STICKER = "none"
StickerFilter = Sticker | Literal["none"]


# Tope de página: con `MAX_PAGE_SIZE` el OFFSET queda muy lejos del límite de `bigint` de
# PostgreSQL, y una página más allá del final simplemente llega vacía
MAX_PAGE = 100_000

# Texto de búsqueda "contiene", sin espacios sobrantes. PostgreSQL no admite el carácter NUL en
# un texto: se rechaza con 422 en lugar de llegar a la BD
SearchText = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=100, pattern=r"^[^\x00]*$")
]


def _without_blanks(value: object) -> object:
    """Quita los valores vacíos de una lista repetible (`?sticker=&sticker=red`)."""
    if isinstance(value, list):
        return [item for item in value if not (isinstance(item, str) and not item.strip())]
    return value


class BuildingFilters(BaseModel):
    """RF-04-01: parámetros de `GET /api/buildings` (API §3.2). Todos opcionales: sin filtros se
    listan todas las edificaciones (CA-3). Un parámetro ausente **o vacío** (`?comuna=`, el
    control sin seleccionar) no filtra; un booleano así es "Indiferente". Parámetros
    desconocidos → 422, para que un nombre mal escrito no devuelva resultados sin filtrar."""

    model_config = ConfigDict(extra="forbid")

    # Ubicación
    comuna: Comuna | None = None
    neighborhood: SearchText | None = None
    cadastral_code: SearchText | None = None
    # Inspección: repetible (`?sticker=red&sticker=none`)
    sticker: Annotated[list[StickerFilter], BeforeValidator(_without_blanks)] = Field(
        default_factory=list
    )
    inspected_from: date | None = None
    inspected_to: date | None = None
    # Edificación
    sector: Sector | None = None
    # Cobertura (RN-08)
    is_insured: bool | None = None
    has_mortgage: bool | None = None
    has_leasing: bool | None = None
    # Personas: una misma persona debe cumplirlos todos (CA-2)
    tenure: Tenure | None = None
    age_range: AgeRange | None = None
    special_condition: SpecialCondition | None = None
    population_type: PopulationType | None = None
    # Paginación (RF-04-02 CA-2)
    page: int = Field(1, ge=1, le=MAX_PAGE)
    page_size: int = Field(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)

    @model_validator(mode="before")
    @classmethod
    def _blank_is_absent(cls, data: object) -> object:
        """Un valor vacío o solo con espacios equivale a no enviar el parámetro."""
        if isinstance(data, dict):
            return {
                key: value
                for key, value in data.items()
                if not (isinstance(value, str) and not value.strip())
            }
        return data

    @model_validator(mode="after")
    def _dates_in_order(self) -> Self:
        if self.inspected_from and self.inspected_to and self.inspected_from > self.inspected_to:
            raise ValueError("La fecha inicial no puede ser posterior a la fecha final.")
        return self


class BuildingListItem(BaseModel):
    """RF-04-02 CA-1: fila de la tabla de resultados (API §3.2)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    cadastral_code: str
    address: str
    comuna: int
    neighborhood: str
    sector: Sector
    current_sticker: Sticker | None
    last_inspection_at: datetime | None
    people_count: int
