"""Generador de datos ficticios (RF-06-01, MOD-06). Reproducible: la misma semilla da los mismos
datos.

Uso, desde `backend/` y con `DATABASE_URL` en el entorno o en `backend/.env`:

    python -m scripts.seed --buildings 6043 --seed 42 --reset

- `--buildings`: edificaciones a crear (por defecto 6.043, Reporte #050)
- `--seed`: semilla aleatoria (por defecto 42)
- `--reset`: borra antes edificaciones, inspecciones y personas. **Nunca** borra usuarios (CA-7).
  Pide confirmación escribiendo el nombre del servidor de la BD, salvo con `--yes`

Las inspecciones necesitan un inspector: se reparten entre los usuarios activos que ya existan
(primero `python -m scripts.create_admin`). Todo se inserta por lotes en una sola transacción: si
algo falla, la BD queda como estaba.
"""

import argparse
import random
import sys
import time
import uuid
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from typing import Any

from faker import Faker
from sqlalchemy import func, insert, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.enums import (
    DocumentType,
    PopulationType,
    Sector,
    SpecialCondition,
    Sticker,
    Tenure,
)
from app.models import Building, Inspection, Person, Profile

# Mismo cálculo de años que `age()`, para que la edad generada sea la que muestra la app
from app.services.ages import _years_before
from app.services.people import normalize_name

DEFAULT_BUILDINGS = 6043
DEFAULT_SEED = 42
BATCH_SIZE = 1000

# Fecha de corte fija: con la misma semilla, las mismas fechas y edades, se corra cuando se corra.
# La app calcula la edad con la fecha de hoy, así que con los meses algunas personas cambian de
# rango y un RC o una TI quedan con más edad de la habitual. Para una demo de días es aceptable
REFERENCE_DATE = date(2026, 11, 28)
COLOMBIA = timezone(timedelta(hours=-5))
EARTHQUAKE_AT = datetime(2026, 8, 10, tzinfo=COLOMBIA)
# Última hora posible de una inspección: el final del día de corte
LAST_INSPECTION_AT = datetime(2026, 11, 28, 18, 0, tzinfo=COLOMBIA)

# CA-2: Reporte #050 (BRIEF §2): 1.651 rojo · 2.288 amarillo · 2.104 verde de 6.043
STICKER_WEIGHTS = {Sticker.RED: 1651, Sticker.YELLOW: 2288, Sticker.GREEN: 2104}
# FASE-05 T-19: ≈ 20 % con reinspección; de ellas, unas pocas con una tercera visita
REINSPECTION_RATE = 0.20
THIRD_VISIT_RATE = 0.15
# CA-3: 0 a 6 personas por edificación
PEOPLE_WEIGHTS = [8, 14, 20, 22, 17, 12, 7]

SECTOR_WEIGHTS = {
    Sector.HOUSING: 70,
    Sector.COMMERCIAL: 12,
    Sector.EDUCATION: 5,
    Sector.HEALTH: 3,
    Sector.INFRASTRUCTURE: 4,
    Sector.LOGISTICS: 3,
    Sector.ECONOMY: 3,
}
FLOORS_WEIGHTS = {1: 30, 2: 32, 3: 18, 4: 9, 5: 5, 6: 3, 8: 2, 12: 1}

# Barrios y corregimientos de Cali por comuna (0 = Rural), para que la consulta por comuna y
# barrio sea creíble. Los datos de cada edificación son inventados
NEIGHBORHOODS: dict[int, list[str]] = {
    0: ["La Buitrera", "Montebello", "Felidia", "La Leonera", "Pance"],
    1: ["Terrón Colorado", "Vista Hermosa"],
    2: ["Granada", "Versalles", "Santa Mónica", "San Vicente", "Juanambú"],
    3: ["San Antonio", "San Pedro", "El Peñón", "San Nicolás"],
    4: ["Popular", "Calima", "Jorge Isaacs"],
    5: ["Chiminangos", "El Sena"],
    6: ["Floralia", "Petecuy", "San Luis"],
    7: ["Alfonso López", "Puerto Mallarino"],
    8: ["Villacolombia", "El Troncal", "Primitivo Crespo"],
    9: ["Alameda", "Guayaquil", "Junín"],
    10: ["El Guabal", "Panamericano", "Departamental"],
    11: ["El Prado", "Ciudad Modelo", "Aguablanca"],
    12: ["Nueva Floresta", "Julio Rincón"],
    13: ["El Poblado", "Ulpiano Lloreda", "El Vergel"],
    14: ["Manuela Beltrán", "Alfonso Bonilla Aragón"],
    15: ["El Retiro", "Mojica", "Comuneros"],
    16: ["Mariano Ramos", "República de Israel", "Unión de Vivienda Popular"],
    17: ["El Limonar", "Caney", "La Hacienda"],
    18: ["Meléndez", "Alto Nápoles", "Los Chorros"],
    19: ["El Lido", "San Fernando Viejo", "Tequendama", "Champagnat"],
    20: ["Siloé", "Lleras Camargo", "Belén"],
    21: ["Potrero Grande", "Desepaz", "Compartir"],
    22: ["Ciudad Jardín", "Pance"],
}
STREET_TYPES = ["Calle", "Carrera", "Avenida", "Diagonal", "Transversal"]

