# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.3.0] - 2026-12-19

### Added
- Added `dartfx.dcat.serializer` (`serialize_dcat_graph`) and unit tests in `tests/test_serializer.py`, re-exported from `dartfx.dcat`.
- Added `min_severity` filtering support to `validate_dcat()` in `dartfx.dcat.validator`.

### Changed
- Updated `src/dartfx/dcat/dcat.py` and `src/dartfx/dcat/shapes/dcat_ap_hvd.shacl.ttl`.

## [0.2.0] - 2026-12-12

### Added
- Bundled pinned SHACL shapes under `src/dartfx/dcat/shapes/` for `w3c`, `ap`, `ap-hvd`, and `us` profiles.
- Added `validate_dcat()` in `dartfx.dcat.validator` returning a unified `dartfx.utils.validation.ValidationReport` (cached `pyshacl` `inference="none"` + SPARQL referential integrity + profile QA rules).
- Added `dartfx-utils` and `pyshacl` dependencies.

## [0.1.0] - 2026-12-06

### Changed
- Extracted DDI-Codebook → DCAT crosswalk conversion out of `dartfx-dcat` into `dartfx-crosswalk` (`DdiCodebookDcatConverter`, `codebook_to_dcat_graph`, `DcatWriter`) so `dartfx-dcat` remains a pure W3C DCAT / DCAT-US / DCAT-AP / DCAT-AP HVD specification toolkit with zero cross-spec dependencies.
