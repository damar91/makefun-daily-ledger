#!/usr/bin/env python3
"""Render 'The Daily Ledger' front page for Monday 7 December 2026 to PNG."""

import os
import struct
import zlib

from fontdata import FONT_METRICS, FONTS

WIDTH = 1024
HEIGHT = 1024

# Core newspaper palette
PAPER = (246, 241, 230)       # #f6f1e6
INK = (20, 22, 26)            # #14161a
ACCENT = (140, 43, 29)        # #8c2b1d

# Subtle editorial tints derived to harmonize with paper & ink
CARD_BG = (239, 232, 216)     # #efe8d8
RULE_MUTED = (186, 177, 160)  # #bab1a0
INK_MUTED = (72, 76, 84)      # #484c54
SLATE = (47, 72, 88)          # #2f4858
SLATE_LIGHT = (92, 118, 134)  # #5c7686
OCHRE = (184, 134, 45)        # #b8862d
SKY_WARM = (229, 220, 200)    # #e5dcc8


class Canvas:
    """1024x1024 RGB software framebuffer using Python stdlib only."""

    def __init__(self, width: int = WIDTH, height: int = HEIGHT, bg: tuple[int, int, int] = PAPER) -> None:
        self.width = width
        self.height = height
        self.stride = width * 3
        self.buf = bytearray(bytes(bg) * (width * height))

    def set_px(self, x: int, y: int, color: tuple[int, int, int]) -> None:
        if 0 <= x < self.width and 0 <= y < self.height:
            idx = y * self.stride + x * 3
            self.buf[idx] = color[0]
            self.buf[idx + 1] = color[1]
            self.buf[idx + 2] = color[2]

    def fill_rect(self, x: int, y: int, w: int, h: int, color: tuple[int, int, int]) -> None:
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.width, x + w)
        y1 = min(self.height, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row_bytes = bytes(color) * (x1 - x0)
        row_len = (x1 - x0) * 3
        for py in range(y0, y1):
            idx = py * self.stride + x0 * 3
            self.buf[idx : idx + row_len] = row_bytes

    def stroke_rect(self, x: int, y: int, w: int, h: int, thickness: int, color: tuple[int, int, int]) -> None:
        self.fill_rect(x, y, w, thickness, color)
        self.fill_rect(x, y + h - thickness, w, thickness, color)
        self.fill_rect(x, y, thickness, h, color)
        self.fill_rect(x + w - thickness, y, thickness, h, color)

    def fill_circle(self, cx: int, cy: int, r: int, color: tuple[int, int, int]) -> None:
        r2 = r * r
        for dy in range(-r, r + 1):
            py = cy + dy
            if not (0 <= py < self.height):
                continue
            dx = int((r2 - dy * dy) ** 0.5)
            x0 = max(0, cx - dx)
            x1 = min(self.width, cx + dx + 1)
            if x1 > x0:
                idx = py * self.stride + x0 * 3
                self.buf[idx : idx + (x1 - x0) * 3] = bytes(color) * (x1 - x0)

    def draw_line(self, x0: int, y0: int, x1: int, y1: int, thickness: int, color: tuple[int, int, int]) -> None:
        dx = x1 - x0
        dy = y1 - y0
        steps = max(abs(dx), abs(dy), 1)
        r = thickness // 2
        for i in range(steps + 1):
            px = round(x0 + dx * i / steps)
            py = round(y0 + dy * i / steps)
            if thickness <= 1:
                self.set_px(px, py, color)
            else:
                self.fill_rect(px - r, py - r, thickness, thickness, color)

    def fill_polygon(self, points: list[tuple[int, int]], color: tuple[int, int, int]) -> None:
        if len(points) < 3:
            return
        min_y = max(0, min(p[1] for p in points))
        max_y = min(self.height - 1, max(p[1] for p in points))
        n = len(points)
        cbytes = bytes(color)
        for py in range(min_y, max_y + 1):
            xs: list[float] = []
            for i in range(n):
                x0, y0 = points[i]
                x1, y1 = points[(i + 1) % n]
                if (y0 <= py < y1) or (y1 <= py < y0):
                    xs.append(x0 + (py - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                sx = max(0, int(round(xs[i])))
                ex = min(self.width, int(round(xs[i + 1])) + 1)
                if ex > sx:
                    idx = py * self.stride + sx * 3
                    self.buf[idx : idx + (ex - sx) * 3] = cbytes * (ex - sx)

    def draw_text(self, x: int, y: int, text: str, font_key: str, color: tuple[int, int, int]) -> int:
        glyphs = FONTS[font_key]
        _, _, _, x_pad = FONT_METRICS[font_key]
        pen_x = x
        for ch in text:
            adv, rows = glyphs.get(ch, glyphs["?"])
            gx = pen_x - x_pad
            for ry, hex_row in enumerate(rows):
                py = y + ry
                if not (0 <= py < self.height):
                    continue
                for ni, nib in enumerate(hex_row):
                    if nib == "0":
                        continue
                    bits = int(nib, 16)
                    bx = gx + (ni << 2)
                    if bits & 8:
                        self.set_px(bx, py, color)
                    if bits & 4:
                        self.set_px(bx + 1, py, color)
                    if bits & 2:
                        self.set_px(bx + 2, py, color)
                    if bits & 1:
                        self.set_px(bx + 3, py, color)
            pen_x += adv
        return pen_x - x

    def to_png_bytes(self) -> bytes:
        raw = bytearray()
        for y in range(self.height):
            raw.append(0)
            start = y * self.stride
            raw.extend(self.buf[start : start + self.stride])

        def chunk(tag: bytes, data: bytes) -> bytes:
            crc = zlib.crc32(tag + data) & 0xFFFFFFFF
            return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", crc)

        ihdr = struct.pack("!IIBBBBB", self.width, self.height, 8, 2, 0, 0, 0)
        idat = zlib.compress(bytes(raw), 9)
        return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def text_width(font_key: str, text: str) -> int:
    glyphs = FONTS[font_key]
    return sum(glyphs.get(ch, glyphs["?"])[0] for ch in text)


def wrap_text(font_key: str, text: str, max_width: int) -> list[str]:
    """Wrap text into lines that do not exceed max_width pixels."""
    space_w = FONTS[font_key][" "][0]
    lines: list[str] = []
    cur_words: list[str] = []
    cur_w = 0
    for word in text.split():
        ww = text_width(font_key, word)
        if not cur_words:
            cur_words = [word]
            cur_w = ww
        elif cur_w + space_w + ww <= max_width:
            cur_words.append(word)
            cur_w += space_w + ww
        else:
            lines.append(" ".join(cur_words))
            cur_words = [word]
            cur_w = ww
    if cur_words:
        lines.append(" ".join(cur_words))
    return lines


def draw_wrapped(
    canvas: Canvas,
    x: int,
    y: int,
    text: str,
    font_key: str,
    max_width: int,
    line_step: int,
    color: tuple[int, int, int],
    max_lines: int | None = None,
) -> int:
    lines = wrap_text(font_key, text, max_width)
    if max_lines is not None:
        lines = lines[:max_lines]
    cur_y = y
    for line in lines:
        canvas.draw_text(x, cur_y, line, font_key, color)
        cur_y += line_step
    return cur_y


def draw_double_rule(canvas: Canvas, x: int, y: int, width: int, thick: int = 3, gap: int = 3) -> None:
    canvas.fill_rect(x, y, width, thick, INK)
    canvas.fill_rect(x, y + thick + gap, width, 1, INK)


def draw_lead_illustration(canvas: Canvas, x: int, y: int, w: int, h: int) -> None:
    """Draw a flat geometric scene for the Reko Diq mine suspension story."""
    canvas.fill_rect(x, y, w, h, CARD_BG)
    canvas.stroke_rect(x, y, w, h, 2, INK)

    ix, iy, iw, ih = x + 6, y + 6, w - 12, h - 36
    canvas.fill_rect(ix, iy, iw, ih, SKY_WARM)
    canvas.stroke_rect(ix, iy, iw, ih, 1, RULE_MUTED)

    # Desert sun
    canvas.fill_circle(ix + iw - 54, iy + 46, 22, OCHRE)

    # Distant and near mountain ridges (Balochistan)
    canvas.fill_polygon(
        [(ix, iy + ih - 34), (ix + 78, iy + 62), (ix + 165, iy + ih - 34)],
        SLATE_LIGHT,
    )
    canvas.fill_polygon(
        [(ix + 115, iy + ih - 34), (ix + 215, iy + 52), (ix + iw, iy + ih - 34)],
        SLATE,
    )
    canvas.fill_polygon(
        [(ix, iy + ih - 24), (ix + 46, iy + 116), (ix + 120, iy + ih - 24)],
        INK_MUTED,
    )

    # Stepped open-pit mine terraces
    canvas.fill_rect(ix, iy + ih - 38, iw, 18, OCHRE)
    canvas.fill_rect(ix, iy + ih - 20, iw, 20, INK)
    canvas.fill_rect(ix + 34, iy + ih - 28, iw - 68, 8, (150, 108, 36))

    # Geometric mining headframe tower + pulley wheel
    tx, ty = ix + 150, iy + 66
    canvas.draw_line(tx, ty, tx - 32, iy + ih - 38, 4, INK)
    canvas.draw_line(tx, ty, tx + 32, iy + ih - 38, 4, INK)
    canvas.draw_line(tx - 18, ty + 48, tx + 18, ty + 48, 3, INK)
    canvas.draw_line(tx - 24, ty + 84, tx + 24, ty + 84, 3, INK)
    canvas.fill_circle(tx, ty, 13, ACCENT)
    canvas.fill_circle(tx, ty, 6, SKY_WARM)
    canvas.draw_line(tx, ty + 13, tx, iy + ih - 38, 2, ACCENT)

    # Bold closure / alert diamond badge at top-left
    bx, by = ix + 34, iy + 36
    canvas.fill_polygon([(bx, by - 20), (bx + 20, by), (bx, by + 20), (bx - 20, by)], ACCENT)
    canvas.fill_rect(bx - 10, by - 3, 20, 6, PAPER)

    # Caption bar inside bottom of illustration panel
    cap = "Reko Diq site, Balochistan"
    cw = text_width("sans_16", cap)
    canvas.draw_text(x + (w - cw) // 2, y + h - 25, cap, "sans_16", INK_MUTED)


def draw_card_icon(canvas: Canvas, kind: str, x: int, y: int, size: int = 38) -> None:
    """Draw a crisp 38x38 flat geometric icon for a secondary story card."""
    canvas.fill_rect(x, y, size, size, CARD_BG)
    canvas.stroke_rect(x, y, size, size, 1, INK)
    cx = x + size // 2
    cy = y + size // 2

    if kind == "tunnel":
        canvas.fill_rect(x + 5, y + 14, size - 10, size - 19, INK)
        canvas.fill_circle(cx, y + 15, 11, INK)
        canvas.fill_circle(cx, y + 17, 7, PAPER)
        canvas.fill_polygon([(cx, y + 12), (cx - 6, y + 29), (cx + 6, y + 29)], ACCENT)
        canvas.fill_polygon([(cx, y + 19), (cx - 3, y + 29), (cx + 3, y + 29)], OCHRE)
    elif kind == "flag":
        canvas.fill_rect(x + 4, y + size - 10, size - 8, 6, SLATE)
        canvas.fill_rect(x + 9, y + 6, 3, size - 14, INK)
        canvas.fill_circle(x + 10, y + 6, 2, OCHRE)
        # Half-staff flag positioned mid-pole
        canvas.fill_rect(x + 12, y + 15, 19, 12, ACCENT)
        canvas.fill_rect(x + 12, y + 15, 8, 6, SLATE)
    elif kind == "shield":
        canvas.fill_circle(cx, cy, 13, SLATE)
        canvas.fill_circle(cx, cy, 10, PAPER)
        canvas.fill_rect(cx - 2, cy - 7, 4, 14, ACCENT)
        canvas.fill_rect(cx - 7, cy - 2, 14, 4, ACCENT)
    elif kind == "boat":
        canvas.fill_rect(x + 4, y + 24, size - 8, 5, SLATE)
        canvas.fill_rect(x + 4, y + 31, size - 8, 3, SLATE_LIGHT)
        canvas.fill_polygon(
            [(x + 7, y + 17), (x + 31, y + 17), (x + 26, y + 24), (x + 12, y + 24)],
            INK,
        )
        canvas.fill_polygon([(cx - 1, y + 7), (cx + 9, y + 16), (cx - 1, y + 16)], ACCENT)
    elif kind == "strike":
        # Fuel barrel + diagonal roadblock bar
        canvas.fill_rect(x + 11, y + 8, 16, 22, SLATE)
        canvas.fill_rect(x + 10, y + 13, 18, 2, INK)
        canvas.fill_rect(x + 10, y + 22, 18, 2, INK)
        canvas.draw_line(x + 6, y + 30, x + 31, y + 8, 4, ACCENT)


def draw_masthead(canvas: Canvas) -> None:
    margin = 32
    full_w = WIDTH - margin * 2

    canvas.fill_rect(margin, 18, full_w, 2, ACCENT)

    title = "THE DAILY LEDGER"
    tw = text_width("serif_bold_58", title)
    canvas.draw_text((WIDTH - tw) // 2, 24, title, "serif_bold_58", INK)

    draw_double_rule(canvas, margin, 95, full_w, thick=2, gap=3)

    dateline_left = "Monday 7 December 2026"
    dateline_mid = "INTERNATIONAL EDITION"
    dateline_right = "World News in One Page"
    canvas.draw_text(margin + 2, 106, dateline_left, "sans_16", INK)
    mw = text_width("sans_16", dateline_mid)
    canvas.draw_text((WIDTH - mw) // 2, 106, dateline_mid, "sans_16", ACCENT)
    rw = text_width("sans_16", dateline_right)
    canvas.draw_text(WIDTH - margin - rw - 2, 106, dateline_right, "sans_16", INK)

    draw_double_rule(canvas, margin, 129, full_w, thick=3, gap=3)


def draw_lead_story(canvas: Canvas) -> None:
    margin = 32
    text_w = 612
    y_top = 148

    # Kicker pill + region tag
    kicker = "LEAD STORY"
    kw = text_width("sans_bold_20", kicker)
    canvas.fill_rect(margin, y_top, kw + 16, 26, ACCENT)
    canvas.draw_text(margin + 8, y_top + 2, kicker, "sans_bold_20", PAPER)
    canvas.draw_text(margin + kw + 26, y_top + 2, "SOUTH ASIA \u00b7 PAKISTAN", "sans_bold_20", ACCENT)

    headline = "Barrick Halts Pakistan Mine After Deadly Raid"
    y_after_h = draw_wrapped(canvas, margin, y_top + 36, headline, "sans_bold_40", text_w, 45, INK)

    body = (
        "Militants stormed Barrick's Reko Diq camp in Balochistan, killing eight "
        "hostages (five Pakistanis, two South Africans, one Australian) and a soldier. "
        "Forces killed seven attackers, rescued over 1,000 workers, and halted operations."
    )
    y_after_b = draw_wrapped(canvas, margin, y_after_h + 10, body, "sans_20", text_w, 24, INK)

    source_y = 400
    assert y_after_b + 8 <= source_y, f"Lead body overflow: {y_after_b} > {source_y}"
    source_line = "Source: Al Jazeera \u00b7 7 December 2026"
    canvas.draw_text(margin, source_y, source_line, "sans_16", INK_MUTED)

    draw_lead_illustration(canvas, 668, y_top, 324, 270)
    draw_double_rule(canvas, margin, 430, WIDTH - margin * 2, thick=2, gap=3)


def draw_secondary_card(
    canvas: Canvas,
    x: int,
    y: int,
    w: int,
    h: int,
    story: dict[str, str],
    headline_font: str,
    headline_step: int,
) -> None:
    pad = 10
    inner_w = w - pad * 2
    draw_card_icon(canvas, story["icon"], x + pad, y + 6, size=38)
    canvas.draw_text(x + pad + 48, y + 14, story["region"], "sans_bold_20", ACCENT)

    y_after_h = draw_wrapped(
        canvas,
        x + pad,
        y + 52,
        story["headline"],
        headline_font,
        inner_w,
        headline_step,
        INK,
    )
    y_after_b = draw_wrapped(
        canvas,
        x + pad,
        y_after_h + 8,
        story["body"],
        "sans_20",
        inner_w,
        22,
        INK,
    )

    source_y = y + h - 24
    assert y_after_b + 6 <= source_y, f"Card '{story['headline']}' overflow: {y_after_b} > {source_y}"
    source_line = f"Source: {story['source']} \u00b7 7 December 2026"
    canvas.draw_text(x + pad, source_y, source_line, "sans_16", INK_MUTED)


def draw_secondary_grid(canvas: Canvas) -> None:
    row1_stories = [
        {
            "region": "EAST ASIA",
            "icon": "tunnel",
            "headline": "Tunnel Fire Kills 26 in China's Fujian",
            "body": (
                "Twenty-six people died when a truck's tires caught fire inside Fujian's "
                "Jikeng Tunnel, trapping a bus in toxic smoke; police detained the driver."
            ),
            "source": "Associated Press",
        },
        {
            "region": "NORTH AMERICA",
            "icon": "flag",
            "headline": "U.S. Marks 85th Pearl Harbor Anniversary",
            "body": (
                "Flags across federal buildings and states flew at half-staff on Monday, "
                "honoring the 2,403 Americans killed in the December 7, 1941 attack."
            ),
            "source": "White House",
        },
    ]

    row2_stories = [
        {
            "region": "MIDDLE EAST",
            "icon": "shield",
            "headline": "Dead Sea Summit Backs Laws of War",
            "body": (
                "Over 100 nations meet in Jordan on Monday for the Humanity in War "
                "summit, seeking pledges to protect civilians and hospitals."
            ),
            "source": "ICRC",
        },
        {
            "region": "EUROPE",
            "icon": "boat",
            "headline": "Nearly 2,000 Migrants Reach Crete",
            "body": (
                "Greece saw its largest surge of the year as nearly 2,000 migrants "
                "from Libya landed on Crete and Gavdos over one weekend."
            ),
            "source": "AP",
        },
        {
            "region": "LATIN AMERICA",
            "icon": "strike",
            "headline": "Bolivia Deploys Troops for Strike",
            "body": (
                "Bolivia deployed troops nationwide to protect infrastructure as "
                "unions launched an indefinite strike over diesel price hikes."
            ),
            "source": "Anadolu",
        },
    ]

    # Row 1: 2 wide cards (y=446..698, height=252)
    r1_y, r1_h = 446, 252
    r1_w = 468
    draw_secondary_card(canvas, 32, r1_y, r1_w, r1_h, row1_stories[0], "sans_bold_29", 32)
    canvas.fill_rect(511, r1_y + 6, 1, r1_h - 12, RULE_MUTED)
    draw_secondary_card(canvas, 524, r1_y, r1_w, r1_h, row1_stories[1], "sans_bold_29", 32)

    # Divider between Row 1 and Row 2
    canvas.fill_rect(32, 706, 960, 1, INK)

    # Row 2: 3 cards (y=716..974, height=258)
    r2_y, r2_h = 716, 258
    r2_w = 308
    xs = [32, 358, 684]
    for i, story in enumerate(row2_stories):
        draw_secondary_card(canvas, xs[i], r2_y, r2_w, r2_h, story, "sans_bold_20", 24)
    canvas.fill_rect(349, r2_y + 6, 1, r2_h - 12, RULE_MUTED)
    canvas.fill_rect(675, r2_y + 6, 1, r2_h - 12, RULE_MUTED)


def draw_footer(canvas: Canvas) -> None:
    margin = 32
    canvas.fill_rect(margin, 982, WIDTH - margin * 2, 2, INK)
    footer_left = "The Daily Ledger  \u00b7  Monday 7 December 2026"
    footer_right = "International Wire Digest  \u00b7  Front Page Edition"
    canvas.draw_text(margin, 991, footer_left, "sans_16", INK_MUTED)
    rw = text_width("sans_16", footer_right)
    canvas.draw_text(WIDTH - margin - rw, 991, footer_right, "sans_16", INK_MUTED)


def main() -> None:
    canvas = Canvas()
    draw_masthead(canvas)
    draw_lead_story(canvas)
    draw_secondary_grid(canvas)
    draw_footer(canvas)

    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "entry.png")
    with open(out_path, "wb") as f:
        f.write(canvas.to_png_bytes())


if __name__ == "__main__":
    main()
