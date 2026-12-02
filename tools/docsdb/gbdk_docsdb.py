#!/usr/bin/env python3
"""Generate the GBDK Workshop documentation database from GBDK-2020 headers.

Runs Doxygen (XML output) over the platform-relevant GBDK headers and converts
the result into a single JSON file that the app uses for completion popups,
signature help and the long-press documentation panel.

Usage:
    gbdk_docsdb.py --gbdk /path/to/gbdk --out gbdk-docs.json
                   [--platform gb] [--examples /path/to/gbdk/examples]
                   [--gbdk-version 4.3.0] [--pretty] [--keep-xml DIR]

Only the Python standard library and a `doxygen` binary are required.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

SCHEMA_VERSION = 1

# Header directories (relative to GBDK's include/) indexed per platform.
# Entries ending in "/**" are scanned recursively, others non-recursively.
PLATFORM_DIRS: dict[str, list[str]] = {
    "gb": [".", "gb", "gbdk", "asm", "asm/sm83"],
}

# Calling-convention / placement qualifiers that GBDK puts in declarations.
# They are kept out of the displayed type and reported as `attributes`.
ATTRIBUTE_RE = re.compile(
    r"\b(?:BANKED|NONBANKED|OLDCALL|NAKED|CRITICAL|INTERRUPT|REENTRANT|"
    r"NO_OVERLAY_LOCALS|SFR|AT\s*\([^)]*\)|PRESERVES_REGS\s*\([^)]*\)|"
    r"__banked|__nonbanked|__naked|__critical|__interrupt(?:\s*\([^)]*\))?|"
    r"__reentrant|__sdcccall\s*\([^)]*\)|__preserves_regs\s*\([^)]*\)|"
    r"__z88dk_fastcall|__z88dk_callee)"
)

# Macros Doxygen must know about so SDCC-specific syntax parses as plain C.
DOXYGEN_PREDEFINED = [
    "__PORT_sm83",
    "__TARGET_gb",
    "NINTENDO",
    "__SDCC",
    "__sfr=unsigned char",
    "__REG=volatile uint8_t",
    "__BYTE_REG=volatile uint8_t",
    "__at(x)=",
    "AT(x)=",
    "PRESERVES_REGS(...)=",
    "__preserves_regs(...)=",
    "__sdcccall(x)=",
    "__interrupt(x)=",
]

# Abbreviations that must not end the one-line summary.
ABBREVIATIONS = ("e.g.", "i.e.", "etc.", "vs.", "approx.", "incl.", "max.",
                 "min.", "no.", "cf.")


# --------------------------------------------------------------------------
# Doxygen invocation
# --------------------------------------------------------------------------

def resolve_include_dir(gbdk: Path) -> Path:
    for candidate in (gbdk / "include", gbdk):
        if (candidate / "gb").is_dir() or (candidate / "gbdk").is_dir():
            return candidate
    raise SystemExit(f"error: no GBDK include directory found under {gbdk}")


def platform_inputs(include_dir: Path, platform: str) -> list[Path]:
    try:
        dirs = PLATFORM_DIRS[platform]
    except KeyError:
        raise SystemExit(f"error: unknown platform {platform!r}; "
                         f"known: {', '.join(PLATFORM_DIRS)}")
    files: list[Path] = []
    for d in dirs:
        recursive = d.endswith("/**")
        base = include_dir / d.removesuffix("/**")
        if not base.is_dir():
            continue
        found = base.rglob("*.h") if recursive else base.glob("*.h")
        files.extend(sorted(p for p in found if p.is_file()))
    return files


def run_doxygen(doxygen: str, include_dir: Path, inputs: list[Path],
                xml_out: Path) -> None:
    def quote(p: Path | str) -> str:
        return '"' + str(p).replace('"', '\\"') + '"'

    doxyfile = "\n".join([
        "PROJECT_NAME = GBDK",
        f"OUTPUT_DIRECTORY = {quote(xml_out.parent)}",
        f"XML_OUTPUT = {quote(xml_out.name)}",
        "GENERATE_XML = YES",
        "GENERATE_HTML = NO",
        "GENERATE_LATEX = NO",
        "XML_PROGRAMLISTING = NO",
        "INPUT = " + " \\\n    ".join(quote(p) for p in inputs),
        "FILE_PATTERNS = *.h",
        "RECURSIVE = NO",
        f"STRIP_FROM_PATH = {quote(include_dir)}",
        "FULL_PATH_NAMES = YES",
        "EXTRACT_ALL = YES",
        "EXTRACT_STATIC = YES",
        "OPTIMIZE_OUTPUT_FOR_C = YES",
        "JAVADOC_AUTOBRIEF = NO",
        "QT_AUTOBRIEF = NO",
        "ENABLE_PREPROCESSING = YES",
        "MACRO_EXPANSION = YES",
        "EXPAND_ONLY_PREDEF = YES",
        "SEARCH_INCLUDES = NO",
        "PREDEFINED = " + " ".join(quote(m) for m in DOXYGEN_PREDEFINED),
        "QUIET = YES",
        "WARNINGS = NO",
        "WARN_IF_UNDOCUMENTED = NO",
        # Unresolved \\ref to GBDK manual pages is expected; keep stderr clean.
        f"WARN_LOGFILE = {quote(xml_out.parent / 'doxygen-warnings.log')}",
    ]) + "\n"
    with tempfile.NamedTemporaryFile("w", suffix=".doxyfile",
                                     delete=False) as fh:
        fh.write(doxyfile)
        doxyfile_path = fh.name
    try:
        subprocess.run([doxygen, doxyfile_path], check=True,
                       stdout=subprocess.DEVNULL)
    finally:
        os.unlink(doxyfile_path)


# --------------------------------------------------------------------------
# Doxygen XML -> Markdown
# --------------------------------------------------------------------------

@dataclass
class Description:
    text: str = ""                       # markdown body
    params: dict[str, str] = field(default_factory=dict)
    returns: str = ""
    see: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    deprecated: str = ""


def _squash(text: str) -> str:
    """Collapse whitespace inside a paragraph, keep code blocks intact."""
    out, in_code = [], False
    for block in re.split(r"(\n```[^\n]*\n.*?\n```\n)", text, flags=re.S):
        if block.startswith("\n```"):
            out.append(block)
            continue
        # keep list markers and blank lines, collapse other runs of spaces
        lines = [re.sub(r"[ \t]+", " ", ln).rstrip() for ln in block.split("\n")]
        out.append("\n".join(lines))
    text = "".join(out)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


class MarkdownWriter:
    def __init__(self) -> None:
        self.desc = Description()

    def convert(self, elem: ET.Element | None) -> Description:
        if elem is not None:
            self.desc.text = _squash(self._children(elem))
        return self.desc

    # -- helpers ------------------------------------------------------------
    def _children(self, elem: ET.Element) -> str:
        parts = [elem.text or ""]
        for child in elem:
            parts.append(self._node(child))
            parts.append(child.tail or "")
        return "".join(parts)

    def _plain(self, elem: ET.Element) -> str:
        return _squash(self._children(elem))

    def _node(self, e: ET.Element) -> str:
        tag = e.tag
        if tag == "para":
            return "\n\n" + self._children(e) + "\n\n"
        if tag == "computeroutput":
            inner = "".join(e.itertext()).strip()
            return f"`{inner}`" if inner else ""
        if tag == "bold":
            return f"**{self._children(e).strip()}**"
        if tag in ("emphasis", "italic"):
            return f"*{self._children(e).strip()}*"
        if tag == "ref":
            return self._children(e)
        if tag == "ulink":
            return f"[{self._children(e).strip()}]({e.get('url', '')})"
        if tag in ("programlisting", "verbatim"):
            return "\n```c\n" + self._code(e) + "\n```\n"
        if tag in ("itemizedlist", "orderedlist"):
            ordered = tag == "orderedlist"
            items = []
            for i, li in enumerate(e.findall("listitem"), 1):
                body = self._plain(li).replace("\n", "\n  ")
                items.append(f"{i}. {body}" if ordered else f"- {body}")
            return "\n\n" + "\n".join(items) + "\n\n"
        if tag == "simplesect":
            return self._simplesect(e)
        if tag == "parameterlist":
            self._parameterlist(e)
            return ""
        if tag == "xrefsect":  # \deprecated, \todo, \bug ...
            title = (e.findtext("xreftitle") or "").strip().lower()
            body = self._plain(e.find("xrefdescription")
                               if e.find("xrefdescription") is not None else e)
            if title == "deprecated":
                self.desc.deprecated = body or "Deprecated."
            return ""
        if tag == "heading":
            level = int(e.get("level", "3"))
            return "\n\n" + "#" * min(max(level, 2), 6) + " " \
                + self._children(e).strip() + "\n\n"
        if tag == "linebreak":
            return "\n"
        if tag == "sp":
            return " "
        if tag == "table":
            return self._table(e)
        if tag in ("anchor", "indexentry", "image"):
            return ""
        if tag in ("superscript", "subscript", "small", "center",
                   "underline", "strike", "s", "del", "ins"):
            return self._children(e)
        if tag == "title":
            return ""
        return self._children(e)

    def _code(self, e: ET.Element) -> str:
        if e.tag == "verbatim":
            return (e.text or "").strip("\n")
        lines = []
        for line in e.iter("codeline"):
            parts: list[str] = []
            for node in line.iter():
                if node is line:
                    continue
                if node.tag == "sp":
                    parts.append(" ")
                elif node.tag in ("highlight", "ref"):
                    parts.append(node.text or "")
                if node.tail and node.tag != "codeline":
                    parts.append(node.tail)
            lines.append("".join(parts).rstrip())
        return "\n".join(lines).strip("\n")

    def _simplesect(self, e: ET.Element) -> str:
        kind = e.get("kind", "")
        body = self._plain(e)
        if kind == "return":
            self.desc.returns = body
        elif kind == "see":
            self.desc.see.extend(_split_see(body))
        elif kind in ("note", "remark", "attention"):
            self.desc.notes.append(body)
        elif kind == "warning":
            self.desc.warnings.append(body)
        elif kind == "par":
            title = (e.findtext("title") or "").strip()
            return f"\n\n**{title}**\n\n{body}\n\n" if title else \
                f"\n\n{body}\n\n"
        else:  # author, since, version, pre, post, ... keep inline
            label = kind.capitalize()
            return f"\n\n**{label}:** {body}\n\n"
        return ""

    def _parameterlist(self, e: ET.Element) -> None:
        if e.get("kind") not in ("param", "templateparam", None):
            return
        for item in e.findall("parameteritem"):
            names = ["".join(n.itertext()).strip()
                     for n in item.iter("parametername")]
            desc_el = item.find("parameterdescription")
            desc = self._plain(desc_el) if desc_el is not None else ""
            for name in names:
                if name:
                    self.desc.params[name] = desc

    def _table(self, e: ET.Element) -> str:
        rows = []
        for row in e.findall("row"):
            cells = [self._plain(c).replace("\n", " ").replace("|", "\\|")
                     for c in row.findall("entry")]
            rows.append("| " + " | ".join(cells) + " |")
        if not rows:
            return ""
        ncols = rows[0].count(" | ") + 1
        rows.insert(1, "|" + "---|" * ncols)
        return "\n\n" + "\n".join(rows) + "\n\n"


def _decl(ctype: str, name: str) -> str:
    if not name:
        return ctype
    if ctype.endswith("*"):
        return f"{ctype}{name}"
    m = re.match(r"(.*?)(\[.*\])$", ctype)  # arrays: uint8_t[4] x -> x[4]
    if m:
        return f"{m.group(1)} {name}{m.group(2)}"
    return f"{ctype} {name}"


def _split_see(body: str) -> list[str]:
    return [s.strip().strip("`").removesuffix("()")
            for s in re.split(r"[,\n]", body) if s.strip()]


def describe(memberdef: ET.Element) -> tuple[str, Description]:
    brief = MarkdownWriter().convert(memberdef.find("briefdescription"))
    detail = MarkdownWriter().convert(memberdef.find("detaileddescription"))
    # Also pick up \param blocks written inside in-body docs.
    inbody = memberdef.find("inbodydescription")
    if inbody is not None:
        extra = MarkdownWriter().convert(inbody)
        detail.params.update(extra.params)
        if extra.text:
            detail.text = (detail.text + "\n\n" + extra.text).strip()
    if brief.text:
        return brief.text, detail
    summary, rest = _split_first_sentence(detail.text)
    detail.text = rest
    return summary, detail


def _split_first_sentence(text: str) -> tuple[str, str]:
    """Split markdown into (first sentence, remaining text)."""
    para, sep, tail = text.partition("\n\n")
    if not para or para.startswith(("```", "- ", "|", "#", "1. ")):
        return "", text
    # A title line without punctuation followed by a capitalised line:
    #   "Metasprite sub-item structure\nMetasprites are built from ..."
    first_line, nl, other_lines = para.partition("\n")
    if nl and not re.search(r"[.!?:;,]$", first_line.strip()) \
            and other_lines.lstrip()[:1].isupper():
        rest = other_lines.strip() + ("\n\n" + tail if tail else "")
        return first_line.strip(), rest.strip()
    pos = 0
    while True:
        m = re.compile(r"[.!?](?=\s|$)").search(para, pos)
        if m is None:
            return para.replace("\n", " ").strip(), tail.strip()
        end = m.end()
        word = para[:end].rsplit(None, 1)[-1].lower()
        if word in ABBREVIATIONS:
            pos = end
            continue
        first = para[:end].replace("\n", " ").strip()
        rest = para[end:].strip()
        remaining = (rest + ("\n\n" + tail if tail else "")).strip() \
            if rest else tail.strip()
        return first, remaining


# --------------------------------------------------------------------------
# Symbol extraction
# --------------------------------------------------------------------------

def text_of(elem: ET.Element | None) -> str:
    if elem is None:
        return ""
    return re.sub(r"\s+", " ", "".join(elem.itertext())).strip()


def split_attributes(text: str) -> tuple[str, list[str]]:
    attrs = [re.sub(r"\s+", "", a.group(0)).replace(",", ", ")
             for a in ATTRIBUTE_RE.finditer(text)]
    clean = re.sub(r"\s+", " ", ATTRIBUTE_RE.sub("", text)).strip()
    clean = re.sub(r"\s+([,)\]])", r"\1", clean)
    clean = re.sub(r"\(\s+", "(", clean)
    return clean, attrs


def header_of(location: ET.Element | None) -> tuple[str, int]:
    if location is None:
        return "", 0
    path = location.get("file", "").replace("\\", "/").lstrip("/")
    line = int(location.get("line", "0") or 0)
    return path, line


def source_declaration(include_root: str, header: str, line: int) -> str:
    """Raw declaration text from the header, from `line` to ';' or '{'."""
    if not header or line <= 0:
        return ""
    try:
        lines = (Path(include_root) / header).read_text(
            errors="replace").splitlines()
    except OSError:
        return ""
    buf = []
    for ln in lines[line - 1: line + 15]:
        buf.append(ln)
        if ";" in ln or "{" in ln:
            break
    text = " ".join(buf)
    text = re.sub(r"/\*.*?\*/|//.*$", " ", text)
    return re.split(r"[;{]", text, maxsplit=1)[0]


def _merge_attrs(*lists: list[str]) -> list[str]:
    out: list[str] = []
    for lst in lists:
        for a in lst:
            if a not in out:
                out.append(a)
    return out


def build_symbol(md: ET.Element, include_root: str) -> dict | None:
    kind = md.get("kind", "")
    name = text_of(md.find("name"))
    if not name or name.startswith("@"):
        return None
    header, line = header_of(md.find("location"))
    header = _relative_header(header, include_root)
    summary, d = describe(md)

    sym: dict = {
        "name": name,
        "kind": kind,
        "header": header,
        "line": line,
    }

    if kind == "function":
        rtype_raw = text_of(md.find("type"))
        args_raw = text_of(md.find("argsstring"))
        rtype, attrs1 = split_attributes(rtype_raw)
        _, attrs2 = split_attributes(args_raw)
        _, attrs3 = split_attributes(
            source_declaration(include_root, header, line))
        attrs = _merge_attrs(attrs1, attrs2, attrs3)
        params = []
        for p in md.findall("param"):
            ptype = split_attributes(text_of(p.find("type")))[0]
            pname = text_of(p.find("declname"))
            parray = text_of(p.find("array"))
            if ptype == "void" and not pname:
                continue
            if ptype == "..." or (not ptype and pname == "..."):
                params.append({"name": "...", "type": "...",
                               "description": d.params.get("...", "")})
                continue
            entry = {"name": pname, "type": ptype + parray,
                     "description": d.params.get(pname, "")}
            default = text_of(p.find("defval"))
            if default:
                entry["default"] = default
            params.append(entry)
        sym["returnType"] = rtype
        sym["params"] = params
        arglist = ", ".join(
            "..." if p["type"] == "..." else _decl(p["type"], p["name"])
            for p in params) or "void"
        sym["signature"] = f"{rtype} {name}({arglist})".strip()
        if attrs:
            sym["attributes"] = attrs
    elif kind == "define":
        params = [{"name": text_of(p.find("defname")), "type": "",
                   "description": d.params.get(text_of(p.find("defname")), "")}
                  for p in md.findall("param")]
        has_parens = md.find("param") is not None
        value = text_of(md.find("initializer"))
        sig = name + ("(" + ", ".join(p["name"] for p in params) + ")"
                      if has_parens else "")
        sym["signature"] = f"#define {sig}"
        if has_parens:
            sym["params"] = params
        if value:
            sym["value"] = value
    elif kind == "typedef":
        ttype, attrs = split_attributes(text_of(md.find("type")))
        args, attrs2 = split_attributes(text_of(md.find("argsstring")))
        attrs = _merge_attrs(attrs, attrs2)
        sym["type"] = (ttype + args).replace("(* ", "(*")
        sym["signature"] = f"typedef {ttype} {name}{args}".replace("(* ", "(*")
        if attrs:
            sym["attributes"] = attrs
    elif kind == "variable":
        vtype, attrs = split_attributes(text_of(md.find("type")))
        args = text_of(md.find("argsstring"))
        sym["type"] = vtype + args
        sym["signature"] = f"{vtype} {name}{args}"
        if attrs:
            sym["attributes"] = attrs
    elif kind == "enum":
        values = []
        next_value: int | None = 0
        for ev in md.findall("enumvalue"):
            vsum, vd = describe(ev)
            raw = text_of(ev.find("initializer")).lstrip("= ").strip()
            value = raw
            if not raw and next_value is not None:
                value = str(next_value)
            try:
                next_value = int(value, 0) + 1
            except ValueError:
                next_value = None
            values.append({"name": text_of(ev.find("name")),
                           "value": value, "brief": vsum})
        sym["values"] = values
        sym["signature"] = f"enum {name}" if not name.startswith("@") else "enum"
    else:
        return None

    sym["brief"] = summary
    if d.text:
        sym["details"] = d.text
    if d.returns:
        sym["returns"] = d.returns
    if d.notes:
        sym["notes"] = d.notes
    if d.warnings:
        sym["warnings"] = d.warnings
    if d.see:
        sym["see"] = d.see
    if d.deprecated:
        sym["deprecated"] = d.deprecated
    return sym


def build_compound_symbol(cd: ET.Element, include_root: str) -> list[dict]:
    """struct/union compounds -> one symbol plus one per field."""
    kind = cd.get("kind")
    name = text_of(cd.find("compoundname"))
    header, line = header_of(cd.find("location"))
    header = _relative_header(header, include_root)
    summary, d = describe(cd)
    fields = []
    out = []
    for md in cd.iter("memberdef"):
        if md.get("kind") != "variable":
            continue
        f = build_symbol(md, include_root)
        if f is None:
            continue
        # GBDK often documents struct fields with @param on the struct.
        if not f.get("brief") and d.params.get(f["name"]):
            f["brief"] = d.params[f["name"]]
        fields.append({"name": f["name"], "type": f.get("type", ""),
                       "brief": f.get("brief", "")})
        f["kind"] = "field"
        f["parent"] = name
        out.append(f)
    sym = {"name": name, "kind": kind, "header": header, "line": line,
           "signature": f"{kind} {name}", "fields": fields, "brief": summary}
    if d.text:
        sym["details"] = d.text
    if d.see:
        sym["see"] = d.see
    return [sym] + out


def _relative_header(path: str, include_root: str) -> str:
    path = path.replace("\\", "/")
    root = include_root.replace("\\", "/").rstrip("/") + "/"
    if path.startswith(root):
        path = path[len(root):]
    return path.lstrip("/")


def parse_xml(xml_dir: Path, include_dir: Path) -> tuple[list[dict], list[dict]]:
    index = ET.parse(xml_dir / "index.xml").getroot()
    include_root = str(include_dir.resolve())
    symbols: list[dict] = []
    headers: list[dict] = []
    seen: set[tuple[str, str, str]] = set()

    for comp in index.findall("compound"):
        kind = comp.get("kind")
        refid = comp.get("refid")
        if kind not in ("file", "struct", "union"):
            continue
        path = xml_dir / f"{refid}.xml"
        if not path.exists():
            continue
        root = ET.parse(path).getroot()
        cd = root.find("compounddef")
        if cd is None:
            continue

        if kind == "file":
            hpath, _ = header_of(cd.find("location"))
            hpath = _relative_header(hpath, include_root)
            summary, d = describe(cd)
            h = {"path": hpath, "brief": summary}
            if d.text:
                h["details"] = d.text
            headers.append(h)
            for md in cd.iter("memberdef"):
                sym = build_symbol(md, include_root)
                if sym is None:
                    continue
                key = (sym["name"], sym["kind"], sym["header"])
                if key in seen:
                    continue
                seen.add(key)
                symbols.append(sym)
        else:
            for sym in build_compound_symbol(cd, include_root):
                key = (sym["name"], sym["kind"], sym["header"],)
                if sym["kind"] == "field":
                    key = (sym["parent"] + "." + sym["name"], "field",
                           sym["header"])
                if key in seen:
                    continue
                seen.add(key)
                symbols.append(sym)

    # Enum values become first-class symbols too, so they complete on their own.
    for sym in list(symbols):
        for v in sym.get("values", []):
            symbols.append({
                "name": v["name"], "kind": "enumvalue", "header": sym["header"],
                "line": sym["line"], "parent": sym["name"],
                "signature": v["name"] + (f" = {v['value']}" if v["value"] else ""),
                "brief": v["brief"],
                **({"value": v["value"]} if v["value"] else {}),
            })

    for sym in symbols:
        sym["include"] = f"<{sym['header']}>" if sym["header"] else ""
    symbols.sort(key=lambda s: (s["name"].lower(), s["name"], s["kind"],
                                s["header"]))
    headers.sort(key=lambda h: h["path"])
    return symbols, headers


# --------------------------------------------------------------------------
# Example cross-referencing and version detection
# --------------------------------------------------------------------------

IDENT_RE = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b")


def link_examples(symbols: list[dict], examples: Path,
                  per_symbol: int = 5) -> None:
    names = {s["name"] for s in symbols if s["kind"] != "field"}
    usage: dict[str, list[str]] = {}
    for src in sorted(examples.rglob("*.c")):
        rel = src.relative_to(examples).as_posix()
        try:
            text = src.read_text(errors="replace")
        except OSError:
            continue
        text = re.sub(r"/\*.*?\*/|//[^\n]*", " ", text, flags=re.S)
        for ident in set(IDENT_RE.findall(text)) & names:
            lst = usage.setdefault(ident, [])
            if len(lst) < per_symbol:
                lst.append(rel)
    for s in symbols:
        if s["kind"] != "field" and s["name"] in usage:
            s["examples"] = usage[s["name"]]


def detect_version(include_dir: Path) -> str:
    for h in include_dir.rglob("*.h"):
        try:
            m = re.search(r"#\s*define\s+__GBDK_VERSION\s+(\d+)",
                          h.read_text(errors="replace"))
        except OSError:
            continue
        if m:
            v = m.group(1)
            return ".".join(v) if len(v) == 3 else v
    return "unknown"


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

def generate(gbdk: Path, platform: str = "gb", examples: Path | None = None,
             version: str | None = None, doxygen: str = "doxygen",
             keep_xml: Path | None = None) -> dict:
    include_dir = resolve_include_dir(gbdk)
    inputs = platform_inputs(include_dir, platform)
    if not inputs:
        raise SystemExit(f"error: no headers for platform {platform!r} "
                         f"in {include_dir}")
    if shutil.which(doxygen) is None:
        raise SystemExit(f"error: doxygen not found ({doxygen!r})")

    work = Path(tempfile.mkdtemp(prefix="gbdk-docsdb-"))
    try:
        xml_dir = work / "xml"
        run_doxygen(doxygen, include_dir, inputs, xml_dir)
        if keep_xml:
            shutil.copytree(xml_dir, keep_xml, dirs_exist_ok=True)
        symbols, headers = parse_xml(xml_dir, include_dir)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    if examples:
        link_examples(symbols, examples)

    return {
        "schema": SCHEMA_VERSION,
        "generator": "gbdk_docsdb",
        "gbdkVersion": version or detect_version(include_dir),
        "platform": platform,
        "headers": headers,
        "symbols": symbols,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--gbdk", required=True, type=Path,
                    help="GBDK-2020 root (or its include/ directory)")
    ap.add_argument("--out", required=True, type=Path, help="output JSON")
    ap.add_argument("--platform", default="gb", choices=sorted(PLATFORM_DIRS))
    ap.add_argument("--examples", type=Path,
                    help="GBDK examples directory, to link symbols to examples")
    ap.add_argument("--gbdk-version", help="override detected GBDK version")
    ap.add_argument("--doxygen", default="doxygen", help="doxygen binary")
    ap.add_argument("--keep-xml", type=Path,
                    help="copy Doxygen's XML output here (debugging)")
    ap.add_argument("--pretty", action="store_true", help="indent JSON")
    args = ap.parse_args(argv)

    db = generate(args.gbdk, args.platform, args.examples, args.gbdk_version,
                  args.doxygen, args.keep_xml)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as fh:
        if args.pretty:
            json.dump(db, fh, indent=2, ensure_ascii=False)
        else:
            json.dump(db, fh, separators=(",", ":"), ensure_ascii=False)
        fh.write("\n")
    kinds: dict[str, int] = {}
    for s in db["symbols"]:
        kinds[s["kind"]] = kinds.get(s["kind"], 0) + 1
    summary = ", ".join(f"{n} {k}" for k, n in sorted(kinds.items()))
    print(f"{args.out}: {len(db['headers'])} headers, {summary}",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
