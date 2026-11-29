import sys
from PIL import Image
src, dst = sys.argv[1], sys.argv[2]
for i in range(1,152):
    im = Image.open(f"{src}/{i}.png").convert("RGBA")
    im.thumbnail((320,320), Image.LANCZOS)
    im.save(f"{dst}/{i}.webp", "WEBP", quality=82, method=6)
