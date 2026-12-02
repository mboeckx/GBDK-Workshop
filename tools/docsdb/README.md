# GBDK docs database generator

Builds `gbdk-docs.json`, the offline documentation database behind the code
editor's completion popups, signature help and long-press documentation panel.

It runs Doxygen (XML output) over the GBDK-2020 headers for one platform and
converts the result to compact JSON. GBDK's own API reference is generated
from the same Doxygen comments, so the app shows the same text as the
official docs.

## Requirements

- Python 3.10+ (standard library only)
- `doxygen` (tested with 1.9.8)

## Usage

```sh
python3 gbdk_docsdb.py \
    --gbdk /path/to/gbdk \
    --examples /path/to/gbdk/examples \
    --out build/gbdk-docs.json
```

| Option | Meaning |
|---|---|
| `--gbdk` | GBDK-2020 root or its `include/` directory |
| `--out` | Output JSON file |
| `--platform` | Header set to index (default `gb`, covers GB and GBC) |
| `--examples` | Links each symbol to up to 5 example `.c` files that use it |
| `--gbdk-version` | Override the version read from `__GBDK_VERSION` |
| `--pretty` | Indented JSON (default is minified) |
| `--keep-xml DIR` | Keep Doxygen's XML for debugging |

For `gb`, the indexed directories are `include/`, `include/gb`,
`include/gbdk`, `include/asm` and `include/asm/sm83`. Other platforms'
headers (`sms`, `nes`, `msx`, …) are skipped.

## Tests

```sh
python3 -m unittest discover -s tests
```

The fixtures under `tests/fixtures/gbdk` are hand-written headers in GBDK's
documentation style, not copies of the real headers.

Verified against GBDK-2020 4.6.0 (linux-arm64 release): 49 headers,
998 symbols (222 functions, 570 macros, 60 typedefs, 106 variables/registers,
9 structs/unions, 31 fields), ~360 KB minified, generated in under a second.

## Output format (schema 1)

```jsonc
{
  "schema": 1,
  "generator": "gbdk_docsdb",
  "gbdkVersion": "4.3.0",
  "platform": "gb",
  "headers": [ { "path": "gb/gb.h", "brief": "...", "details": "..." } ],
  "symbols": [ /* sorted by name, case-insensitive */ ]
}
```

Fields shared by every symbol:

| Field | Description |
|---|---|
| `name` | Identifier |
| `kind` | `function`, `define`, `typedef`, `variable`, `enum`, `enumvalue`, `struct`, `union`, `field` |
| `header`, `line` | Header path relative to `include/`, and line number |
| `include` | Ready-to-insert include, e.g. `<gb/gb.h>` |
| `signature` | Clean C declaration for display (SDCC qualifiers removed) |
| `brief` | One-sentence summary (completion popup) |
| `details` | Full description in Markdown (long-press panel), optional |

Optional fields by kind:

| Field | Kinds | Description |
|---|---|---|
| `returnType` | function | Return type |
| `params` | function, define | `[{name, type, description, default?}]`; variadic is `{"name": "...", "type": "..."}` |
| `attributes` | function, typedef, variable | SDCC/GBDK qualifiers, e.g. `BANKED`, `OLDCALL`, `PRESERVES_REGS(b, c)` |
| `returns` | function | Return value description |
| `value` | define, enumvalue | Macro body or enum value (implicit values are computed) |
| `type` | typedef, variable, field | Type |
| `values` | enum | `[{name, value, brief}]` |
| `fields` | struct, union | `[{name, type, brief}]` |
| `parent` | field, enumvalue | Owning struct/union/enum |
| `notes`, `warnings` | any | From `@note` / `@warning` |
| `see` | any | Related symbol names, from `@see` |
| `deprecated` | any | Deprecation message |
| `examples` | any | Example files (relative to the examples dir) using the symbol |

## Notes

- SDCC syntax such as `PRESERVES_REGS(b, c)` confuses Doxygen's C parser, so
  these macros are hidden from Doxygen. Qualifiers are then read back from
  the declaration in the header source and reported in `attributes`.
- Hardware registers (`__REG`) are shown as `volatile uint8_t`.
- Struct fields without their own comment take their description from
  `@param` entries on the struct, which is how GBDK documents e.g.
  `metasprite_t`.
- References to pages of the GBDK manual (e.g. `docs_chars_varargs`) are kept
  as plain text; Doxygen's warnings about them go to a log file, not stderr.
- The one-line summary is the first sentence of the description, ignoring
  common abbreviations ("e.g.", "i.e.", …), or a title line without
  punctuation (GBDK style). An explicit `@brief` wins.
- Project-local symbols are not covered here. The app indexes those itself
  with tree-sitter (see `docs/SPEC.md` §3).
