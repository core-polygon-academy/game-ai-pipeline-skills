"""Build contact_sheet.png (3x3 grid of the element sheets) and floor_plate_roll.png (roll by half a 1.2 m plate, seam check).

Run: python3 make_contact_sheet.py   (from any cwd; needs Pillow)
"""
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
NAMES = ["counter_bay", "trolley_cases", "waiting_pod",
         "noodle_stall", "hanging_signs", "ceiling_kit",
         "wall_services", "glazing_view", "floor_plate"]
CELL_W, CELL_H, PAD, LABEL_H = 800, 520, 16, 34
BG = (22, 28, 34)


def font(size):
    for p in ["/System/Library/Fonts/Helvetica.ttc", "/System/Library/Fonts/SFNS.ttf"]:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    return ImageFont.load_default()


def contact_sheet():
    cols, rows = 3, 3
    W = cols * CELL_W + (cols + 1) * PAD
    H = rows * (CELL_H + LABEL_H) + (rows + 1) * PAD
    sheet = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(sheet)
    f = font(24)
    for i, name in enumerate(NAMES):
        im = Image.open(HERE / f"{name}.png").convert("RGB")
        im.thumbnail((CELL_W, CELL_H), Image.LANCZOS)
        c, r = i % cols, i // cols
        x0 = PAD + c * (CELL_W + PAD)
        y0 = PAD + r * (CELL_H + LABEL_H + PAD)
        sheet.paste(im, (x0 + (CELL_W - im.width) // 2, y0 + (CELL_H - im.height) // 2))
        d.text((x0 + 4, y0 + CELL_H + 6), f"{name}.png", fill=(120, 230, 230), font=f)
    sheet.save(HERE / "contact_sheet.png")
    return sheet.size


def floor_roll():
    im = Image.open(HERE / "floor_plate.png").convert("RGB")
    # half a 1.2 m plate = a quarter of the 2.4 m (2x2 plate) texture; puts the texture edges mid-frame
    rolled = ImageChops.offset(im, im.width // 4, im.height // 4)
    rolled.save(HERE / "floor_plate_roll.png")
    return rolled.size


if __name__ == "__main__":
    print("contact_sheet.png", contact_sheet())
    print("floor_plate_roll.png", floor_roll())
