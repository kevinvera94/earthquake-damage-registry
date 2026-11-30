"""Reglas de la inspección: fecha válida (RF-02-04 CA-2) y sticker vigente (RN-02, DEC-005).

Lógica pura, como `ages.py`: reciben `now` y los valores a comparar para poder probarlas
(CODING-STANDARDS §1.2). Viven aparte de `inspections.py` porque las usa también el schema
de entrada, y así no hay importación circular entre schema y servicio.
"""

from datetime import datetime

from app.services.ages import COLOMBIA_TZ

# RF-02-04 CA-2: el sismo fue el 10-ago-2026; la cota es la medianoche en Colombia, igual que el
# CHECK `ck_inspections_after_earthquake` de la BD
EARTHQUAKE_AT = datetime(2026, 8, 10, tzinfo=COLOMBIA_TZ)


def check_inspected_at(inspected_at: datetime, now: datetime) -> datetime:
    """RF-02-04 CA-2: la fecha no puede ser anterior al sismo ni futura. Lanza `ValueError` con el
    mensaje para el usuario; el schema lo convierte en 422."""
    if inspected_at < EARTHQUAKE_AT:
        raise ValueError("La fecha de la inspección no puede ser anterior al 10 de agosto de 2026.")
    if inspected_at > now:
        raise ValueError("La fecha de la inspección no puede ser futura.")
    return inspected_at


def replaces_current_sticker(inspected_at: datetime, last_inspection_at: datetime | None) -> bool:
    """RN-02: la inspección pasa a ser la vigente si es la primera o si no es anterior a la última
    (DATA-MODEL §4.1). Una inspección atrasada solo entra al historial."""
    return last_inspection_at is None or inspected_at >= last_inspection_at
