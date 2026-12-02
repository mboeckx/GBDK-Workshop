"""Tests for gbdk_docsdb against hand-written fixture headers.

Run from tools/docsdb:  python3 -m unittest discover -s tests
Requires `doxygen` on PATH.
"""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import gbdk_docsdb  # noqa: E402

FIXTURE = HERE / "fixtures" / "gbdk"


@unittest.skipIf(shutil.which("doxygen") is None, "doxygen not installed")
class DocsDbTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = gbdk_docsdb.generate(FIXTURE, examples=FIXTURE / "examples")
        cls.by_name = {}
        for s in cls.db["symbols"]:
            cls.by_name.setdefault(s["name"], []).append(s)

    def sym(self, name, kind=None):
        matches = [s for s in self.by_name.get(name, [])
                   if kind is None or s["kind"] == kind]
        self.assertEqual(len(matches), 1, f"{name}/{kind}: {matches}")
        return matches[0]

    def test_metadata(self):
        self.assertEqual(self.db["schema"], 1)
        self.assertEqual(self.db["platform"], "gb")
        self.assertEqual(self.db["gbdkVersion"], "4.3.0")

    def test_other_platforms_excluded(self):
        self.assertNotIn("sms_only_function", self.by_name)
        self.assertNotIn("sms/sms.h", [h["path"] for h in self.db["headers"]])

    def test_function_params_and_docs(self):
        s = self.sym("set_sprite_data")
        self.assertEqual(s["header"], "gb/gb.h")
        self.assertEqual(s["include"], "<gb/gb.h>")
        self.assertEqual(s["returnType"], "void")
        self.assertEqual(
            s["signature"],
            "void set_sprite_data(uint8_t first_tile, uint8_t nb_tiles, "
            "const uint8_t *data)")
        self.assertEqual([(p["name"], p["type"]) for p in s["params"]],
                         [("first_tile", "uint8_t"), ("nb_tiles", "uint8_t"),
                          ("data", "const uint8_t *")])
        self.assertEqual(s["params"][2]["description"],
                         "Pointer to 2bpp tile data (16 bytes per tile)")
        self.assertEqual(s["brief"],
                         "Copies tile data into VRAM for the sprite layer.")
        self.assertEqual(s["attributes"], ["OLDCALL", "PRESERVES_REGS(b, c)"])
        self.assertIn("LCD is busy", s["warnings"][0])

    def test_sdcc_register_lists_do_not_leak_as_variables(self):
        for bogus in ("b", "c", "d", "e", "h", "l"):
            self.assertNotIn(bogus, self.by_name)
        self.assertEqual(self.sym("vsync")["signature"], "void vsync(void)")
        self.assertEqual(self.sym("vsync")["attributes"],
                         ["PRESERVES_REGS(b, c, d, e, h, l)"])

    def test_returns_code_block_see_note(self):
        s = self.sym("joypad")
        self.assertEqual(s["params"], [])
        self.assertIn("J_RIGHT", s["returns"])
        self.assertIn("```c\nif (joypad() & J_A) {\n    jump();\n}\n```",
                      s["details"])
        v = self.sym("vsync")
        self.assertEqual(v["see"], ["joypad"])
        self.assertEqual(v["notes"],
                         ["Interrupts must be enabled or this never returns."])

    def test_banked_and_deprecated(self):
        s = self.sym("banked_print")
        self.assertEqual(s["attributes"], ["BANKED"])
        self.assertEqual(s["deprecated"], "Use print_text() instead.")

    def test_variadic(self):
        s = self.sym("printf")
        self.assertEqual(s["signature"],
                         "void printf(const char *format, ...)")
        self.assertEqual(s["params"][1],
                         {"name": "...", "type": "...",
                          "description": "Values to format"})
        self.assertIn("%d", s["details"])

    def test_inline_function(self):
        s = self.sym("move_sprite")
        self.assertEqual(len(s["params"]), 3)
        self.assertEqual(s["params"][0]["description"], "Sprite number (0-39)")

    def test_defines(self):
        self.assertEqual(self.sym("J_A")["value"], "0x10U")
        self.assertEqual(self.sym("J_RIGHT")["see"], ["joypad"])
        self.assertEqual(self.sym("SHOW_SPRITES")["value"],
                         "LCDC_REG|=LCDCF_OBJON")

    def test_brief_ignores_abbreviations(self):
        self.assertEqual(self.sym("__GBDK_VERSION")["brief"],
                         "GBDK version as an integer, e.g. 430 for 4.3.0.")

    def test_title_line_brief(self):
        s = self.sym("OAM_item_t", "struct")
        self.assertEqual(s["brief"], "Sprite attribute entry")
        self.assertEqual(s["details"],
                         "Used to fill the shadow OAM. Fields follow the "
                         "hardware layout.")
        self.assertEqual([f["name"] for f in s["fields"]],
                         ["y", "x", "tile", "prop"])
        self.assertEqual([f["brief"] for f in s["fields"]],
                         ["Y position", "X position", "", ""])

    def test_hardware_register_type(self):
        s = self.sym("LCDC_REG", "variable")
        self.assertEqual(s["type"], "volatile uint8_t")
        self.assertEqual(s["brief"], "LCD control register")

    def test_struct_fields(self):
        s = self.sym("metasprite_t", "struct")
        self.assertEqual([f["name"] for f in s["fields"]],
                         ["dy", "dx", "dtile", "props"])
        f = self.sym("dtile", "field")
        self.assertEqual((f["parent"], f["type"]), ("metasprite_t", "uint8_t"))
        self.sym("metasprite_t", "typedef")

    def test_enum_values_with_implicit_numbering(self):
        e = self.sym("screen_mode_t", "enum")
        self.assertEqual([(v["name"], v["value"]) for v in e["values"]],
                         [("MODE_HBLANK", "0"), ("MODE_VBLANK", "1"),
                          ("MODE_OAM", "2")])
        v = self.sym("MODE_VBLANK", "enumvalue")
        self.assertEqual((v["parent"], v["brief"]),
                         ("screen_mode_t", "Vertical blank"))

    def test_variables_and_tables(self):
        s = self.sym("shadow_OAM")
        self.assertEqual(s["signature"], "uint8_t shadow_OAM[160]")
        self.assertIn("| Byte | Meaning |", s["details"])
        self.assertEqual(self.sym("_current_bank")["type"], "volatile uint8_t")

    def test_function_pointer_typedef(self):
        s = self.sym("int_handler")
        self.assertEqual(s["signature"], "typedef void(*int_handler)(void)")
        self.assertEqual(s["attributes"], ["NONBANKED"])

    def test_examples_linking_ignores_comments(self):
        self.assertEqual(self.sym("joypad")["examples"],
                         ["gb/colorbar/main.c", "gb/sprites/main.c"])
        self.assertEqual(self.sym("vsync")["examples"], ["gb/sprites/main.c"])
        self.assertNotIn("examples", self.sym("move_sprite"))

    def test_cli_writes_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "db.json"
            rc = gbdk_docsdb.main(["--gbdk", str(FIXTURE), "--out", str(out)])
            self.assertEqual(rc, 0)
            data = json.loads(out.read_text())
            self.assertEqual(len(data["symbols"]), len(self.db["symbols"]))


if __name__ == "__main__":
    unittest.main()
