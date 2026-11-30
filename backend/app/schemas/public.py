"""Schemas: Área pública: cifras agregadas sin datos personales (MOD-05).

Esquema cerrado (API §3.1, RN-09): solo conteos y una fecha. Ningún campo puede llevar nombres,
documentos, direcciones ni códigos catastrales; una prueba lo verifica (RF-05-02 CA-2).
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.enums import AgeRange


class _Closed(BaseModel):
    """Base de las cifras públicas: rechaza cualquier campo que no esté declarado."""

    model_config = ConfigDict(extra="forbid")


class StickerCounts(_Closed):
    """Edificaciones por color de sticker vigente."""

    green: int = 0
    yellow: int = 0
    red: int = 0


class ComunaStats(StickerCounts):
    """Fila de la tabla por comuna (RF-05-01 CA-2). `comuna` 0 = Rural."""

    comuna: int
    total: int


class PeopleByAgeRange(_Closed):
    """Personas registradas por rango etario (RF-05-01 CA-3). Las claves de la respuesta son
    los rangos de RF-03-03 ("0-9", "10-17", "18-59", "60+")."""

    model_config = ConfigDict(serialize_by_alias=True, validate_by_name=True)

    child: int = Field(0, alias=AgeRange.CHILD.value)
    adolescent: int = Field(0, alias=AgeRange.ADOLESCENT.value)
    adult: int = Field(0, alias=AgeRange.ADULT.value)
    senior: int = Field(0, alias=AgeRange.SENIOR.value)


class PublicStats(_Closed):
    """RF-05-01: cifras de la página de entrada (API §3.1)."""

    total_inspected: int
    by_sticker: StickerCounts
    by_comuna: list[ComunaStats]
    people_by_age_range: PeopleByAgeRange
    # `None` mientras no haya inspecciones ni personas registradas
    last_updated_at: datetime | None
