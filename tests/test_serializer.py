"""Tests for natural-order DCAT RDF serialization."""

from __future__ import annotations

import json

from rdflib import DCAT, DCTERMS, FOAF, RDF, Graph, Literal, URIRef

from dartfx.dcat import dcat, serialize_dcat_graph


def test_serialize_dcat_graph_natural_order_all_formats() -> None:
    g = Graph()
    g.bind("dcat", DCAT)
    g.bind("dct", DCTERMS)
    g.bind("foaf", FOAF)

    agent = URIRef("https://example.org/org")
    dist = URIRef("https://example.org/dist.csv")
    svc = URIRef("https://example.org/api")
    ds = URIRef("https://example.org/dataset/1")
    cat = URIRef("https://example.org/catalog")

    # Insert in reverse/scrambled order
    g.add((agent, RDF.type, FOAF.Agent))
    g.add((agent, FOAF.name, Literal("Example Org")))
    g.add((dist, RDF.type, DCAT.Distribution))
    g.add((dist, DCAT.downloadURL, URIRef("https://example.org/data.csv")))
    g.add((svc, RDF.type, DCAT.DataService))
    g.add((svc, DCAT.endpointURL, URIRef("https://example.org/api")))
    g.add((ds, RDF.type, DCAT.Dataset))
    g.add((ds, DCTERMS.title, Literal("Test Dataset")))
    g.add((cat, RDF.type, DCAT.Catalog))
    g.add((cat, DCTERMS.title, Literal("Test Catalog")))

    nodes = json.loads(serialize_dcat_graph(g, "json-ld"))
    assert isinstance(nodes, list)
    ordered_types = [t for node in nodes for t in node.get("@type", [])]
    assert ordered_types == [
        str(DCAT.Catalog),
        str(DCAT.Dataset),
        str(DCAT.DataService),
        str(DCAT.Distribution),
        str(FOAF.Agent),
    ]

    expected_subjects = [
        "https://example.org/catalog",
        "https://example.org/dataset/1",
        "https://example.org/api",
        "https://example.org/dist.csv",
        "https://example.org/org",
    ]

    for fmt in ("turtle", "ttl", "n3", "trig"):
        text = serialize_dcat_graph(g, fmt)
        positions = [text.index(f"<{uri}> a ") for uri in expected_subjects]
        assert positions == sorted(positions), f"{fmt} not in DCAT order: {positions}"

    for fmt in ("xml", "pretty-xml"):
        xml_text = serialize_dcat_graph(g, fmt)
        positions = [xml_text.index(f'rdf:about="{uri}"') for uri in expected_subjects]
        assert positions == sorted(positions), f"{fmt} not in DCAT order: {positions}"

    for fmt in ("ntriples", "nt"):
        nt_text = serialize_dcat_graph(g, fmt)
        positions = [nt_text.index(f"<{uri}> <") for uri in expected_subjects]
        assert positions == sorted(positions), f"{fmt} not in DCAT order: {positions}"


def test_dcat_catalog_to_rdf_natural_order() -> None:
    dist = dcat.Distribution(id="https://example.org/dist/1", title=["CSV File"])
    svc = dcat.DataService(id="https://example.org/service/1", title=["API"])
    ds = dcat.Dataset(id="https://example.org/dataset/1", title=["Main Dataset"], distribution=[dist])
    cat = dcat.Catalog(id="https://example.org/catalog/1", title=["Main Catalog"], dataset=[ds], service=[svc])

    ttl = cat.to_rdf("turtle")
    ttl_positions = [
        ttl.index("<https://example.org/catalog/1> a "),
        ttl.index("<https://example.org/dataset/1> a "),
        ttl.index("<https://example.org/service/1> a "),
        ttl.index("<https://example.org/dist/1> a "),
    ]
    assert ttl_positions == sorted(ttl_positions)

    nodes = json.loads(cat.to_rdf("json-ld"))
    ordered_types = [t for node in nodes for t in node.get("@type", [])]
    assert ordered_types == [
        str(DCAT.Catalog),
        str(DCAT.Dataset),
        str(DCAT.DataService),
        str(DCAT.Distribution),
    ]
