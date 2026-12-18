"""Generate a 32x32 pixel-art sprite sheet (6 cols x 4 rows) for the chick butler."""

from pathlib import Path

from PIL import Image

PALETTE = {
    ".": (0, 0, 0, 0),
    "O": (90, 56, 33, 255),  # warm dark brown outline
    "Y": (255, 225, 92, 255),  # main chick yellow
    "L": (255, 246, 176, 255),  # highlight yellow
    "S": (240, 182, 46, 255),  # shade yellow
    "W": (255, 255, 255, 255),  # eye sparkle
    "E": (46, 29, 18, 255),  # eye dark brown
    "P": (255, 152, 142, 255),  # rosy cheek
    "B": (255, 146, 46, 255),  # orange beak/feet
    "D": (212, 98, 24, 255),  # dark orange shade
    "M": (208, 74, 60, 255),  # open mouth interior
    "N": (44, 66, 94, 255),  # butler bowtie navy
    "G": (242, 206, 120, 255),  # bowtie gold knot
    "H": (255, 118, 92, 255),  # happy heart/note
    "K": (255, 212, 72, 255),  # sparkle gold
    "Q": (248, 242, 232, 255),  # thought bubble fill
    "C": (168, 134, 96, 255),  # thought bubble outline
}


def blank():
    return [["." for _ in range(32)] for _ in range(32)]


def set_px(g, x, y, c):
    if 0 <= x < 32 and 0 <= y < 32:
        g[y][x] = c


def fill_ellipse(g, cx, cy, rx, ry, c):
    for y in range(32):
        for x in range(32):
            if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0:
                g[y][x] = c


def add_outline(g, outline="O", ignore=(".", "H", "K", "Q", "C")):
    src = [row[:] for row in g]
    for y in range(32):
        for x in range(32):
            if src[y][x] == ".":
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < 32 and 0 <= ny < 32 and src[ny][nx] not in ignore:
                        g[y][x] = outline
                        break


