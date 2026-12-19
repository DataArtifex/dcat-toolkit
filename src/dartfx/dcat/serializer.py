"""Natural-order RDF serialization helpers for DCAT graphs."""

from __future__ import annotations

import json
from io import BytesIO
from typing import TYPE_CHECKING, Any

from rdflib import RDF, BNode, URIRef
from rdflib.plugins.serializers.n3 import N3Serializer
from rdflib.plugins.serializers.nt import NTSerializer
from rdflib.plugins.serializers.rdfxml import PrettyXMLSerializer, XMLSerializer
from rdflib.plugins.serializers.trig import TrigSerializer
from rdflib.plugins.serializers.turtle import TurtleSerializer

if TYPE_CHECKING:
    from rdflib import Graph

_DCAT_NS = "http://www.w3.org/ns/dcat#"

DCAT_CLASS_ORDER: tuple[URIRef, ...] = (
    URIRef(f"{_DCAT_NS}Catalog"),
    URIRef(f"{_DCAT_NS}Dataset"),
    URIRef(f"{_DCAT_NS}DatasetSeries"),
    URIRef(f"{_DCAT_NS}DataService"),
    URIRef(f"{_DCAT_NS}Distribution"),
)

_DCAT_TYPE_PRIORITY: tuple[tuple[str, ...], ...] = (
    (f"{_DCAT_NS}Catalog", "dcat:Catalog"),
    (
        f"{_DCAT_NS}Dataset",
        f"{_DCAT_NS}DatasetSeries",
        "dcat:Dataset",
        "dcat:DatasetSeries",
    ),
    (f"{_DCAT_NS}DataService", "dcat:DataService"),
    (f"{_DCAT_NS}Distribution", "dcat:Distribution"),
)

_FORMAT_ALIASES: dict[str, str] = {
    "ttl": "turtle",
    "nt": "ntriples",
    "json": "json-ld",
}


def _dcat_node_priority(node: Any) -> int:
    if not isinstance(node, dict):
        return len(_DCAT_TYPE_PRIORITY)
    raw_types = node.get("@type")
    if isinstance(raw_types, str):
        types = {raw_types}
    elif isinstance(raw_types, list):
        types = {t for t in raw_types if isinstance(t, str)}
    else:
        return len(_DCAT_TYPE_PRIORITY)

    for priority, candidates in enumerate(_DCAT_TYPE_PRIORITY):
        if any(t in candidates for t in types):
            return priority
    return len(_DCAT_TYPE_PRIORITY)


def _dcat_subject_priority(graph: Graph, subject: Any) -> int:
    types = set(graph.objects(subject, RDF.type))
    for priority, class_uri in enumerate(DCAT_CLASS_ORDER):
        if class_uri in types:
            return priority
    return len(DCAT_CLASS_ORDER)


class _OrderedDcatGraphProxy:
    """Lightweight Graph proxy that yields subjects and triples in DCAT priority order."""

    def __init__(self, graph: Graph) -> None:
        self._graph = graph

    def subjects(self, predicate: Any = None, object: Any = None, unique: bool = False) -> Any:
        if predicate is None and object is None:
            ordered = sorted(
                set(self._graph.subjects()),
                key=lambda s: (_dcat_subject_priority(self._graph, s), str(s)),
            )
            return iter(ordered)
        return self._graph.subjects(predicate, object, unique=unique)

    def __iter__(self) -> Any:
        ordered = sorted(
            self._graph,
            key=lambda t: (
                _dcat_subject_priority(self._graph, t[0]),
                str(t[0]),
                str(t[1]),
                str(t[2]),
            ),
        )
        return iter(ordered)

    def __contains__(self, item: Any) -> bool:
        return item in self._graph

    def __getattr__(self, name: str) -> Any:
        return getattr(self._graph, name)


def _make_ordered_turtle_serializer(base_cls: type[TurtleSerializer], graph: Graph) -> TurtleSerializer:
    class _OrderedSerializer(base_cls):  # type: ignore[valid-type, misc]
        topClasses = list(DCAT_CLASS_ORDER)

        def orderSubjects(self) -> list[Any]:
            seen: set[Any] = set()
            subjects: list[Any] = []
            for class_uri in self.topClasses:
                members = [m for m in self.store.subjects(RDF.type, class_uri) if m not in seen]
                members.sort(key=str)
                subjects.extend(members)
                for member in members:
                    self._topLevels[member] = True
                    seen.add(member)

            recursable = [
                (isinstance(subject, BNode), self._references[subject], subject)
                for subject in self._subjects
                if subject not in seen
            ]
            recursable.sort()
            subjects.extend(subject for (_, _, subject) in recursable)
            return subjects

    return _OrderedSerializer(graph)


def serialize_dcat_graph(
    graph: Graph,
    format: str = "turtle",
    *,
    indent: int = 4,
    **kwargs: Any,
) -> str:
    """Serialize a DCAT RDF graph in natural resource order.

    Orders resources as Catalog -> Dataset / DatasetSeries -> DataService ->
    Distribution -> other supporting nodes across JSON-LD, Turtle, N3, TriG,
    RDF/XML, and N-Triples.
    """
    norm_format = _FORMAT_ALIASES.get(format.strip().lower(), format.strip().lower())

    if norm_format == "json-ld":
        raw_jsonld = graph.serialize(format="json-ld", indent=indent, **kwargs)
        data = json.loads(raw_jsonld if isinstance(raw_jsonld, (str, bytes, bytearray)) else str(raw_jsonld))
        if isinstance(data, list):
            data.sort(key=_dcat_node_priority)
        elif isinstance(data, dict) and isinstance(data.get("@graph"), list):
            data["@graph"].sort(key=_dcat_node_priority)
        return json.dumps(data, indent=indent, ensure_ascii=False)

    turtle_serializers: dict[str, type[TurtleSerializer]] = {
        "turtle": TurtleSerializer,
        "n3": N3Serializer,
        "trig": TrigSerializer,
    }
    if norm_format in turtle_serializers:
        buf = BytesIO()
        _make_ordered_turtle_serializer(turtle_serializers[norm_format], graph).serialize(buf, **kwargs)
        return buf.getvalue().decode("utf-8")

    proxy_serializers: dict[str, type[Any]] = {
        "xml": XMLSerializer,
        "pretty-xml": PrettyXMLSerializer,
        "ntriples": NTSerializer,
    }
    if norm_format in proxy_serializers:
        buf = BytesIO()
        proxy_serializers[norm_format](_OrderedDcatGraphProxy(graph)).serialize(buf, **kwargs)
        return buf.getvalue().decode("utf-8")

    result = graph.serialize(format=norm_format, **kwargs)
    if isinstance(result, bytes):
        return result.decode("utf-8")
    if isinstance(result, str):
        return result
    raise TypeError(f"Expected RDF serialization to return str or bytes, got {type(result)}")
