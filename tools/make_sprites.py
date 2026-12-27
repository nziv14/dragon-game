"""Build the dragon sprites in sprites/ from the artwork in art/.

Developer tool, run it again after changing the artwork (the game itself doesn't need it):
    pip install pillow
    python tools/make_sprites.py

For every stage picture it removes the background, then paints one copy in every dragon color of the shop
(body, belly and wings are recolored separately, keeping the shading) and one small eye patch per eye color.
The pets only lose their background. The foods, drinks, pizzeria items and the hen are cut out of the
sheets in art/ (see ITEM_SHEETS) into squares, and the game backgrounds are cut to the size of a game. It prints each picture's size and eye patch box (x, y, width, height)
for SPRITE_ART and PET_ART in dragon_game.py.
"""
import colorsys
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import dragon_game as game  # noqa: E402

ART = os.path.join(ROOT, "art")
OUT = os.path.join(ROOT, "sprites")
LONG_SIDE = 480
PET_LONG_SIDE = 300  # pets are drawn much smaller than the dragon

# Color families in the artwork (HSV hue in degrees): the teal body, the mint belly, the violet wings, the green eyes.
BODY_HUE, WING_HUE, IRIS_HUES = 165, 262, (75, 140)


def _hex(color):
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _hsv(rgb):
    return colorsys.rgb_to_hsv(*rgb)


def _near(h, center, full, fade):
    d = abs((h - center + 180) % 360 - 180)
    return 1.0 if d <= full else max(0.0, 1 - (d - full) / (fade - full)) if d < fade else 0.0


def _ramp(x, a, b):
    return 0.0 if x <= a else 1.0 if x >= b else (x - a) / (b - a)


def weights(r, g, b):
    """How much a pixel belongs to the body, the belly, the wings and the iris."""
    h, s, v = _hsv((r / 255, g / 255, b / 255))
    h *= 360
    teal = _near(h, BODY_HUE, 32, 50)
    body = teal * _ramp(s, 0.28, 0.5) * _ramp(v, 0.08, 0.2)
    belly = _near(h, 150, 45, 70) * (1 - _ramp(s, 0.28, 0.5)) * _ramp(v, 0.55, 0.7) * _ramp(s, 0.04, 0.09)
    wing = _near(h, WING_HUE, 28, 45) * _ramp(s, 0.15, 0.3)
    iris = (1.0 if IRIS_HUES[0] <= h <= IRIS_HUES[1] else 0.0) * _ramp(s, 0.3, 0.45) * _ramp(v, 0.2, 0.3)
    return body, belly, wing, iris


KEY = (255, 0, 255)


def _clear(rgb, alpha, seeds):
    """Make the white area around each seed point transparent (flood fill)."""
    w, h = rgb.size
    for x, y in seeds:
        x, y = min(max(0, round(x)), w - 1), min(max(0, round(y)), h - 1)
        r, g, b = rgb.getpixel((x, y))
        if r > 225 and g > 225 and b > 225:
            ImageDraw.floodfill(rgb, (x, y), KEY, thresh=40)
    a, px = alpha.load(), rgb.load()
    for y in range(h):
        for x in range(w):
            if px[x, y] == KEY:
                a[x, y] = 0


def make_alpha(im, holes=()):
    """The picture with a transparent background (same size): a white background is flood-filled from the
    borders (and from `holes`, e.g. a donut hole); an existing alpha is cleaned."""
    w, h = im.size
    if im.mode != "RGBA" or im.getchannel("A").getextrema()[0] > 0:
        rgb = im.convert("RGB")
        alpha = Image.new("L", im.size, 255)
        edge = [(x, y) for x in range(0, w, 16) for y in (0, h - 1)] + [(x, y) for y in range(0, h, 16) for x in (0, w - 1)]
        _clear(rgb, alpha, edge)
        im = im.convert("RGB")
        im.putalpha(alpha)
    if holes:
        alpha = im.getchannel("A")
        _clear(im.convert("RGB"), alpha, holes)
        im.putalpha(alpha)
    alpha = im.getchannel("A")
    solid = alpha.point(lambda a: 255 if a > 100 else 0).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))
    alpha = Image.composite(alpha, Image.new("L", alpha.size, 0), solid.filter(ImageFilter.MaxFilter(5)))
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.7))
    im.putalpha(alpha)
    return im


def crop_visible(im):
    return im.crop(im.getchannel("A").point(lambda a: 255 if a > 20 else 0).getbbox())


def remove_background(im):
    return crop_visible(make_alpha(im))


