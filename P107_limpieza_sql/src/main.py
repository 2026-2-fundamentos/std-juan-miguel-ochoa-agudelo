"""Limpia las ventas con SQLite y exporta un CSV normalizado."""

from pathlib import Path
import csv
import sqlite3
import re
from datetime import datetime

ACTIVITY_DIR = Path(__file__).resolve().parents[1]
DATA_FILE = ACTIVITY_DIR / "data" / "ventas.csv"
OUTPUT_FILE = ACTIVITY_DIR / "submission" / "ventas.csv"
COLUMNS = [
    "supplier_id", "supplier", "country", "city", "purchase_date",
    "amount", "discount", "weight", "units", "unit_price", "contact_email",
]
DATE_FORMATS = (
    "%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%m/%d/%Y",
    "%d-%m-%Y", "%d-%m-%y", "%d.%m.%Y",
)


def _parse_date(value):
    value = (value or "").strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def _number(value):
    original = (value or "").strip()
    if not original or original.upper() in {"N/A", "NA", "NONE", "NULL"}:
        return None
    multiplier = 1000 if re.search(r"k\s*$", original, re.IGNORECASE) else 1
    text = original.replace("$", "").replace("COP", "").strip()
    text = re.sub(r"k\s*$", "", text, flags=re.IGNORECASE).strip()
    negative = text.startswith("(") and text.endswith(")")
    text = text.strip("()").replace(" ", "")
    text = re.sub(r"[^0-9.,+\-]", "", text)
    if not text:
        return None

    if "," in text and "." in text:
        # El separador más a la derecha suele ser el decimal.
        decimal_sep = "." if text.rfind(".") > text.rfind(",") else ","
        group_sep = "," if decimal_sep == "." else "."
        text = text.replace(group_sep, "")
        if decimal_sep == ",":
            text = text.replace(",", ".")
    elif "," in text:
        pieces = text.split(",")
        if len(pieces) > 2 or (len(pieces[-1]) == 3 and len(pieces[0]) <= 3):
            text = "".join(pieces)
        else:
            text = ".".join(pieces)
    elif "." in text:
        pieces = text.split(".")
        if len(pieces) > 2 and len(pieces[-1]) == 2 and all(
            len(piece) == 3 for piece in pieces[1:-1]
        ):
            text = "".join(pieces[:-1]) + "." + pieces[-1]
        elif len(pieces) > 2 or (
            len(pieces) == 2 and len(pieces[-1]) == 3 and len(pieces[0]) <= 3
        ):
            text = "".join(pieces)
    try:
        number = float(text)
        return -abs(number) * multiplier if negative else number * multiplier
    except ValueError:
        return None


def _discount(value):
    original = (value or "").strip()
    if not original or original.upper() in {"N/A", "NA", "NONE", "NULL"}:
        return None
    number = _number(original)
    if number is None:
        return None
    if "%" in original or number > 1:
        number /= 100
    return number if 0 <= number <= 1 else None


def _weight(value):
    original = (value or "").strip().lower().replace(",", ".")
    number = _number(original)
    if number is None or number < 0:
        return None
    if "ton" in original:
        number *= 1000
    elif "g" in original and "kg" not in original:
        number /= 1000
    return number


def main():
    # Se importa el CSV crudo a SQLite y allí se normalizan texto y país.
    with DATA_FILE.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        source_columns = reader.fieldnames
        if not source_columns:
            raise ValueError("El archivo de ventas no tiene encabezados.")
        rows = list(reader)

    normalized_headers = {name: name.strip().lower().replace(" ", "_") for name in source_columns}
    with sqlite3.connect(":memory:") as connection:
        connection.execute(
            "CREATE TABLE raw_sales (" +
            ", ".join('"' + normalized_headers[name] + '" TEXT' for name in source_columns) +
            ")"
        )
        fields = list(normalized_headers.values())
        placeholders = ", ".join("?" for _ in fields)
        insert_sql = (
            "INSERT INTO raw_sales (" +
            ", ".join('"' + field + '"' for field in fields) +
            f") VALUES ({placeholders})"
        )
        connection.executemany(
            insert_sql,
            [[row.get(name, "") for name in source_columns] for row in rows],
        )
        sql_columns = ", ".join('"' + field + '"' for field in fields)
        raw_rows = connection.execute(f"SELECT {sql_columns} FROM raw_sales").fetchall()

    index = {field: position for position, field in enumerate(fields)}
    city_map = {
        "bogota": "Bogotá", "medellin": "Medellín",
        "sopo": "Sopó", "tenjo": "Tenjo",
    }
    cleaned = []
    for row in raw_rows:
        supplier = re.sub(r"\s+", " ", (row[index["supplier"]] or "")).strip()
        city_raw = re.sub(r"\s+", " ", (row[index["city"]] or "")).strip()
        city_key = city_raw.casefold()
        city_key = (city_key.replace("á", "a").replace("é", "e")
                    .replace("í", "i").replace("ó", "o").replace("ú", "u"))
        country_raw = (row[index["country"]] or "").strip().upper()
        country = "COL" if country_raw in {"COL", "CO", "COLOMBIA"} else None
        purchase_date = _parse_date(row[index["purchase_date"]])
        supplier_id = (row[index["supplier_id"]] or "").strip()
        units = _number(row[index["units"]])
        amount = _number(row[index["amount"]])
        unit_price = _number(row[index["unit_price"]])
        email = (row[index["contact_email"]] or "").strip()
        if email.lower() == "sin correo":
            email = ""
        cleaned.append((
            supplier_id, supplier, country, city_map.get(city_key),
            purchase_date, amount, _discount(row[index["discount"]]),
            _weight(row[index["weight"]]), units, unit_price, email,
        ))

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_FILE.open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(COLUMNS)
        writer.writerows(cleaned)


if __name__ == "__main__":
    main()
