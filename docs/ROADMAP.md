# Roadmap

Risk first: each spike can invalidate the architecture, so they come before
feature work. Each phase ends with something usable on the Titan 2.

## Phase 0 — Spikes

1. **On-device toolchain**: cross-compile GBDK-2020 + SDCC for
   `aarch64-linux-android`, ship via `jniLibs`, build `examples/gb/*` on the
   Titan 2 from inside a test app. Validate the symlink approach for `lcc`.
   Measure build time.
2. **Emulator core**: SameBoy via JNI — video, audio (AAudio), input, 59.7 Hz
   pacing, save states.
3. **Source-level breakpoint**: build with `-debug`, parse `.cdb`, set a
   breakpoint on a C line (including inside a banked function) and stop there
   with correct locals.

## Phase 1 — Write, build, run (MVP core)

Start with the design system and a component gallery reviewed on the Titan 2
(see [UI.md](UI.md)). Then: Project creation from templates, file tree, Sora Editor with syntax
highlighting, GBDK docs DB, completion + signature help + long-press docs,
snippets, build with clickable errors, run in emulator.

## Phase 2 — Debugger

Breakpoints from editor gutter, C stepping, locals/watches, tile/map/OAM/palette
viewers, memory and I/O views, watchpoints.

## Phase 3 — Graphics

Sprite editor with metasprites and CGB palettes, then tilemap editor.
Code generation wired into the build.

## Phase 4 — Version control

JGit integration, GitHub sign-in, branches, push/pull, release upload of ROMs.

## Phase 5 — Sound

hUGEDriver song model, `.uge` import, player-ROM preview, simple pattern UI,
instrument editors, SFX editor.

## Phase 6 — Fonts and import

Font importer for the supplied fonts, Makefile-mode build, importer for
existing GBDK-2020 projects.

## Open questions

- Final data layout of the in-house VWF runtime (1bpp glyphs + width table is
  the baseline).
- SFX runtime format alongside hUGEDriver.
- Which GBDK-2020 version(s) to bundle.
