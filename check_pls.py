#!/usr/bin/env python3
"""Offline, structural checks for pronunciation dictionaries. Python 3.10+."""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from xml.parsers import expat

NS = "http://www.w3.org/2005/01/pronunciation-lexicon"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
MAX_BYTES = 2 * 1024 * 1024
MAX_DEPTH = 32
MAX_ELEMENTS = 50000
KNOWN_ALPHABETS = {"ipa", "cmu-arpabet"}
# Snapshot of published dictionary guide, not an exhaustive API model registry.
DOCUMENTED_PHONEME_MODELS = {
    "eleven_v4", "eleven_v4_turbo", "eleven_flash_v2", "eleven_v3"
}


def tag(local: str) -> str:
    return f"{{{NS}}}{local}"


class InputError(Exception):
    """Input could not safely be parsed."""


@dataclass
class Finding:
    level: str
    code: str
    location: str
    message: str
    line: int | None = None


@dataclass
class Report:
    lexemes: int = 0
    graphemes: int = 0
    aliases: int = 0
    phonemes: int = 0
    findings: list[Finding] = field(default_factory=list)

    def add(self, level: str, code: str, location: str, message: str, *,
            line: int | None = None) -> None:
        self.findings.append(Finding(level, code, location, message, line))

    @property
    def errors(self) -> int:
        return sum(f.level == "ERROR" for f in self.findings)

    @property
    def warnings(self) -> int:
        return sum(f.level == "WARNING" for f in self.findings)

    def to_json(self) -> str:
        return json.dumps({
            "lexemes": self.lexemes, "graphemes": self.graphemes,
            "aliases": self.aliases, "phonemes": self.phonemes,
            "errors": self.errors, "warnings": self.warnings,
            "findings": [{k: v for k, v in asdict(f).items() if v is not None}
                         for f in self.findings],
        }, ensure_ascii=False, indent=2)

    def to_text(self) -> str:
        lines = ["Pronunciation dictionary check"]
        lines.extend(
            f"{f.level} {f.code} [{f.location}"
            + (f", line {f.line}" if f.line is not None else "")
            + f"]: {f.message}" for f in self.findings
        )
        lines.append(
            f"Lexemes: {self.lexemes} | Graphemes: {self.graphemes} | "
            f"Aliases: {self.aliases} | Phonemes: {self.phonemes}"
        )
        lines.append(f"Errors: {self.errors} | Warnings: {self.warnings}")
        return "\n".join(lines)


def parse_safely(data: bytes, *, lines: dict[ET.Element, int] | None = None) -> ET.Element:
    """Reject DTD/entity declarations in any XML encoding before building a tree."""
    if len(data) > MAX_BYTES:
        raise InputError("File exceeds the 2 MiB input limit.")
    parser = expat.ParserCreate()
    depth = total = 0
    positions: list[int] = []

    def reject(*_args: object) -> None:
        raise InputError("DTD and custom entity declarations are not allowed.")

    def start(_name: str, _attrs: object) -> None:
        nonlocal depth, total
        depth += 1
        total += 1
        if depth > MAX_DEPTH or total > MAX_ELEMENTS:
            raise InputError("XML exceeds the depth or element-count limit.")
        if lines is not None:
            positions.append(parser.CurrentLineNumber)

    def end(_name: str) -> None:
        nonlocal depth
        depth -= 1

    parser.StartDoctypeDeclHandler = reject
    parser.EntityDeclHandler = reject
    parser.ExternalEntityRefHandler = reject
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    try:
        parser.Parse(data, True)
        # The byte buffer is immutable: no second filesystem read and no TOCTOU
        # gap between the preflight and ElementTree parse.
        root = ET.fromstring(data)
        if lines is not None:
            # Both parsers visit elements in source order, excluding comments
            # and processing instructions. Use the opening tag line, including
            # for multiline tags and non-UTF-8 encodings.
            lines.update(zip(root.iter(), positions, strict=True))
        return root
    except (expat.ExpatError, ET.ParseError, LookupError, ValueError) as exc:
        # Don't echo potentially confidential dictionary content or paths.
        raise InputError("Malformed or unsupported XML encoding.") from exc


def read_dictionary(path: Path) -> bytes:
    try:
        if not path.is_file():
            raise InputError("Input must be a regular, readable local file.")
        with path.open("rb") as handle:
            return handle.read(MAX_BYTES + 1)
    except OSError as exc:
        raise InputError("Could not read the specified dictionary.") from exc


def leaf_text(element: ET.Element, report: Report, where: str, *,
              line: int | None = None) -> str | None:
    if len(element):
        report.add("ERROR", "NESTED_RULE_TEXT", where, "Rule text must not contain child elements.", line=line)
        return None
    value = element.text or ""
    if not value.strip():
        report.add("ERROR", "EMPTY_RULE_TEXT", where, "Supply non-empty rule text.", line=line)
        return None
    if value != value.strip():
        report.add("WARNING", "EDGE_WHITESPACE", where, "Leading/trailing whitespace may affect matching.", line=line)
    return value


