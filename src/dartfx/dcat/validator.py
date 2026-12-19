"""Two-level SHACL and profile QA validator for W3C DCAT / DCAT-AP / HVD / DCAT-US."""

from __future__ import annotations

import time
from functools import lru_cache
from pathlib import Path
from typing import Any

import pyshacl
from rdflib import Graph

from dartfx.dcat.profiles import DcatProfile, resolve_dcat_profile
from dartfx.utils.validation import (
    DimensionScore,
    ValidationIssue,
    ValidationLevel,
    ValidationReport,
    ValidationSeverity,
    dimension_status_from_score,
    parse_shacl_results_graph,
)

_SHAPES_DIR = Path(__file__).parent / "shapes"
_SHAPE_FILES: dict[DcatProfile, str] = {
    DcatProfile.W3C: "dcat_w3c.shacl.ttl",
    DcatProfile.AP: "dcat_ap.shacl.ttl",
    DcatProfile.AP_HVD: "dcat_ap_hvd.shacl.ttl",
    DcatProfile.US: "dcat_us.shacl.ttl",
}


@lru_cache(maxsize=8)
def _load_shacl_graph(profile: DcatProfile) -> Graph:
    """Load and cache the bundled SHACL shapes graph for ``profile``."""
    shape_path = _SHAPES_DIR / _SHAPE_FILES[profile]
    g = Graph()
    g.parse(str(shape_path), format="turtle")
    return g


def _coerce_graph(data: Graph | str | Path | Any) -> Graph:
    if isinstance(data, Graph):
        return data
    if hasattr(data, "to_rdf_graph") and callable(data.to_rdf_graph):
        coerced = data.to_rdf_graph()
        if isinstance(coerced, Graph):
            return coerced
    if hasattr(data, "to_rdf") and callable(data.to_rdf):
        g = Graph()
        g.parse(data=str(data.to_rdf(format="turtle")), format="turtle")
        return g
    g = Graph()
    if isinstance(data, Path):
        g.parse(str(data))
        return g
    if isinstance(data, str):
        stripped = data.lstrip()
        if Path(data).is_file():
            g.parse(data)
        elif stripped.startswith("{"):
            g.parse(data=data, format="json-ld")
        elif stripped.startswith("<"):
            g.parse(data=data, format="xml")
        else:
            g.parse(data=data, format="turtle")
        return g
    raise ValueError(f"Unsupported DCAT input type: {type(data).__name__}")


_DCAT_INTEGRITY_QUERIES: tuple[tuple[str, str, str, ValidationSeverity], ...] = (
    (
        "dcat.orphan_distribution",
        """
        PREFIX dcat: <http://www.w3.org/ns/dcat#>
        SELECT ?dist WHERE {
            ?dist a dcat:Distribution .
            FILTER NOT EXISTS { ?ds dcat:distribution ?dist . }
        }
        """,
        "Distribution is not linked from any Dataset via dcat:distribution.",
        ValidationSeverity.WARNING,
    ),
    (
        "dcat.blank_node_dataset",
        """
        PREFIX dcat: <http://www.w3.org/ns/dcat#>
        SELECT ?ds WHERE {
            ?ds a dcat:Dataset .
            FILTER(isBlank(?ds))
        }
        """,
        "Dataset uses a blank node instead of a persistent URI.",
        ValidationSeverity.INFO,
    ),
)


