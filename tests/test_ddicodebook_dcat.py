"""Tests for DCAT profiles and DDI-Codebook -> DCAT conversion."""

from __future__ import annotations

from pathlib import Path

import pytest

from dartfx.dcat import DcatProfile, DdiCodebookDcatConverter, codebook_to_dcat_graph, resolve_dcat_profile
from dartfx.ddi.ddicodebook import loadxml, loadxmlstring

AFG_XML_PATH = Path(__file__).parents[2] / "ddi-toolkit" / "tests" / "data" / "codebook" / "AFG_2021_WBCS_v01_M.xml"

SAMPLE_AFG_XML = """<?xml version="1.0" encoding="UTF-8"?>
<codeBook version="2.5" ID="AFG_2021_WBCS_v01_M" xml:lang="en" xmlns="ddi:codebook:2_5">
  <stdyDscr>
    <citation>
      <titlStmt><titl>World Bank Group Country Survey 2021</titl><IDNo agency="doi">10.48529/afg-2021</IDNo></titlStmt>
      <distStmt><distDate date="2021-05-27">2021-05-27</distDate></distStmt>
    </citation>
    <stdyInfo>
      <abstract>Afghanistan country survey sample metadata.</abstract>
      <sumDscr><nation abbr="AFG">Afghanistan</nation></sumDscr>
    </stdyInfo>
  </stdyDscr>
  <fileDscr ID="F1"><fileTxt><fileName>afg_2021.csv</fileName></fileTxt></fileDscr>
  <dataDscr>
    <var ID="V1" name="resp_id" files="F1" dcml="0"><labl>Respondent ID</labl><varFormat type="numeric"/></var>
    <var ID="V2" name="region" files="F1">
      <labl>Region</labl><catgry><catValu>1</catValu><labl>Central</labl></catgry>
    </var>
  </dataDscr>
</codeBook>
"""


def test_resolve_dcat_profile() -> None:
    assert resolve_dcat_profile(None) == DcatProfile.US
    assert resolve_dcat_profile("dcat-us") == DcatProfile.US
    assert resolve_dcat_profile("w3c") == DcatProfile.W3C
    assert resolve_dcat_profile("dcat-ap") == DcatProfile.AP
    assert resolve_dcat_profile("hvd") == DcatProfile.AP_HVD
    with pytest.raises(ValueError, match="Unsupported DCAT profile"):
        resolve_dcat_profile("invalid")


@pytest.mark.parametrize("profile", ["us", "w3c", "ap", "ap-hvd"])
def test_codebook_to_dcat_all_profiles(profile: str) -> None:
    meta_dict = {
        "id": "SYNTH_2025",
        "doi": "10.1234/synth",
        "title": "Synthetic Household Survey",
        "abstract": "Survey abstract.",
        "landing_page": "https://nada.example.org/index.php/catalog/1",
        "ddi_url": "https://nada.example.org/index.php/api/catalog/ddi/SYNTH_2025",
        "json_url": "https://nada.example.org/index.php/api/catalog/SYNTH_2025",
        "catalog_name": "Example NADA",
        "catalog_url": "https://nada.example.org",
        "date_modified": "2025-06-15",
        "date_published": "2025-05-01",
        "data_access_type": "open",
        "keywords": [{"value": "Demographics"}],
        "nations": [{"name": "Kenya", "abbr": "KEN"}],
        "geo_bounding_boxes": [{"west": 33.9, "east": 41.9, "south": -4.7, "north": 5.0}],
    }
    graph = codebook_to_dcat_graph(meta_dict, profile=profile)
    ttl = graph.serialize(format="turtle")
    assert "Synthetic Household Survey" in ttl
    assert "dcat:Dataset" in ttl
    if profile == "us":
        assert "AccessRestriction" in ttl or "dcat-us" in ttl
    if profile == "ap-hvd":
        assert "applicableLegislation" in ttl


def test_afg_xml_to_dcat() -> None:
    cb = loadxml(str(AFG_XML_PATH)) if AFG_XML_PATH.exists() else loadxmlstring(SAMPLE_AFG_XML)
    converter = DdiCodebookDcatConverter(profile="us")
    graph = converter.build_graph([cb], catalog_uri="https://microdata.worldbank.org", catalog_title="World Bank")
    assert len(graph) > 0
    ttl = graph.serialize(format="turtle")
    assert "World Bank Group Country Survey 2021" in ttl