def check(data: bytes, model: str | None = None, *, source_lines: bool = False) -> Report:
    lines: dict[ET.Element, int] = {}
    root = parse_safely(data, lines=lines if source_lines else None)
    report = Report()
    if root.tag != tag("lexicon"):
        report.add("ERROR", "ROOT", "lexicon", "Expected a PLS lexicon in the standard namespace.", line=lines.get(root))
        return report
    if root.get("version") != "1.0":
        report.add("ERROR", "VERSION", "lexicon", "Expected PLS version 1.0.", line=lines.get(root))
    if not root.get(XML_LANG, "").strip():
        report.add("WARNING", "MISSING_LANGUAGE", "lexicon", "Declare xml:lang for the intended language.", line=lines.get(root))
    alphabet = root.get("alphabet")
    if alphabet is None:
        report.add("WARNING", "MISSING_ALPHABET", "lexicon", "Declare ipa or cmu-arpabet, as appropriate.", line=lines.get(root))
    elif alphabet not in KNOWN_ALPHABETS:
        report.add("WARNING", "ALPHABET", "lexicon", "Alphabet is outside this checker's documented formats.", line=lines.get(root))

    # Exact string comparisons preserve matching case and distinguish case variants.
    seen: dict[str, str] = {}
    for child in root:
        if child.tag != tag("lexeme"):
            report.add("WARNING", "OTHER_LEXICON_ELEMENT", "lexicon", "A non-lexeme element was not inspected.", line=lines.get(child))
            continue
        report.lexemes += 1
        loc = f"lexeme {report.lexemes}"
        graphemes = []
        replacements = []
        for element in child:
            if element.tag == tag("grapheme"):
                report.graphemes += 1
                field_loc = f"{loc}, grapheme {len(graphemes)+1}"
                graphemes.append((element, field_loc))
            elif element.tag in (tag("alias"), tag("phoneme")):
                name = "alias" if element.tag == tag("alias") else "phoneme"
                if name == "alias":
                    report.aliases += 1
                else:
                    report.phonemes += 1
                replacements.append((element, f"{loc}, replacement {len(replacements)+1}", name))
            else:
                report.add("WARNING", "OTHER_LEXEME_ELEMENT", loc, "An extra rule element was not inspected.", line=lines.get(element))
        if not graphemes:
            report.add("ERROR", "NO_GRAPHEME", loc, "Supply at least one grapheme.", line=lines.get(child))
        if not replacements:
            report.add("ERROR", "NO_REPLACEMENT", loc, "Supply an alias or phoneme replacement.", line=lines.get(child))
        if len(graphemes) > 1:
            report.add("WARNING", "MULTIPLE_GRAPHEMES", loc, "Multiple graphemes: consider explicit separate rules for clarity.", line=lines.get(child))
        if len(replacements) > 1:
            report.add("WARNING", "MULTIPLE_REPLACEMENTS", loc, "Multiple pronunciations: verify first-match behavior.", line=lines.get(child))
        for element, field_loc in graphemes:
            val = leaf_text(element, report, field_loc, line=lines.get(element))
            if val is None:
                continue
            if val in seen:
                report.add("WARNING", "DUPLICATE_GRAPHEME", field_loc,
                           f"Exact grapheme already occurs at {seen[val]}; review first-match behavior.", line=lines.get(element))
            else:
                seen[val] = field_loc
        for element, field_loc, name in replacements:
            val = leaf_text(element, report, field_loc, line=lines.get(element))
            if name != "phoneme" or val is None:
                continue
            # PLS supports per-phoneme alphabet override; unknown values receive
            # a warning rather than a false provider guarantee.
            effective = element.get("alphabet", alphabet)
            if effective not in KNOWN_ALPHABETS:
                report.add("WARNING", "PHONEME_ALPHABET", field_loc, "Phoneme has no recognized alphabet.", line=lines.get(element))
            elif effective == "cmu-arpabet" and not all(
                re.fullmatch(r"[A-Z]+[012]?", token) for token in val.split()
            ):
                report.add("WARNING", "CMU_TOKEN_SHAPE", field_loc,
                           "Expected uppercase letter tokens with optional stress digits 0, 1 or 2 (heuristic).", line=lines.get(element))
    if report.lexemes == 0:
        report.add("ERROR", "NO_LEXEMES", "lexicon", "Supply at least one lexeme.", line=lines.get(root))
    if report.phonemes and model and model not in DOCUMENTED_PHONEME_MODELS:
        report.add("WARNING", "MODEL_SUPPORT", "lexicon",
                   "Model is not in the guide's documented phoneme list; verify current support or consider aliases.", line=lines.get(root))
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check a local PLS pronunciation dictionary without uploading it.")
    parser.add_argument("dictionary", type=Path, help="Path to a local XML/PLS dictionary.")
    parser.add_argument("--model", help="Optional model ID to compare against the documented phoneme list.")
    parser.add_argument("--json", action="store_true", help="Write structured findings to stdout.")
    parser.add_argument("--strict", action="store_true", help="Exit 1 if there are warnings as well as errors.")
    parser.add_argument("--source-lines", action="store_true", help="Include one-based source lines for inspected XML elements.")
    args = parser.parse_args(argv)
    try:
        report = check(read_dictionary(args.dictionary), model=args.model, source_lines=args.source_lines)
    except InputError as exc:
        report = Report()
        report.add("ERROR", "INPUT", "input", str(exc))
        print(report.to_json() if args.json else report.to_text())
        return 2
    print(report.to_json() if args.json else report.to_text())
    return int(bool(report.errors or (args.strict and report.warnings)))


if __name__ == "__main__":
    raise SystemExit(main())
