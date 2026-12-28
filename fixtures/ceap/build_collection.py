"""Build a temporary collections_ceap/v1 package with the ingestion interpreter."""

import argparse
import csv
import io
import os
import zipfile
from datetime import datetime
from pathlib import Path

from rapadura_ingestion.__main__ import main

BASE_URL = "https://fixture.invalid/cotas"
# Wrong check digits, in the format of the source.
INVALID_DOCUMENT = "012.345.670/0019-6"
type Row = dict[str, str]


def sample(year: int) -> list[Row]:
    with Path(__file__).with_name(f"Ano-{year}.csv").open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter=";"))


def synthetic(row: Row, registration: str, document: str) -> Row:
    return row | {
        "txNomeParlamentar": f"Fixture Deputy {registration}" if registration else "Fixture Leadership",
        "cpf": "",
        "ideCadastro": registration,
        "nuCarteiraParlamentar": "",
        "txtFornecedor": "Fixture Supplier",
        "txtCNPJCPF": document,
        "txtNumero": "123",
        "txtPassageiro": "",
        "numLote": "",
        # A leadership has no registration but may still carry a deputy id: the rule must ignore it anyway.
        "nuDeputadoId": f"90{registration}" if registration else "9099",
        "ideDocumento": "700",
        "urlDocumento": "",
    }


def archive(year: int, rows: list[Row]) -> bytes:
    text = io.StringIO()
    writer = csv.DictWriter(text, fieldnames=list(rows[0]), delimiter=";", quoting=csv.QUOTE_ALL)
    writer.writeheader()
    writer.writerows(rows)
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as zipped:
        entry = zipfile.ZipInfo(f"Ano-{year}.csv")
        zipped.writestr(entry, text.getvalue().encode("utf-8-sig"), compress_type=zipfile.ZIP_DEFLATED)
    return data.getvalue()


def build() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("now", type=datetime.fromisoformat)
    parser.add_argument("suffix")
    parser.add_argument("masked")
    parser.add_argument("--duplicates", action="store_true")
    parser.add_argument("--negative", action="store_true")
    parser.add_argument("--nullable", action="store_true")
    args = parser.parse_args()
    if not os.environ.get("RAPADURA_STORAGE_URI", "").startswith("file://"):
        parser.error("The collection fixture requires local file storage")

    valid, control, foreign = sample(2023)[:3]

    def eligible(row: Row, registration: str) -> Row:
        expense = synthetic(row, registration, INVALID_DOCUMENT)
        if args.negative:
            expense["vlrLiquido"] = "-" + row["vlrLiquido"]
        if args.nullable:
            expense.update(nuLegislatura="", codLegislatura="")
        return expense

    older = [synthetic(valid, "003", valid["txtCNPJCPF"]), synthetic(control, "004", args.masked)]
    repeated = sample(2024)[1:3]
    if args.duplicates:
        newer = [eligible(row, "001") for row in repeated]
    else:
        older.append(eligible(foreign, "001"))
        # Two registrations with the same supplier in one ZIP: authorship must not swap between lines.
        newer = [eligible(repeated[0], "002"), eligible(repeated[1], "001")]
    older.append(synthetic(foreign, "", INVALID_DOCUMENT))
    # The code the source uses for a foreign supplier is not a CNPJ.
    older.append(synthetic(foreign, "005", foreign["txtCNPJCPF"]))

    archives = {
        f"{BASE_URL}/Ano-2023.csv.zip": archive(2023, older),
        f"{BASE_URL}/Ano-2024.csv.zip": archive(2024, newer),
    }
    os.environ.update(RAPADURA_CEAP_YEARS="2", RAPADURA_CEAP_BASE_URL=BASE_URL)
    return main(clock=lambda: args.now, hex_source=lambda size: args.suffix[:size], fetch=archives.__getitem__)


if __name__ == "__main__":
    raise SystemExit(build())