def shrink(im, long_side=LONG_SIDE):
    w, h = im.size
    f = long_side / max(w, h)
    return im.convert("RGBa").resize((round(w * f), round(h * f)), Image.LANCZOS).convert("RGBA")


def reference(im, index):
    """The typical color (HSV) of one part of the artwork."""
    total, acc = 0.0, [0.0, 0.0, 0.0]
    px = im.load()
    for y in range(0, im.size[1], 2):
        for x in range(0, im.size[0], 2):
            r, g, b, a = px[x, y]
            if a < 200:
                continue
            w = weights(r, g, b)[index]
            if w > 0.9:
                for i, v in enumerate(_hsv((r / 255, g / 255, b / 255))):
                    acc[i] += v * w
                total += w
    return [v / total for v in acc]


def remap(rgb, source, target):
    """rgb (0-1) of the source part, moved to the target color, keeping its light and shade."""
    h, s, v = _hsv(rgb)
    th, ts, tv = _hsv(target)
    s2 = min(1.0, s * ts / max(source[1], 0.01))
    v2 = min(1.0, v * tv / max(source[2], 0.01))
    return colorsys.hsv_to_rgb(th if ts > 0.02 else h, s2, v2)


def recolor(im, refs, colors):
    """colors: (body, belly, wing) as hex."""
    out = im.copy()
    src, dst = im.load(), out.load()
    targets = [_hex(c) for c in colors]
    for y in range(im.size[1]):
        for x in range(im.size[0]):
            r, g, b, a = src[x, y]
            if a == 0:
                continue
            ws = weights(r, g, b)[:3]
            if not any(ws):
                continue
            rgb = (r / 255, g / 255, b / 255)
            keep = max(0.0, 1 - sum(ws))
            acc = [c * keep for c in rgb]
            for w, ref, target in zip(ws, refs, targets):
                if w:
                    for i, c in enumerate(remap(rgb, ref, target)):
                        acc[i] += c * w
            dst[x, y] = tuple(round(min(1.0, c) * 255) for c in acc) + (a,)
    return out


def eye_patch(im, iris_ref, color):
    """Only the irises, painted in the eye color (transparent elsewhere); returns (patch, (x, y))."""
    patch = Image.new("RGBA", im.size, (0, 0, 0, 0))
    src, dst = im.load(), patch.load()
    target = _hex(color)
    for y in range(im.size[1]):
        for x in range(im.size[0]):
            r, g, b, a = src[x, y]
            w = weights(r, g, b)[3] if a else 0
            if w > 0:
                rgb = remap((r / 255, g / 255, b / 255), iris_ref, target)
                dst[x, y] = tuple(round(c * 255) for c in rgb) + (round(a * w),)
    # Only the two eyes: drop stray greenish specks elsewhere in the picture.
    solid = patch.getchannel("A").point(lambda a: 255 if a > 60 else 0)
    solid = solid.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(9))
    box = solid.getbbox()
    return patch.crop(box), box[:2]


def save(im, name):
    """256-color PNGs (they look the same and are about 5 times smaller for the web), at full size and at
    every smaller size in game.SPRITE_MIPS (the desktop game without Pillow can only shrink by skipping pixels)."""
    base, ext = os.path.splitext(name)
    for mip in game.SPRITE_MIPS:
        small = im if mip == 1 else im.convert("RGBa").resize(
            (max(1, round(im.size[0] / mip)), max(1, round(im.size[1] / mip))), Image.LANCZOS).convert("RGBA")
        small = small.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.FLOYDSTEINBERG)
        small.save(os.path.join(OUT, base + ("-%d" % mip if mip > 1 else "") + ext), optimize=True)


