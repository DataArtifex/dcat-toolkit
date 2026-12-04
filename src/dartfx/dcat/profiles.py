"""Shared DCAT application profile resolution."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from dartfx.dcat import dcat, dcat_ap, dcat_ap_hvd, dcat_us


class DcatProfile(StrEnum):
    """Supported DCAT application profiles."""

    US = "us"
    W3C = "w3c"
    AP = "ap"
    AP_HVD = "ap-hvd"


_PROFILE_ALIASES: dict[str, DcatProfile] = {
    "us": DcatProfile.US,
    "dcat-us": DcatProfile.US,
    "w3c": DcatProfile.W3C,
    "dcat": DcatProfile.W3C,
    "ap": DcatProfile.AP,
    "dcat-ap": DcatProfile.AP,
    "ap-hvd": DcatProfile.AP_HVD,
    "dcat-ap-hvd": DcatProfile.AP_HVD,
    "hvd": DcatProfile.AP_HVD,
}


def resolve_dcat_profile(profile: DcatProfile | str | None) -> DcatProfile:
    """Normalize a DCAT profile name or alias to ``DcatProfile`` (defaulting to ``us``)."""
    if profile is None:
        return DcatProfile.US
    if isinstance(profile, DcatProfile):
        return profile
    key = profile.strip().lower()
    if key in _PROFILE_ALIASES:
        return _PROFILE_ALIASES[key]
    valid = ", ".join(p.value for p in DcatProfile)
    raise ValueError(f"Unsupported DCAT profile '{profile}'. Supported: {valid}")


def get_profile_classes(
    profile: DcatProfile | str | None = DcatProfile.US,
) -> tuple[type[Any], type[Any], type[Any], type[Any]]:
    """Return ``(Catalog, Dataset, Distribution, DataService)`` classes for the profile."""
    resolved = resolve_dcat_profile(profile)
    if resolved == DcatProfile.US:
        cat_cls: type[Any] = getattr(dcat_us, "Catalog", dcat.Catalog)
        ds_cls: type[Any] = getattr(dcat_us, "Dataset", dcat.Dataset)
        dist_cls: type[Any] = getattr(dcat_us, "Distribution", dcat.Distribution)
        return cat_cls, ds_cls, dist_cls, dcat.DataService
    if resolved == DcatProfile.AP:
        return dcat_ap.Catalog, dcat_ap.Dataset, dcat_ap.Distribution, dcat_ap.DataService
    if resolved == DcatProfile.AP_HVD:
        return dcat_ap_hvd.Catalog, dcat_ap_hvd.Dataset, dcat_ap_hvd.Distribution, dcat_ap_hvd.DataService
    return dcat.Catalog, dcat.Dataset, dcat.Distribution, dcat.DataService
