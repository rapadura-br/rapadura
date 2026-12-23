"""Shared contracts library: package protocol (AD-15) and proto->Arrow bridge (AD-14).

Services read and write packages only through this library (INV-11): `storage` is the I/O seam, `schema` maps
row messages to Arrow, `package` writes runs, resolves `_LATEST` and stores raw files. Shared test support
lives in `rapadura_testing`.
"""

__version__ = "0.3.0"  # x-release-please-version
