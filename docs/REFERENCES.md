# Reference material

Upstream sources used while building GBDK Workshop, and what each is for.
None of them are vendored in this repository.

| Source | Licence | Used for |
|---|---|---|
| GBDK-2020 source (`gbdk-2020`, develop) | GPL-2.0+ / mixed, see its `licenses/` | Doxygen config (`docs/config/gbdk-2020-doxyfile`), sources of `lcc`, `png2asset`, `makebin`, `bankpack`, … for cross-compiling to Android (Spike 1). |
| GBDK-2020 4.6.0 linux-arm64 release | as above | Reference headers/examples for `tools/docsdb` (verified against it). Its binaries are glibc-linked (`/lib/ld-linux-aarch64.so.1`) and do **not** run on Android as-is; they need rebuilding against bionic with the NDK. |
| `gbdk-2020-sdcc` | GPL (SDCC) | Recipe for GBDK's SDCC build: SDCC svn trunk revision **16705**, the patch set in `Patches/` (sm83 HRAM/SFR export, sdld fixes, …) and the exact `./configure` flags (sm83/z80/mos6502 ports only, no ucsim, no docs, no device lib). Spike 1 reuses this with the NDK toolchain. SDCC source comes from SourceForge svn. |
| `GBTD_GBMB` (Delphi rebuild of GBTD/GBMB) | MIT | File-format reference for importing `.gbr` (GBTD tile sets) and `.gbm` (GBMB maps): `gbtd/FILES.PAS`, `gbmb/FILES.PAS`, `gbcomp/Gbofile.pas`. Also the GBDK-2020-compatible export layout. |
| `gbdk-2020-gallery` | Public domain | Index of real GBDK-2020 games/demos with source links (`data/*.js`): a corpus of real projects to test the project importer against. |
