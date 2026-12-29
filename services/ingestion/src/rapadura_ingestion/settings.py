"""Runtime configuration: `RAPADURA_*` variables, validated at startup (arch-spine conventions, INV-7)."""

from __future__ import annotations

from urllib.parse import urlparse

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from rapadura_ingestion.fetch import RETRY_DELAYS_S


class Settings(BaseSettings):
    """Credentials never live here: S3 keys come from the standard AWS_* variables read by boto3."""

    model_config = SettingsConfigDict(env_prefix="RAPADURA_", extra="ignore", frozen=True, hide_input_in_errors=True)

    storage_uri: str = Field(min_length=1)
    ceap_base_url: str = "https://www.camara.leg.br/cotas"
    ceap_years: int = Field(default=4, ge=1, le=30)
    # JSON list, e.g. RAPADURA_DOWNLOAD_RETRY_DELAYS_S='[10, 60]'; '[]' turns retries off.
    download_retry_delays_s: tuple[float, ...] = Field(default=RETRY_DELAYS_S, max_length=5)

    @field_validator("storage_uri")
    @classmethod
    def _storage_scheme(cls, value: str) -> str:
        if urlparse(value).scheme not in {"file", "s3"}:
            raise ValueError("RAPADURA_STORAGE_URI must be file://... or s3://...")
        return value

    @field_validator("download_retry_delays_s")
    @classmethod
    def _sane_delays(cls, value: tuple[float, ...]) -> tuple[float, ...]:
        if any(not 0 <= delay <= 600 for delay in value):
            raise ValueError("RAPADURA_DOWNLOAD_RETRY_DELAYS_S entries must be between 0 and 600 seconds")
        return value

    @field_validator("ceap_base_url")
    @classmethod
    def _http_only(cls, value: str) -> str:
        if urlparse(value).scheme not in {"http", "https"}:
            raise ValueError("RAPADURA_CEAP_BASE_URL must be http:// or https://")
        return value.rstrip("/")


class PersonKeySettings(Settings):
    """Jobs that name people also need the secret behind the keys. Losing it means writing their packages again."""

    person_key_secret: SecretStr = Field(min_length=32)


class DonationsSettings(PersonKeySettings):
    tse_base_url: str = "https://cdn.tse.jus.br/estatistica/sead/odsele/prestacao_contas"
    deputies_url: str = "https://dadosabertos.camara.leg.br/arquivos/deputados/csv/deputados.csv"

    @field_validator("tse_base_url", "deputies_url")
    @classmethod
    def _donations_http_only(cls, value: str) -> str:
        if urlparse(value).scheme not in {"http", "https"}:
            raise ValueError("the addresses of the donations job must be http:// or https://")
        return value.rstrip("/")


class PartnersSettings(PersonKeySettings):
    receita_base_url: str = (
        "https://arquivos.receitafederal.gov.br/public.php/dav/files/gn672Ad4CF8N6TK/Dados/Cadastros/CNPJ"
    )

    @field_validator("receita_base_url")
    @classmethod
    def _receita_http_only(cls, value: str) -> str:
        if urlparse(value).scheme not in {"http", "https"}:
            raise ValueError("RAPADURA_RECEITA_BASE_URL must be http:// or https://")
        return value.rstrip("/")


class OfficeStaffSettings(PersonKeySettings):
    office_staff_url: str = "https://dadosabertos.camara.leg.br/arquivos/funcionarios/csv/funcionarios.csv"

    @field_validator("office_staff_url")
    @classmethod
    def _office_staff_http_only(cls, value: str) -> str:
        if urlparse(value).scheme not in {"http", "https"}:
            raise ValueError("RAPADURA_OFFICE_STAFF_URL must be http:// or https://")
        return value