NOTES = [
    "Grietas en muros de fachada.",
    "Fisuras diagonales en muros portantes.",
    "Desprendimiento de pañete y cielo raso.",
    "Daño en columnas del primer piso.",
    "Sin daños estructurales visibles.",
    "Asentamiento diferencial del piso.",
    "Daño en tanque elevado y cubierta.",
    "Vidrios rotos; estructura sin daño aparente.",
]

# Rango etario por edad, para que CA-3 los represente todos (RN-07)
AGE_WEIGHTS = [(0, 9, 12), (10, 17, 13), (18, 59, 55), (60, 95, 20)]
POPULATION_WEIGHTS = {
    PopulationType.CIVILIAN: 96,
    PopulationType.MILITARY: 2.5,
    PopulationType.PRISON: 1.5,
}
CONDITION_RATE = 0.15
# CA-5: números de 10 dígitos que empiezan por 9. Ninguna cédula ni NUIP colombiano emitido tiene
# esa forma, así que no corresponden a personas reales
FAKE_DOCUMENT_PREFIX = "9"


def _weighted(rng: random.Random, weights: dict[Any, float]) -> Any:
    return rng.choices(list(weights), weights=list(weights.values()))[0]


def _uuid(rng: random.Random) -> uuid.UUID:
    """UUID v4 a partir de la semilla (uuid4() no sería reproducible)."""
    return uuid.UUID(int=rng.getrandbits(128), version=4)


def _cadastral_code(rng: random.Random, comuna: int) -> str:
    """30 dígitos: municipio de Cali (76001), comuna y un consecutivo aleatorio."""
    return f"76001{comuna:02d}{rng.randrange(10**23):023d}"


def _address(rng: random.Random) -> str:
    street = rng.choice(STREET_TYPES)
    return f"{street} {rng.randint(1, 120)} # {rng.randint(1, 99)}-{rng.randint(1, 99)}"


def _inspection_dates(rng: random.Random, visits: int) -> list[datetime]:
    """Fechas al minuto, como las registraría un inspector, y estrictamente crecientes: así la
    última visita es una sola (RN-02). La primera, casi siempre en las primeras semanas."""
    total = (LAST_INSPECTION_AT - EARTHQUAKE_AT).total_seconds()
    dates = [_to_minute(EARTHQUAKE_AT + timedelta(seconds=total * rng.random() ** 2.5))]
    for _ in range(visits - 1):
        remaining = (LAST_INSPECTION_AT - dates[-1]).total_seconds()
        candidate = _to_minute(dates[-1] + timedelta(seconds=remaining * rng.uniform(0.2, 0.9)))
        dates.append(max(candidate, dates[-1] + timedelta(minutes=1)))
    return dates


def _to_minute(moment: datetime) -> datetime:
    return moment.replace(second=0, microsecond=0)


def _sticker_history(rng: random.Random, final: Sticker, visits: int) -> list[Sticker]:
    """La última visita deja el sticker vigente; las anteriores pueden diferir (p. ej. amarillo
    que pasa a rojo tras la evaluación en detalle)."""
    previous = [_weighted(rng, STICKER_WEIGHTS) for _ in range(visits - 1)]
    return [*previous, final]