def _evaluate_dcat_profile(
    g: Graph,
    profile: DcatProfile,
) -> tuple[list[ValidationIssue], dict[str, DimensionScore], float]:
    issues: list[ValidationIssue] = []
    dim_passed: dict[str, int] = {"integrity": 0, "discovery": 0, "rights": 0}
    dim_total: dict[str, int] = {"integrity": 0, "discovery": 0, "rights": 0}
    dim_labels = {
        "integrity": "Graph Integrity",
        "discovery": "Discovery & Agents",
        "rights": "Rights & Coverage",
    }

    for code, sparql, msg, sev in _DCAT_INTEGRITY_QUERIES:
        dim_total["integrity"] += 1
        try:
            rows = list(g.query(sparql))
        except Exception:
            rows = []
        if rows:
            for row in rows[:20]:
                loc = str(row[0]) if not isinstance(row, bool) and hasattr(row, "__getitem__") else "#"
                issues.append(
                    ValidationIssue(
                        code=code,
                        level=ValidationLevel.PROFILE,
                        severity=sev,
                        message=msg,
                        location=loc,
                        dimension="integrity",
                        engine="sparql-integrity",
                    )
                )
        else:
            dim_passed["integrity"] += 1

    def ask_check(dim: str, code: str, sparql: str, sev: ValidationSeverity, msg: str) -> None:
        dim_total[dim] = dim_total.get(dim, 0) + 1
        try:
            ok = bool(g.query(sparql))
        except Exception:
            ok = False
        if ok:
            dim_passed[dim] = dim_passed.get(dim, 0) + 1
        else:
            issues.append(
                ValidationIssue(
                    code=code,
                    level=ValidationLevel.PROFILE,
                    severity=sev,
                    message=msg,
                    dimension=dim,
                    engine="profile-rule",
                )
            )

    ask_check(
        "discovery",
        "dcat.missing_dataset",
        "PREFIX dcat: <http://www.w3.org/ns/dcat#> ASK { ?s a dcat:Dataset . }",
        ValidationSeverity.WARNING,
        "Graph contains no dcat:Dataset entity.",
    )
    ask_check(
        "discovery",
        "dcat.missing_temporal_coverage",
        "PREFIX dct: <http://purl.org/dc/terms/> ASK { ?s dct:temporal ?t . }",
        ValidationSeverity.INFO,
        "Dataset lacks dct:temporal coverage.",
    )
    ask_check(
        "rights",
        "dcat.missing_license",
        "PREFIX dct: <http://purl.org/dc/terms/> ASK { ?s dct:license ?l . }",
        ValidationSeverity.WARNING,
        "No dct:license assertion found in graph.",
    )
    if profile == DcatProfile.AP_HVD:
        dim_labels["hvd"] = "HVD Compliance"
        dim_passed["hvd"] = 0
        dim_total["hvd"] = 0
        ask_check(
            "hvd",
            "dcat.hvd_missing_legislation",
            "PREFIX dcatap: <http://data.europa.eu/r5r/> ASK { ?s dcatap:applicableLegislation ?l . }",
            ValidationSeverity.WARNING,
            "HVD profile expects dcatap:applicableLegislation.",
        )
        ask_check(
            "hvd",
            "dcat.hvd_missing_category",
            "PREFIX dcatap: <http://data.europa.eu/r5r/> ASK { ?s dcatap:hvdCategory ?c . }",
            ValidationSeverity.WARNING,
            "HVD profile expects dcatap:hvdCategory.",
        )

    dimensions: dict[str, DimensionScore] = {}
    total_passed = 0
    total_checks = 0
    for dim_key, label in dim_labels.items():
        tot = dim_total.get(dim_key, 0)
        pas = dim_passed.get(dim_key, 0)
        if tot == 0:
            continue
        dim_score = round((pas / tot) * 100.0, 2)
        dimensions[dim_key] = DimensionScore(
            dimension=dim_key,
            label=label,
            score=dim_score,
            status=dimension_status_from_score(dim_score),
            passed_checks=pas,
            total_checks=tot,
        )
        total_passed += pas
        total_checks += tot

    overall = round((total_passed / total_checks) * 100.0, 2) if total_checks else 100.0
    return issues, dimensions, overall


def validate_dcat(
    data: Graph | str | Path | Any,
    *,
    profile: DcatProfile | str = DcatProfile.AP_HVD,
    strict: bool = False,
    include_shacl: bool = True,
    include_profile: bool = True,
    max_issues: int = 200,
    min_severity: ValidationSeverity | str = ValidationSeverity.WARNING,
) -> ValidationReport:
    """Validate a DCAT RDF artifact against its profile SHACL shapes and QA rules."""
    t0 = time.perf_counter()
    resolved_profile = resolve_dcat_profile(profile)
    issues: list[ValidationIssue] = []
    engines_run: list[str] = ["rdflib"]
    metadata: dict[str, Any] = {"engines_run": engines_run, "strict": strict}

    g: Graph | None = None
    try:
        g = _coerce_graph(data)
    except Exception as exc:
        issues.append(
            ValidationIssue(
                code="rdf.parse_error",
                level=ValidationLevel.SCHEMA,
                severity=ValidationSeverity.ERROR,
                message=str(exc),
                engine="rdflib",
            )
        )

    dimensions: dict[str, DimensionScore] = {}
    score: float | None = None
    if g is not None:
        metadata["triple_count"] = len(g)

        if include_shacl:
            engines_run.append("pyshacl")
            try:
                _conforms, results_graph, _text = pyshacl.validate(
                    data_graph=g,
                    shacl_graph=_load_shacl_graph(resolved_profile),
                    inference="none",
                    serialize_report_graph=False,
                )
                issues.extend(
                    parse_shacl_results_graph(
                        results_graph,
                        level=ValidationLevel.SCHEMA,
                        engine="pyshacl",
                        code_prefix=f"dcat.{resolved_profile.value}.shacl",
                        max_issues=max_issues,
                    )
                )
            except Exception as exc:
                issues.append(
                    ValidationIssue(
                        code="dcat.shacl_exception",
                        level=ValidationLevel.SCHEMA,
                        severity=ValidationSeverity.ERROR,
                        message=str(exc),
                        engine="pyshacl",
                    )
                )

        if include_profile:
            engines_run.append("sparql-integrity")
            prof_issues, dimensions, score = _evaluate_dcat_profile(g, resolved_profile)
            issues.extend(prof_issues)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return ValidationReport.from_issues(
        spec=f"dcat@3.0:{resolved_profile.value}",
        profile=resolved_profile.value if include_profile else None,
        issues=issues,
        dimensions=dimensions,
        strict=strict,
        include_profile=include_profile,
        score=score,
        max_issues=max_issues,
        min_severity=min_severity,
        duration_ms=elapsed_ms,
        metadata=metadata,
    )