def draw_chick(
    dy=0,
    squish=0,  # 0=normal, 1=squished slightly wider/shorter, -1=stretched
    tuft_dx=0,
    wing_l=0,  # 0=down, 1=mid, 2=up
    wing_r=0,
    eyes="open",  # 'open', 'blink', 'happy', 'left', 'right', 'up'
    beak="closed",  # 'closed', 'sm', 'lg'
    feet="stand",  # 'stand', 'step_l', 'step_r', 'jump'
    fx=None,  # None, 'happy1', 'happy2', 'think1', 'think2', 'think3'
):
    g = blank()
    cx = 16
    cy = 18 + dy + (1 if squish == 1 else 0)
    rx = 7.4 + (0.6 if squish == 1 else (-0.4 if squish == -1 else 0))
    ry = 7.2 + (-0.6 if squish == 1 else (0.5 if squish == -1 else 0))

    # Feet first (behind body)
    foot_y = 26 + (dy if feet == "jump" else 0)
    if feet == "stand":
        for fx_x in (12, 13, 18, 19):
            set_px(g, fx_x, 26, "B")
        for fx_x in (11, 12, 13, 14, 17, 18, 19, 20):
            set_px(g, fx_x, 27, "B")
        set_px(g, 11, 27, "D")
        set_px(g, 20, 27, "D")
    elif feet == "step_l":
        for fx_x in (11, 12, 13):
            set_px(g, fx_x, 26, "B")
        for fx_x in (18, 19):
            set_px(g, fx_x, 26, "B")
        for fx_x in (17, 18, 19, 20):
            set_px(g, fx_x, 27, "B")
    elif feet == "step_r":
        for fx_x in (12, 13):
            set_px(g, fx_x, 26, "B")
        for fx_x in (11, 12, 13, 14):
            set_px(g, fx_x, 27, "B")
        for fx_x in (18, 19, 20):
            set_px(g, fx_x, 26, "B")
    elif feet == "jump":
        for fx_x in (12, 13, 18, 19):
            set_px(g, fx_x, foot_y, "B")
        for fx_x in (11, 12, 13, 18, 19, 20):
            set_px(g, fx_x, foot_y + 1, "D")

    # Wings (behind/side of body)
    def wing(side, state):
        # side: -1 left, +1 right
        base_x = cx + side * int(round(rx))
        base_y = cy + 1
        if state == 0:  # resting down
            pts = [(0, 0), (side, 1), (side, 2), (side, 3), (0, 3), (0, 2), (0, 1)]
        elif state == 1:  # mid flap
            pts = [
                (0, -1),
                (side, -1),
                (side * 2, 0),
                (side * 2, 1),
                (side, 1),
                (0, 1),
                (0, 0),
            ]
        else:  # high flap
            pts = [
                (0, -2),
                (side, -3),
                (side * 2, -3),
                (side * 2, -2),
                (side, -1),
                (0, 0),
                (0, -1),
            ]
        for dx, wy in pts:
            set_px(g, base_x + dx, base_y + wy, "S" if wy >= 2 else "Y")

    wing(-1, wing_l)
    wing(1, wing_r)

    # Plump Chick Body (pear-shaped: slightly narrower head, rounder belly)
    fill_ellipse(g, cx, cy + 1.5, rx, ry - 0.5, "Y")
    fill_ellipse(g, cx, cy - 3.2, rx - 1.2, 5.2, "Y")

    # Bottom shading & belly highlight
    for y in range(32):
        for x in range(32):
            if g[y][x] == "Y":
                if y >= cy + 5:
                    g[y][x] = "S"
                elif (x - (cx - 1.5)) ** 2 / 14 + (y - (cy - 4.5)) ** 2 / 8 <= 1.0:
                    g[y][x] = "L"
                elif (x - cx) ** 2 / 16 + (y - (cy + 3.2)) ** 2 / 7 <= 1.0:
                    g[y][x] = "L"

    # Top tuft feathers
    ty = int(cy - 8)
    for tx, tty in (
        (cx - 1 + tuft_dx, ty - 1),
        (cx + tuft_dx, ty - 2),
        (cx + tuft_dx, ty - 1),
        (cx + 1 + tuft_dx, ty - 1),
        (cx + 2 + tuft_dx, ty - 2),
    ):
        set_px(g, tx, tty, "Y")
    set_px(g, cx + tuft_dx, ty - 2, "L")

    # Add warm outline around body/wings/feet/tuft
    add_outline(g, "O")

    # Bowtie (butler accent)
    by = int(cy + 3)
    set_px(g, cx - 2, by, "N")
    set_px(g, cx - 1, by, "N")
    set_px(g, cx - 2, by + 1, "N")
    set_px(g, cx + 1, by, "N")
    set_px(g, cx + 2, by, "N")
    set_px(g, cx + 2, by + 1, "N")
    set_px(g, cx, by, "G")
    set_px(g, cx, by + 1, "G")

    # Rosy cheeks
    ey = int(cy - 2)
    for dx in (-5, -4, 4, 5):
        set_px(g, cx + dx, ey + 2, "P")

    # Eyes
    ex_l, ex_r = cx - 3, cx + 3
    if eyes == "open":
        for ex in (ex_l, ex_r):
            set_px(g, ex, ey, "E")
            set_px(g, ex + 1, ey, "E")
            set_px(g, ex, ey + 1, "E")
            set_px(g, ex + 1, ey + 1, "E")
            set_px(g, ex, ey, "W")
    elif eyes == "blink":
        for ex in (ex_l, ex_r):
            set_px(g, ex, ey + 1, "E")
            set_px(g, ex + 1, ey + 1, "E")
    elif eyes == "happy":
        for ex in (ex_l, ex_r):
            set_px(g, ex - 1, ey + 1, "E")
            set_px(g, ex, ey, "E")
            set_px(g, ex + 1, ey, "E")
            set_px(g, ex + 2, ey + 1, "E")
    elif eyes == "left":
        for ex in (ex_l - 1, ex_r - 1):
            set_px(g, ex, ey, "E")
            set_px(g, ex + 1, ey, "E")
            set_px(g, ex, ey + 1, "E")
            set_px(g, ex + 1, ey + 1, "E")
            set_px(g, ex, ey, "W")
    elif eyes == "right":
        for ex in (ex_l + 1, ex_r + 1):
            set_px(g, ex, ey, "E")
            set_px(g, ex + 1, ey, "E")
            set_px(g, ex, ey + 1, "E")
            set_px(g, ex + 1, ey + 1, "E")
            set_px(g, ex + 1, ey, "W")
    elif eyes == "up":
        for ex in (ex_l, ex_r):
            set_px(g, ex, ey - 1, "E")
            set_px(g, ex + 1, ey - 1, "E")
            set_px(g, ex, ey, "E")
            set_px(g, ex + 1, ey, "E")
            set_px(g, ex, ey - 1, "W")

    # Beak
    bky = ey + 2
    if beak == "closed":
        set_px(g, cx - 1, bky, "B")
        set_px(g, cx, bky, "B")
        set_px(g, cx + 1, bky, "B")
        set_px(g, cx, bky + 1, "D")
    elif beak == "sm":
        set_px(g, cx - 1, bky, "B")
        set_px(g, cx, bky, "B")
        set_px(g, cx + 1, bky, "B")
        set_px(g, cx, bky + 1, "M")
        set_px(g, cx, bky + 2, "D")
    elif beak == "lg":
        set_px(g, cx - 1, bky - 1, "B")
        set_px(g, cx, bky - 1, "B")
        set_px(g, cx + 1, bky - 1, "B")
        set_px(g, cx - 1, bky, "M")
        set_px(g, cx, bky, "M")
        set_px(g, cx + 1, bky, "M")
        set_px(g, cx, bky + 1, "M")
        set_px(g, cx - 1, bky + 1, "D")
        set_px(g, cx + 1, bky + 1, "D")
        set_px(g, cx, bky + 2, "D")

    # Floating FX (happy sparkles / hearts, or thinking dots)
    if fx == "happy1":
        for x, y in ((6, 5), (7, 4), (8, 5), (7, 6)):
            set_px(g, x, y, "H")
        set_px(g, 25, 6, "K")
        set_px(g, 24, 7, "K")
        set_px(g, 26, 7, "K")
        set_px(g, 25, 8, "K")
    elif fx == "happy2":
        for x, y in ((5, 3), (6, 2), (7, 3), (6, 4)):
            set_px(g, x, y, "H")
        set_px(g, 26, 4, "K")
        set_px(g, 25, 5, "K")
        set_px(g, 27, 5, "K")
        set_px(g, 26, 6, "K")
    elif fx in ("think1", "think2", "think3"):
        # Tiny thought bubble dots floating above right
        set_px(g, 24, 7, "Q")
        set_px(g, 23, 7, "C")
        if fx in ("think2", "think3"):
            for x, y in ((25, 5), (26, 5), (25, 6), (26, 6)):
                set_px(g, x, y, "Q")
            set_px(g, 24, 5, "C")
        if fx == "think3":
            for x, y in ((27, 3), (28, 3), (29, 3), (27, 4), (28, 4), (29, 4)):
                set_px(g, x, y, "Q")
            set_px(g, 28, 3, "C")

    return g


