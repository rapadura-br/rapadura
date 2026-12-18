"""The service package installs and imports, and the release-please version reaches its metadata."""

import importlib
import importlib.metadata
import re

import pytest

pytestmark = pytest.mark.unit


def test_package_imports_and_has_a_semver_version() -> None:
    module = importlib.import_module("rapadura_intelligence")
    assert module.__doc__
    assert re.fullmatch(r"\d+\.\d+\.\d+", importlib.metadata.version("rapadura-intelligence"))