# Sheets of items in a grid (columns, rows), named left to right and top to bottom, and the square size
# (pixels) each item is saved at, centered with transparent margins.
ITEM_SHEETS = [
    ("sheet_fruit1.png", 3, 2, ["apple", "banana", "orange", "pear", "grapes", "strawberry"], "food_", 160),
    ("sheet_fruit2.png", 3, 2, ["cherries", "watermelon", "carrot", "cucumber", "tomato", "pepper"], "food_", 160),
    ("sheet_food1.png", 3, 2, ["corn", "broccoli", "pizza", "hamburger", "hotdog", "cake"], "food_", 160),
    ("sheet_food2.png", 3, 2, ["food_cupcake", "food_donut", "food_cookie", "food_icecream", "drink_potion_energy",
                               "drink_potion_super"], "", 160),
    ("sheet_drinks.png", 4, 2, ["water", "juice", "grape_juice", "lemonade", "soda", "milkshake", "milkshake_choc",
                                "milkshake_vanilla"], "drink_", 200),
    ("sheet_toppings.png", 4, 2, ["topping_olives", "topping_mushrooms", "topping_corn", "topping_pepper",
                                  "topping_onion", "topping_pineapple", "topping_basil", "bowl"], "", 96),
    ("sheet_pizzeria.png", 2, 2, ["jar_tomato_sauce", "jar_cream_sauce", "cheese", "board"], "", 160),
    ("sheet_pizzas.png", 3, 2, ["dough", "tomato_sauce", "cream_sauce", "tomato_sauce_cheese", "cream_sauce_cheese",
                                "cheese"], "pizza_", 400),
]
ITEM_SIZE = {"bowl": 160, "board": 320}

# Sheets saved tightly cropped (not squares), longest side in pixels; their sizes go to sprite_sizes.py so the
# game can fit them into a box and stand them on the floor.
FURNITURE_SHEETS = [
    ("sheet_beds.png", 5, 2, ["bed_blue", "bed_pink", "bed_green", "bed_yellow", "bed_purple", "bed_red", "bed_prince",
                              "bed_princess", "bed_royal", "bed_queen"], 320),
    ("sheet_fridges.png", 4, 2, ["fridge_white", "fridge_red", "fridge_mint", "fridge_yellow", "fridge_pink",
                                 "fridge_blue", "fridge_purple", "fridge_black"], 280),
    ("sheet_sofas.png", 4, 2, ["sofa_green", "sofa_orange", "sofa_blue", "sofa_pink", "sofa_yellow", "sofa_purple",
                               "sofa_red", "table_wood"], 280),
    ("sheet_tables_lamps.png", 4, 3, ["table_white", "table_red", "table_blue", "table_picnic", "table_cloth_blue",
                                      "lamp_basic", "lamp_pink", "lamp_blue", "lamp_star", "lamp_mushroom", "lamp_lava",
                                      "lamp_lava_green"], 220),
    ("sheet_rugs_plants.png", 5, 2, ["rug_red", "rug_blue", "rug_rainbow", "rug_stripes", "rug_purple", "rug_flower",
                                     "rug_leaf", "plant_cactus", "plant_flower", "plant_tree"], 280),
    ("sheet_pictures.png", 3, 3, ["pic_sun", "pic_mountain", "pic_night", "pic_sea", "pic_rainbow", "pic_flowers",
                                  "pic_heart", "pic_cat", "pic_dragon"], 200),
    ("sheet_hats_faces.png", 5, 2, ["hat_party", "hat_cap", "hat_wizard", "hat_top", "hat_crown", "hat_chef",
                                    "face_glasses", "face_sun", "face_mask", "neck_bow"], 200),
    ("sheet_neck.png", 3, 1, ["neck_scarf", "neck_medal", "neck_cape"], 240),
]
# The empty room: where its floor starts and the window (box in the art), and where the window goes in the room.
ROOM_ART = {"floor": 590, "baseboard": 545, "window": (728, 28, 1252, 482), "window_at": (545, 112, 165)}
# White holes inside an item to make transparent: points as fractions of the item's width and height.
HOLES = {"food_donut": [(0.5, 0.5)], "topping_onion": [(0.5, 0.5)], "topping_olives": [(0.5, 0.5)],
         "food_cherries": [(0.42, 0.35), (0.46, 0.45), (0.5, 0.55)],
         "face_glasses": [(0.27, 0.5), (0.73, 0.5)], "face_mask": [(0.3, 0.5), (0.7, 0.5)],
         "neck_medal": [(0.5, 0.18)], "neck_scarf": [(0.5, 0.2)]}
SINGLES = [("chicken.png", "chicken", 220)]
BACKGROUNDS = ("bg_garden", "bg_night", "bg_kitchen")  # the size of a game, game.W x game.H


