from PIL import Image, ImageDraw
import math

im = Image.new("RGB", (1024, 1024), "#101923")
d = ImageDraw.Draw(im)
for i in range(8):
    a = math.pi * i / 4

    def point(x, y):
        return (
            512 + x * math.cos(a) - y * math.sin(a),
            512 + x * math.sin(a) + y * math.cos(a),
        )

    d.line(
        [point(x, y) for x, y in [(86, 0), (245, -76), (415, 0), (245, 76), (86, 0)]],
        fill="#e5c595",
        width=19,
        joint="curve",
    )
d.ellipse((466, 466, 558, 558), fill="#fff0c8")
for n in (192, 512):
    im.resize((n, n), Image.Resampling.LANCZOS).save(f"public/{n}.png")
