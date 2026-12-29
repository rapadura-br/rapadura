"""A made-up employees file, in the format of the Câmara open data."""

OFFICE = "https://dadosabertos.camara.leg.br/api/v2/deputados/7"
_HEADER = (
    "ponto;codGrupo;grupo;nome;cargo;lotacao;atoNomeacao;dataNomeacao;dataInicioHistorico;dataPubNomeacao;funcao;"
    "uriLotacao"
)


def _line(fields: list[str]) -> str:
    return ";".join(f'"{value}"' for value in fields)


def staff_line(
    name: str, *, group: str = "6", office: str = OFFICE, appointed: str = "2026-02-05", since: str = "2023-02-01"
) -> str:
    return _line(
        ["P_99", group, "Grupo", name, "SP01", "Gabinete", "Ato", appointed, since, appointed, "FUNCAO", office]
    )


def staff_file(*lines: str) -> bytes:
    return ("\ufeff" + "\n".join([_line(_HEADER.split(";")), *lines]) + "\n").encode()