def _document(
    rng: random.Random, age: int, used: set[tuple[DocumentType, str | None]]
) -> tuple[DocumentType, str | None]:
    """Tipo según la edad (RC menores de 7, TI hasta 17, CC adultos) y un número inventado, sin
    repetir dentro de la edificación (RN-06)."""
    if rng.random() < 0.04:
        return DocumentType.NONE, None
    if age < 7:
        doc_type = DocumentType.RC
    elif age < 18:
        doc_type = DocumentType.TI
    else:
        doc_type = _weighted(
            rng, {DocumentType.CC: 92, DocumentType.CE: 5, DocumentType.PASSPORT: 3}
        )
    while True:
        number = f"{FAKE_DOCUMENT_PREFIX}{rng.randrange(10**9):09d}"
        if (doc_type, number) not in used:
            used.add((doc_type, number))
            return doc_type, number


def _birth_date(rng: random.Random) -> tuple[date, int]:
    """Fecha de nacimiento con la que la persona tiene exactamente `age` años en el corte."""
    low, high, _ = rng.choices(AGE_WEIGHTS, weights=[w for *_, w in AGE_WEIGHTS])[0]
    age = rng.randint(low, high)
    latest = _years_before(REFERENCE_DATE, age)
    earliest = _years_before(REFERENCE_DATE, age + 1) + timedelta(days=1)
    return earliest + timedelta(days=rng.randint(0, (latest - earliest).days)), age


def _people(rng: random.Random, fake: Faker, building_id: uuid.UUID) -> list[dict[str, Any]]:
    count = rng.choices(range(len(PEOPLE_WEIGHTS)), weights=PEOPLE_WEIGHTS)[0]
    # Una familia comparte el primer apellido; el vínculo es el mismo para casi todos
    family_name = fake.last_name()
    household_tenure = rng.choice([Tenure.OWNER, Tenure.TENANT])
    used_documents: set[tuple[DocumentType, str | None]] = set()
    used_undocumented: set[tuple[str, date]] = set()
    people = []
    while len(people) < count:
        first_names = fake.first_name() + (f" {fake.first_name()}" if rng.random() < 0.4 else "")
        last_names = f"{family_name} {fake.last_name()}"
        birth_date, age = _birth_date(rng)
        document_type, document_number = _document(rng, age, used_documents)
        normalized = normalize_name(first_names, last_names)
        if document_type == DocumentType.NONE:
            # RN-06: sin documento, el nombre y la fecha de nacimiento no se repiten
            if (normalized, birth_date) in used_undocumented:
                continue
            used_undocumented.add((normalized, birth_date))
        conditions = (
            rng.sample(list(SpecialCondition), k=rng.choice([1, 1, 2]))
            if rng.random() < CONDITION_RATE
            else []
        )
        people.append(
            {
                "id": _uuid(rng),
                "building_id": building_id,
                "first_names": first_names,
                "last_names": last_names,
                "normalized_name": normalized,
                "document_type": document_type,
                "document_number": document_number,
                "tenure": household_tenure if rng.random() < 0.85 else rng.choice(list(Tenure)),
                "birth_date": birth_date,
                "special_conditions": conditions,
                "population_type": _weighted(rng, POPULATION_WEIGHTS),
            }
        )
    return people


def generate(
    buildings: int, seed: int, inspector_ids: list[uuid.UUID]
) -> dict[str, list[dict[str, Any]]]:
    """Filas de `buildings`, `inspections` y `people` listas para insertar. Función pura: misma
    semilla e inspectores, mismo resultado."""
    rng = random.Random(seed)
    # El inspector sale de otro generador: cuántos números consume `choice` depende de cuántos
    # usuarios haya, y no debe cambiar los demás datos de una BD a otra (CA-1)
    inspector_rng = random.Random(seed)
    fake = Faker("es_CO")
    fake.seed_instance(seed)
    inspectors = sorted(inspector_ids)

    rows: dict[str, list[dict[str, Any]]] = {"buildings": [], "inspections": [], "people": []}
    used_codes: set[str] = set()
    for _ in range(buildings):
        comuna = rng.choices(range(23), weights=[3] + [5] * 22)[0]
        code = _cadastral_code(rng, comuna)
        while code in used_codes:  # RN-01
            code = _cadastral_code(rng, comuna)
        used_codes.add(code)

        building_id = _uuid(rng)
        final = _weighted(rng, STICKER_WEIGHTS)
        visits = 1
        if rng.random() < REINSPECTION_RATE:
            visits = 3 if rng.random() < THIRD_VISIT_RATE else 2
        dates = _inspection_dates(rng, visits)
        stickers = _sticker_history(rng, final, visits)
        for inspected_at, sticker in zip(dates, stickers):
            rows["inspections"].append(
                {
                    "id": _uuid(rng),
                    "building_id": building_id,
                    "inspector_id": inspector_rng.choice(inspectors),
                    "inspected_at": inspected_at,
                    "sticker": sticker,
                    "notes": rng.choice(NOTES) if rng.random() < 0.6 else None,
                }
            )
        rows["buildings"].append(
            {
                "id": building_id,
                "cadastral_code": code,
                "address": _address(rng),
                "comuna": comuna,
                "neighborhood": rng.choice(NEIGHBORHOODS[comuna]),
                "sector": _weighted(rng, SECTOR_WEIGHTS),
                "floors": _weighted(rng, FLOORS_WEIGHTS),
                # RN-08: coberturas independientes
                "is_insured": rng.random() < 0.25,
                "has_mortgage": rng.random() < 0.20,
                "has_leasing": rng.random() < 0.05,
                # RN-02: el vigente es el de la inspección más reciente
                "current_sticker": final,
                "last_inspection_at": dates[-1],
            }
        )
        rows["people"].extend(_people(rng, fake, building_id))
    return rows


