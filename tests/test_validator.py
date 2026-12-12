"""Tests for dartfx.dcat.validator."""

from __future__ import annotations

from dartfx.dcat import validate_dcat
from dartfx.utils.validation import ValidationReport


def test_validate_dcat_valid_minimal_w3c() -> None:
    ttl = """
    @prefix dcat: <http://www.w3.org/ns/dcat#> .
    @prefix dct: <http://purl.org/dc/terms/> .
    <https://example.org/ds/1> a dcat:Dataset ;
        dct:title "Example Dataset" ;
        dct:description "A minimal DCAT dataset." ;
        dct:publisher <https://example.org/org/1> ;
        dct:license <https://spdx.org/licenses/CC-BY-4.0> ;
        dcat:distribution <https://example.org/dist/1> .
    <https://example.org/dist/1> a dcat:Distribution ;
        dcat:accessURL <https://example.org/data.csv> .
    """
    report = validate_dcat(ttl, profile="w3c")
    assert isinstance(report, ValidationReport)
    assert report.summary.valid is True
    assert report.spec == "dcat@3.0:w3c"
    assert report.summary.score is not None
    assert "Validation Report" in report.to_markdown()


def test_validate_dcat_missing_title_fails_shacl() -> None:
    ttl = """
    @prefix dcat: <http://www.w3.org/ns/dcat#> .
    <https://example.org/ds/2> a dcat:Dataset .
    """
    report = validate_dcat(ttl, profile="ap")
    assert report.summary.valid is False
    assert any("shacl" in i.code for i in report.issues)
