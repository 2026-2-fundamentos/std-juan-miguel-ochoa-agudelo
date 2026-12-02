"""Genera una versión anonimizada y generalizada de la base de clientes."""

from pathlib import Path
import secrets

import pandas as pd


ACTIVITY_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ACTIVITY_DIR / "data"
OUTPUT_FILE = ACTIVITY_DIR / "submission" / "anonymized.csv"

REGION_BY_CITY = {
    "Barranquilla": "Caribe",
    "Cartagena": "Caribe",
    "Cali": "Pacífica",
}
OCCUPATION_GROUP = {
    "Comerciante": "Comercio y oficios",
    "Técnico electricista": "Comercio y oficios",
    "Médico": "Salud y educación",
    "Enfermera": "Salud y educación",
    "Docente": "Salud y educación",
    "Ingeniero de sistemas": "Tecnología y diseño",
    "Diseñadora gráfica": "Tecnología y diseño",
}


def _new_customer_ids(count):
    """Crea seudónimos aleatorios sin derivarlos de identificadores personales."""
    ids = set()
    while len(ids) < count:
        ids.add(f"CUST-{secrets.token_hex(6).upper()}")
    return list(ids)


def main():
    raw = pd.read_csv(
        DATA_DIR / "raw.csv",
        dtype={"document_id": "string", "loyalty_card_number": "string"},
    )

    card_digits = (
        raw["loyalty_card_number"]
        .fillna("")
        .str.replace(r"\D", "", regex=True)
        .str.zfill(12)
        .str[-4:]
    )
    ages = pd.to_numeric(raw["age"], errors="raise").astype(int)
    lower_age = (ages // 10) * 10

    anonymized = pd.DataFrame(
        {
            "loyalty_card_number": "********" + card_digits,
            "annual_spend": raw["annual_spend"],
            "customer_id": _new_customer_ids(len(raw)),
            "age_group": lower_age.astype(str) + "-" + (lower_age + 9).astype(str),
            "region": raw["city"].map(REGION_BY_CITY).fillna("Andina"),
            "occupation_group": raw["occupation"].map(OCCUPATION_GROUP).fillna(
                "Servicios profesionales"
            ),
        }
    )

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    anonymized.to_csv(OUTPUT_FILE, index=False)


if __name__ == "__main__":
    main()