def _components(alpha, step=2):
    """Connected visible areas of a (downscaled) alpha mask: list of (pixel set, bbox) in full-size pixels."""
    small = alpha.resize((alpha.size[0] // step, alpha.size[1] // step))
    w, h = small.size
    px = small.load()
    seen = bytearray(w * h)
    found = []
    for sy in range(h):
        for sx in range(w):
            if seen[sy * w + sx] or px[sx, sy] < 60:
                continue
            stack, pixels = [(sx, sy)], []
            seen[sy * w + sx] = 1
            while stack:
                x, y = stack.pop()
                pixels.append((x, y))
                for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if 0 <= nx < w and 0 <= ny < h and not seen[ny * w + nx] and px[nx, ny] >= 60:
                        seen[ny * w + nx] = 1
                        stack.append((nx, ny))
            xs, ys = [p[0] for p in pixels], [p[1] for p in pixels]
            found.append((pixels, (min(xs) * step, min(ys) * step, (max(xs) + 1) * step, (max(ys) + 1) * step),
                          (sum(xs) / len(xs) * step, sum(ys) / len(ys) * step)))
    return found


def fit_square(im, size):
    """The item scaled to fit a size x size square (with a small margin), centered."""
    im = crop_visible(im)
    f = size * 0.94 / max(im.size)
    im = im.convert("RGBa").resize((max(1, round(im.size[0] * f)), max(1, round(im.size[1] * f))),
                                   Image.LANCZOS).convert("RGBA")
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(im, ((size - im.size[0]) // 2, (size - im.size[1]) // 2), im)
    return out


def cut_sheet(path, cols, rows, names, prefix, size, tight=False):
    """Cut every item of a sheet. Squares of `size`, or with tight=True cropped to the item (longest side `size`)."""
    sheet = make_alpha(Image.open(path))
    w, h = sheet.size
    parts = [(box, center, len(pixels)) for pixels, box, center in _components(sheet.getchannel("A"))
             if len(pixels) >= 12]
    biggest = max(n for _b, _c, n in parts)
    groups, owner = {}, []
    for box, (cx, cy), n in parts:  # the items themselves, by the grid cell of their center
        if n >= biggest * 0.08:
            cell = min(int(cy * rows / h), rows - 1) * cols + min(int(cx * cols / w), cols - 1)
            groups.setdefault(cell, []).append(box)
            owner.append((box, cell))

    def gap(a, b):
        return max(a[0] - b[2], b[0] - a[2], 0) + max(a[1] - b[3], b[1] - a[3], 0)

    for box, _center, n in parts:  # small bits (a straw tip, sparkles) belong to the nearest item
        if n < biggest * 0.08:
            groups[min(owner, key=lambda o: gap(box, o[0]))[1]].append(box)
    for i, name in enumerate(names):
        boxes = groups[i]
        box = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
        item = sheet.crop(box)
        if prefix + name in HOLES:
            item = make_alpha(item, [(item.size[0] * fx, item.size[1] * fy) for fx, fy in HOLES[prefix + name]])
        if tight:
            save(shrink(crop_visible(item), size), prefix + name + ".png")
        else:
            save(fit_square(item, ITEM_SIZE.get(name, size)), prefix + name + ".png")


def save_background(name):
    """A game background: covers game.W x game.H (cut from the top), as a sharp JPEG for the web and
    a PNG for the desktop game without Pillow."""
    im = Image.open(os.path.join(ART, name + ".png")).convert("RGB")
    for scale, ext in ((2, ".jpg"), (1, ".png")):
        w, h = game.W * scale, game.H * scale
        f = max(w / im.size[0], h / im.size[1])
        big = im.resize((round(im.size[0] * f), round(im.size[1] * f)), Image.LANCZOS)
        top = big.size[1] - h
        big = big.crop(((big.size[0] - w) // 2, top, (big.size[0] - w) // 2 + w, top + h))
        if ext == ".jpg":
            big.save(os.path.join(OUT, name + ext), quality=84, optimize=True, progressive=True)
        else:
            big.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG).save(
                os.path.join(OUT, name + ext), optimize=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    only = sys.argv[1:]  # e.g. "items" to rebuild only the items
    if "items" in only:
        build_items()
        write_sizes()
        return
    build_items()
    colors = [i for i in game.SHOP_ITEMS if i["category"] == "color"]
    eyes = [i for i in game.SHOP_ITEMS if i["category"] == "eyes"]
    info = {}
    for art in game.SPRITE_STAGES:
        im = shrink(remove_background(Image.open(os.path.join(ART, "dragon_%s.png" % art))))
        refs = [reference(im, i) for i in range(4)]
        for item in colors:
            save(recolor(im, refs[:3], item["value"]), "dragon_%s_%s.png" % (art, item["id"].split("_", 1)[1]))
        box = None
        for item in eyes:
            patch, offset = eye_patch(im, refs[3], item["value"])
            box = offset + patch.size
            save(patch, "eyes_%s_%s.png" % (art, item["id"].split("_", 1)[1]))
        info[art] = {"size": im.size, "eyes": box}
        print(art, "done", file=sys.stderr)
    for pet in game.PETS:
        im = shrink(remove_background(Image.open(os.path.join(ART, "pet_%s.png" % pet["id"]))), PET_LONG_SIDE)
        save(im, "pet_%s.png" % pet["id"])
        info[pet["id"]] = im.size
    write_sizes()
    print(info)


def build_room():
    """The empty room in every wall color of the shop (room_<wall id>.jpg / .png), game.ROOM_W x game.ROOM_H.
    The wall is repainted from a plain part of it, and the window is put back where the room wants it."""
    art = Image.open(os.path.join(ART, "room.png")).convert("RGB")
    aw = art.size[0]
    scale = 2
    rw, rh, floor_y = game.ROOM_W * scale, game.ROOM_H * scale, game.FLOOR_Y * scale
    f = (rh - floor_y) / (art.size[1] - ROOM_ART["floor"])  # the floor part fills the room's floor
    lower = art.crop((0, ROOM_ART["baseboard"], aw, art.size[1]))
    lower = lower.resize((rw, round(lower.size[1] * f)), Image.LANCZOS)
    base_h = round((ROOM_ART["floor"] - ROOM_ART["baseboard"]) * f)
    wall_h = floor_y - base_h
    plain = art.crop((40, 60, 660, ROOM_ART["baseboard"] - 10)).resize((rw, wall_h), Image.LANCZOS)
    x1, y1, x2, y2 = ROOM_ART["window"]
    window = art.crop((x1, y1, x2, y2))
    wx, wy, wheight = ROOM_ART["window_at"]
    wsize = (round(window.size[0] * wheight * scale / window.size[1]), wheight * scale)
    window = window.resize(wsize, Image.LANCZOS)
    white = sum(plain.resize((1, 1), Image.LANCZOS).getpixel((0, 0))) / 3 / 255  # the wall's own brightness
    for wall in game.furniture_of("wall"):
        tint = _hex(wall["value"])
        def paint(im):
            bands = [band.point(lambda v, t=t: min(255, round(v / white * t))) for band, t in zip(im.split(), tint)]
            return Image.merge("RGB", bands)

        room = Image.new("RGB", (rw, rh))
        room.paste(paint(plain), (0, 0))
        room.paste(lower, (0, wall_h))
        # The wall around the window and its white frame get the paint too; the glass and curtains don't.
        neutral = window.convert("HSV").getchannel("S").point(lambda s: 255 if s < 12 else 0 if s > 22 else
                                                               round((22 - s) * 25.5))
        room.paste(Image.composite(paint(window), window, neutral), (wx * scale - wsize[0] // 2, wy * scale - wsize[1] // 2))
        name = "room_" + wall["id"].split("_", 1)[1]
        room.save(os.path.join(OUT, name + ".jpg"), quality=84, optimize=True, progressive=True)
        room.resize((game.ROOM_W, game.ROOM_H), Image.LANCZOS).quantize(
            colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG).save(
            os.path.join(OUT, name + ".png"), optimize=True)


def write_sizes():
    """sprite_sizes.py: the size of every picture in sprites/, for the game (which can't read PNG headers on the web)."""
    sizes = {}
    for name in sorted(os.listdir(OUT)):
        base, ext = os.path.splitext(name)
        if ext == ".png" and not base.endswith(("-2", "-4")):
            sizes[base] = Image.open(os.path.join(OUT, name)).size
    with open(os.path.join(ROOT, "sprite_sizes.py"), "w", encoding="utf-8") as f:
        f.write('"""Made by tools/make_sprites.py - do not edit. Size (width, height) of every picture in sprites/."""\n')
        f.write("SIZES = {\n")
        for base, (w, h) in sizes.items():
            f.write("    %r: (%d, %d),\n" % (base, w, h))
        f.write("}\n")


def build_items():
    for path, cols, rows, names, prefix, size in ITEM_SHEETS:
        cut_sheet(os.path.join(ART, path), cols, rows, names, prefix, size)
        print(path, "done", file=sys.stderr)
    for path, cols, rows, names, size in FURNITURE_SHEETS:
        cut_sheet(os.path.join(ART, path), cols, rows, names, "", size, tight=True)
        print(path, "done", file=sys.stderr)
    build_room()
    for path, name, size in SINGLES:
        save(fit_square(make_alpha(Image.open(os.path.join(ART, path))), size), name + ".png")
    for name in BACKGROUNDS:
        save_background(name)


if __name__ == "__main__":
    main()
