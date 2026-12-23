"""P2-005: RAPADURA_* variables are validated at startup."""

import pytest
from pydantic import ValidationError

from rapadura_ingestion.settings import Settings

pytestmark = [pytest.mark.unit, pytest.mark.p2]


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RAPADURA_CEAP_BASE_URL", raising=False)
    monkeypatch.delenv("RAPADURA_CEAP_YEARS", raising=False)
    monkeypatch.delenv("RAPADURA_DOWNLOAD_RETRY_DELAYS_S", raising=False)


def test_defaults_point_at_the_camara_and_four_years(storage_uri: str) -> None:
    settings = Settings()
    assert settings.storage_uri == storage_uri
    assert settings.ceap_base_url == "https://www.camara.leg.br/cotas"
    assert settings.ceap_years == 4
    assert settings.download_retry_delays_s == (10.0, 60.0)


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("RAPADURA_STORAGE_URI", "/plain/path"),
        ("RAPADURA_CEAP_BASE_URL", "file:///etc"),
        ("RAPADURA_CEAP_YEARS", "0"),
        ("RAPADURA_DOWNLOAD_RETRY_DELAYS_S", "[10, -1]"),
        ("RAPADURA_DOWNLOAD_RETRY_DELAYS_S", "[601]"),
        ("RAPADURA_DOWNLOAD_RETRY_DELAYS_S", "[1, 1, 1, 1, 1, 1]"),
    ],
)
def test_invalid_values_are_refused(monkeypatch: pytest.MonkeyPatch, variable: str, value: str) -> None:
    monkeypatch.setenv(variable, value)
    with pytest.raises(ValidationError) as rejected:
        Settings()
    assert rejected.value.errors()[0]["loc"] == (variable.removeprefix("RAPADURA_").lower(),)


def test_an_empty_delay_list_turns_retries_off(storage_uri: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RAPADURA_DOWNLOAD_RETRY_DELAYS_S", "[]")
    assert Settings().download_retry_delays_s == ()
