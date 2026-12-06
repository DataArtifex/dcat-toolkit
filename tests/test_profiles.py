"""Tests for DCAT profile resolution."""

from __future__ import annotations

import pytest

from dartfx.dcat import DcatProfile, get_profile_classes, resolve_dcat_profile


def test_resolve_dcat_profile() -> None:
    assert resolve_dcat_profile(None) == DcatProfile.US
    assert resolve_dcat_profile("dcat-us") == DcatProfile.US
    assert resolve_dcat_profile("w3c") == DcatProfile.W3C
    assert resolve_dcat_profile("dcat-ap") == DcatProfile.AP
    assert resolve_dcat_profile("hvd") == DcatProfile.AP_HVD
    assert len(get_profile_classes(DcatProfile.US)) == 4
    with pytest.raises(ValueError, match="Unsupported DCAT profile"):
        resolve_dcat_profile("invalid")