def reset(db: Session) -> None:
    """CA-7: borra edificaciones, inspecciones y personas; los usuarios (`profiles`) quedan."""
    db.execute(text("TRUNCATE inspections, people, buildings"))


def load(db: Session, rows: dict[str, list[dict[str, Any]]]) -> None:
    """Inserta por lotes. Las edificaciones van primero por las llaves foráneas."""
    for model, key in ((Building, "buildings"), (Inspection, "inspections"), (Person, "people")):
        batch = rows[key]
        for start in range(0, len(batch), BATCH_SIZE):
            db.execute(insert(model), batch[start : start + BATCH_SIZE])


def seed_database(
    db: Session, buildings: int, seed: int, reset_first: bool
) -> dict[str, list[dict[str, Any]]]:
    """Genera y carga en una sola transacción. Devuelve las filas creadas."""
    inspector_ids = list(db.scalars(select(Profile.id).where(Profile.is_active.is_(True))))
    if not inspector_ids:
        raise RuntimeError(
            "No hay usuarios activos para firmar las inspecciones. Corra antes "
            "`python -m scripts.create_admin`."
        )
    if reset_first:
        reset(db)
    else:
        existing = db.scalar(select(func.count()).select_from(Building))
        if existing:
            raise RuntimeError(
                f"Ya hay {existing} edificaciones. Use --reset para reemplazarlas; sin él los "
                "códigos catastrales podrían repetirse (RN-01)."
            )
    rows = generate(buildings, seed, inspector_ids)
    load(db, rows)
    db.commit()
    return rows


def _summary(rows: dict[str, list[dict[str, Any]]], seconds: float) -> str:
    stickers = Counter(b["current_sticker"] for b in rows["buildings"])
    reinspected = len(rows["inspections"]) - len(rows["buildings"])
    return (
        f"Cargadas {len(rows['buildings'])} edificaciones "
        f"(rojo {stickers[Sticker.RED]} · amarillo {stickers[Sticker.YELLOW]} · "
        f"verde {stickers[Sticker.GREEN]}), {len(rows['inspections'])} inspecciones "
        f"({reinspected} reinspecciones) y {len(rows['people'])} personas en {seconds:.1f} s."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Carga datos ficticios (RF-06-01).")
    parser.add_argument("--buildings", type=int, default=DEFAULT_BUILDINGS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument(
        "--reset", action="store_true", help="borra los datos previos (no los usuarios)"
    )
    parser.add_argument("--yes", action="store_true", help="no pide confirmación para --reset")
    args = parser.parse_args(argv)
    if args.buildings < 1:
        parser.error("--buildings debe ser al menos 1")

    # Solo el servidor, nunca el usuario ni la contraseña
    host = make_url(settings.database_url).host or "local"
    print(f"Base de datos: {host}")
    if args.reset and not args.yes:
        answer = input(f"--reset borra edificaciones, inspecciones y personas. Escriba {host}: ")
        if answer.strip() != host:
            print("Cancelado: no se cambió nada.", file=sys.stderr)
            return 1

    started = time.perf_counter()
    try:
        with SessionLocal() as db:
            rows = seed_database(db, args.buildings, args.seed, args.reset)
    except RuntimeError as exc:
        print(exc, file=sys.stderr)
        return 1
    print(_summary(rows, time.perf_counter() - started))
    return 0


if __name__ == "__main__":
    sys.exit(main())
