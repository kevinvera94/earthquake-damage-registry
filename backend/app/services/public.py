"""Servicio: Área pública: cifras agregadas sin datos personales (MOD-05).

Solo hace consultas de conteo agrupado (RN-09): ninguna lee nombres, documentos, direcciones ni
códigos catastrales. La agregación final la hace `services/stats.py`.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.enums import AgeRange
from app.models import Building, Inspection, Person
from app.schemas.public import PublicStats
from app.services.ages import today_colombia
from app.services.stats import age_range_condition, build_stats


def get_public_stats(db: Session) -> PublicStats:
    """RF-05-01: cifras de la página de entrada. Se calculan en cada petición desde lo
    registrado, sin intervención manual (RF-05-03 CA-2)."""
    # Solo cuentan como inspeccionadas las edificaciones con sticker vigente (API §3.1)
    counts = db.execute(
        select(Building.comuna, Building.current_sticker, func.count())
        .where(Building.current_sticker.is_not(None))
        .group_by(Building.comuna, Building.current_sticker)
    ).all()

    # Un solo recorrido de `people` con un COUNT filtrado por rango etario
    today = today_colombia()
    ranges = list(AgeRange)
    age_row = db.execute(
        select(*(func.count().filter(age_range_condition(r, today)) for r in ranges))
    ).one()

    # API §3.1: la inspección o el cambio de persona más reciente (RF-05-01 CA-4)
    last_updated_at = db.scalar(
        select(
            func.greatest(
                select(func.max(Inspection.created_at)).scalar_subquery(),
                select(func.max(Person.updated_at)).scalar_subquery(),
            )
        )
    )

    return build_stats(
        counts,
        dict(zip(ranges, age_row, strict=True)),
        last_updated_at,
    )