def build_sheet():
    # 4 rows x 6 cols (32x32 each -> 192x128)
    # Row 0: Idle breathing + blink + subtle wing twitch
    row0 = [
        draw_chick(dy=0, squish=0, tuft_dx=0, wing_l=0, wing_r=0, eyes="open"),
        draw_chick(dy=0, squish=1, tuft_dx=0, wing_l=0, wing_r=0, eyes="open"),
        draw_chick(dy=0, squish=0, tuft_dx=1, wing_l=1, wing_r=0, eyes="open"),
        draw_chick(dy=0, squish=1, tuft_dx=0, wing_l=0, wing_r=0, eyes="blink"),
        draw_chick(dy=0, squish=0, tuft_dx=0, wing_l=0, wing_r=1, eyes="open"),
        draw_chick(dy=0, squish=0, tuft_dx=-1, wing_l=0, wing_r=0, eyes="open"),
    ]
    # Row 1: Playful active idle (waddle walk + look around + little hop)
    row1 = [
        draw_chick(
            dy=-1, squish=0, tuft_dx=-1, wing_l=1, wing_r=0, eyes="left", feet="step_l"
        ),
        draw_chick(
            dy=0, squish=1, tuft_dx=0, wing_l=0, wing_r=0, eyes="left", feet="stand"
        ),
        draw_chick(
            dy=-1, squish=0, tuft_dx=1, wing_l=0, wing_r=1, eyes="right", feet="step_r"
        ),
        draw_chick(
            dy=0, squish=1, tuft_dx=0, wing_l=0, wing_r=0, eyes="right", feet="stand"
        ),
        draw_chick(
            dy=-2, squish=-1, tuft_dx=0, wing_l=2, wing_r=2, eyes="open", feet="jump"
        ),
        draw_chick(
            dy=0, squish=1, tuft_dx=0, wing_l=1, wing_r=1, eyes="open", feet="stand"
        ),
    ]
    # Row 2: Speaking (beak open/close + lively bounce + flapping wings)
    row2 = [
        draw_chick(
            dy=0, squish=0, tuft_dx=0, wing_l=0, wing_r=0, eyes="open", beak="closed"
        ),
        draw_chick(
            dy=-1, squish=-1, tuft_dx=1, wing_l=1, wing_r=1, eyes="open", beak="sm"
        ),
        draw_chick(
            dy=-2, squish=-1, tuft_dx=0, wing_l=2, wing_r=2, eyes="open", beak="lg"
        ),
        draw_chick(
            dy=-1, squish=0, tuft_dx=-1, wing_l=1, wing_r=1, eyes="open", beak="sm"
        ),
        draw_chick(
            dy=0, squish=1, tuft_dx=0, wing_l=0, wing_r=1, eyes="open", beak="closed"
        ),
        draw_chick(
            dy=-1, squish=0, tuft_dx=1, wing_l=1, wing_r=2, eyes="open", beak="lg"
        ),
    ]
    # Row 3: Cols 0-2 Thinking, Cols 3-5 Happy/Petted
    row3 = [
        draw_chick(
            dy=0,
            squish=0,
            tuft_dx=-1,
            wing_l=0,
            wing_r=1,
            eyes="up",
            beak="closed",
            fx="think1",
        ),
        draw_chick(
            dy=0,
            squish=1,
            tuft_dx=0,
            wing_l=1,
            wing_r=0,
            eyes="up",
            beak="closed",
            fx="think2",
        ),
        draw_chick(
            dy=-1,
            squish=0,
            tuft_dx=1,
            wing_l=1,
            wing_r=1,
            eyes="up",
            beak="closed",
            fx="think3",
        ),
        draw_chick(
            dy=0,
            squish=1,
            tuft_dx=0,
            wing_l=1,
            wing_r=1,
            eyes="happy",
            beak="sm",
            feet="stand",
            fx="happy1",
        ),
        draw_chick(
            dy=-3,
            squish=-1,
            tuft_dx=0,
            wing_l=2,
            wing_r=2,
            eyes="happy",
            beak="lg",
            feet="jump",
            fx="happy2",
        ),
        draw_chick(
            dy=-1,
            squish=0,
            tuft_dx=1,
            wing_l=2,
            wing_r=2,
            eyes="happy",
            beak="sm",
            feet="stand",
            fx="happy1",
        ),
    ]

    rows = [row0, row1, row2, row3]
    sheet = Image.new("RGBA", (32 * 6, 32 * 4), (0, 0, 0, 0))
    for r, row in enumerate(rows):
        for c, grid in enumerate(row):
            for y in range(32):
                for x in range(32):
                    sheet.putpixel((c * 32 + x, r * 32 + y), PALETTE[grid[y][x]])

    out = Path("templates/default/chick-sheet.png")
    sheet.save(out)
    print("saved", out, sheet.size, out.stat().st_size, "bytes")


if __name__ == "__main__":
    build_sheet()
