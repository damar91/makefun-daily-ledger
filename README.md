# The Daily Ledger — Today's News in One Image (Monday 7 December 2026)

`main.py` is a deterministic, standard-library-only Python 3 program (`os`, `struct`, `zlib`) that renders a `1024x1024` RGB newspaper front-page PNG to `$MAKEFUN_OUTPUT_DIR/entry.png` (default `/output/entry.png`).

## Run

```bash
MAKEFUN_OUTPUT_DIR=./out python3 main.py
```

## Files

- `main.py` — Pure-stdlib newspaper front-page renderer and PNG encoder (no PIL, no network, no system clock reads).
- `fontdata.py` — Embedded 1-bit DejaVu glyph bitmaps and metrics generated at build time by `make_font.py`.
- `make_font.py` — Build-time script (uses Pillow) that rasterized `/usr/share/fonts/truetype/dejavu/` fonts into `fontdata.py`.
- `NEWS.md` — Documents the six sourced stories featured on the front page:
  1. **South Asia (Lead):** Barrick Halts Pakistan Mine After Deadly Raid (*Al Jazeera*)
  2. **East Asia:** Tunnel Fire Kills 26 in China's Fujian (*Associated Press*)
  3. **North America:** U.S. Marks 85th Pearl Harbor Anniversary (*White House*)
  4. **Middle East:** Dead Sea Summit Backs Laws of War (*ICRC*)
  5. **Europe:** Nearly 2,000 Migrants Reach Crete (*AP*)
  6. **Latin America:** Bolivia Deploys Troops for Strike (*Anadolu*)
