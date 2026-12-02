"""Anonimiza los registros de clientes con transformaciones SQLite."""

from pathlib import Path
import csv
import secrets
import sqlite3


ACTIVITY_DIR = Path(__file__).resolve().parents[1]
RAW_FILE = ACTIVITY_DIR / "data" / "raw.csv"
OUTPUT_FILE = ACTIVITY_DIR / "submission" / "anonymized.csv"

OUTPUT_COLUMNS = [
    "loyalty_card_number",
    "annual_spend",
    "customer_id",
    "age_group",
    "region",
    "occupation_group",
]


def _customer_ids(count):
    """Genera seudónimos aleatorios independientes de los datos personales."""
    values = set()
    while len(values) < count:
        values.add(f"CUST-{secrets.token_hex(6).upper()}")
    return list(values)


def main():
    with RAW_FILE.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames:
            raise ValueError("El archivo raw.csv no tiene encabezados.")
        rows = list(reader)

    pseudonyms = _customer_ids(len(rows))
    with sqlite3.connect(":memory:") as connection:
        connection.execute(
            """
            CREATE TABLE raw_customers (
                name TEXT,
                document_id TEXT,
                email TEXT,
                loyalty_card_number TEXT,
                age INTEGER,
                city TEXT,
                occupation TEXT,
                annual_spend INTEGER,
                customer_id TEXT
            )
            """
        )
        connection.executemany(
            """
            INSERT INTO raw_customers
            (name, document_id, email, loyalty_card_number, age, city,
             occupation, annual_spend, customer_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    row["name"],
                    row["document_id"],
                    row["email"],
                    row["loyalty_card_number"],
                    int(row["age"]),
                    row["city"],
                    row["occupation"],
                    int(row["annual_spend"]),
                    pseudonyms[index],
                )
                for index, row in enumerate(rows)
            ],
        )

        anonymized_rows = connection.execute(
            """
            SELECT
                '********' || substr(
                    printf('%012d', CAST(loyalty_card_number AS INTEGER)), -4, 4
                ) AS loyalty_card_number,
                annual_spend,
                customer_id,
                CAST((age / 10) * 10 AS TEXT) || '-' ||
                    CAST(((age / 10) * 10) + 9 AS TEXT) AS age_group,
                CASE
                    WHEN city IN ('Cartagena', 'Barranquilla') THEN 'Caribe'
                    WHEN city = 'Cali' THEN 'Pacífica'
                    ELSE 'Andina'
                END AS region,
                CASE
                    WHEN occupation IN ('Comerciante', 'Técnico electricista')
                        THEN 'Comercio y oficios'
                    WHEN occupation IN ('Médico', 'Enfermera', 'Docente')
                        THEN 'Salud y educación'
                    WHEN occupation IN ('Ingeniero de sistemas', 'Diseñadora gráfica')
                        THEN 'Tecnología y diseño'
                    ELSE 'Servicios profesionales'
                END AS occupation_group
            FROM raw_customers
            ORDER BY rowid
            """
        ).fetchall()

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_FILE.open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(OUTPUT_COLUMNS)
        writer.writerows(anonymized_rows)


if __name__ == "__main__":
    main()
