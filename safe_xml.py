"""Хэрэглэгчийн оруулсан Excel, Word, PowerPoint доторх XML-ийг аюулгүй уншина.

DOCTYPE, ENTITY агуулсан XML нь санах ойг дүүргэх («billion laughs») эсвэл гадны файл
уншуулах халдлагад ашиглагддаг. Office-ийн файлд хэрэггүй тул шууд татгалзана.
"""
from __future__ import annotations

from xml.etree.ElementTree import Element, ParseError, TreeBuilder
from xml.parsers import expat


def _refuse(*_args) -> None:
    raise ValueError("Файл доторх XML зөвшөөрөгдөөгүй тодорхойлолт агуулсан байна.")


def _name(value: str) -> str:
    return "{" + value if "}" in value else value


def parse_xml(raw: bytes) -> Element:
    builder = TreeBuilder()
    parser = expat.ParserCreate(namespace_separator="}")
    parser.buffer_text = True
    parser.StartDoctypeDeclHandler = _refuse
    parser.EntityDeclHandler = _refuse
    parser.ExternalEntityRefHandler = _refuse
    parser.StartElementHandler = lambda tag, attributes: builder.start(_name(tag), {_name(key): value for key, value in attributes.items()})
    parser.EndElementHandler = lambda tag: builder.end(_name(tag))
    parser.CharacterDataHandler = builder.data
    try:
        parser.Parse(raw, True)
    except expat.ExpatError as error:
        raise ParseError(str(error)) from error
    return builder.close()
