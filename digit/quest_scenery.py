"""The landscapes of Desktop Quest: the realm as a map seen from above, and the insides of the dungeons with their light.

Both are painted once into a picture, because they don't change. The soft parts, such as shores and cave walls,
are made with numpy: each tile's kind is spread over the pixels around it, and noise bends the edges. Trees,
mountains and small things are drawn on top. The same realm or dungeon always gives the same picture.
"""
import math
import random

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

import quest_art as art
import quest_land as land

FINE = 0.5 # The soft parts have half the pixels, and nobody sees it
# One look for each chapter: two kinds of grass, sand, shallow and deep water, road, leaves, needles, rock and what lies on the peaks
BIOMES = [
    dict(grass=("#6f9f4a", "#4f8440"), sand="#d9c58b", water=("#5cb6cf", "#23668f"), road="#c9a873", leaves=("#4c8f3c", "#6fae48", "#3d7a3a"), needles="#2f6b47", rock="#8b8a93", peak="#f3f6fb", flowers=("#ffd84d", "#ff8fb1", "#ffffff")),
    dict(grass=("#b99a4e", "#94793c"), sand="#ecd8a0", water=("#56b0ab", "#1f6770"), road="#dcc08a", leaves=("#d9822b", "#c2502d", "#e0a93a"), needles="#6d7a35", rock="#a07a5e", peak="#f0dcc0", flowers=("#ff7a4d", "#fff0b0", "#c94f6d")),
    dict(grass=("#dfe9f1", "#bccfdd"), sand="#c4d3dc", water=("#9fd6ea", "#4a86ad"), road="#a99f97", leaves=("#a8c7cf", "#8fb3bf", "#c6dbe0"), needles="#4d7c78", rock="#7f8a9b", peak="#ffffff", flowers=("#9fd0ff", "#ffffff", "#c7b5ff")),
    dict(grass=("#5d5566", "#453f52"), sand="#7a6a70", water=("#d9632b", "#8a2416"), road="#8d7b76", leaves=("#6b4a5e", "#7d5868", "#54405a"), needles="#3b3a4d", rock="#4b4654", peak="#c8503a", flowers=("#ff8a4d", "#b56bff", "#ffd27a")),
]
# Floor, a second tone of it, the front of the walls, their tops, and the color of the lights
INSIDES = {
    "halls": ("#6b6780", "#58546c", "#575372", "#2c2940", "#ffb45e"), "cave": ("#7a6656", "#65544a", "#5b4a41", "#2d2526", "#7de0ff"), "crypt": ("#5c6480", "#4a516c", "#474c6b", "#232640", "#a7ff9b"),
    "mine": ("#8a6d4c", "#74593e", "#6b5038", "#33271f", "#ffc65e"), "temple": ("#8a9078", "#6f7a63", "#707a66", "#2c362f", "#ffe08a"), "ember": ("#4f4448", "#3f363c", "#4a383a", "#241a1e", "#ff7a2e"), "inn": ("#96683f", "#80552f", "#cbb58c", "#33241c", "#ffc36b"), "dump": ("#665a70", "#52485e", "#544a63", "#29233a", "#9dff7a"),
}


def rgb(color):
    color = QColor(color)
    return np.array([color.red(), color.green(), color.blue()], np.float32)


def mix(a, b, part): return a + (b - a) * part[..., None]


def spread(tiles, x, y, soft=True):
    """The value of a field of tiles at each pixel. x and y are in tiles."""
    tall, wide = tiles.shape
    if not soft: return tiles[np.clip(y.astype(np.int32), 0, tall - 1), np.clip(x.astype(np.int32), 0, wide - 1)]
    x, y = np.clip(x - 0.5, 0, wide - 1.001), np.clip(y - 0.5, 0, tall - 1.001)
    i, j = x.astype(np.int32), y.astype(np.int32)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    right, below = np.minimum(i + 1, wide - 1), np.minimum(j + 1, tall - 1)
    top = tiles[j, i] * (1 - u) + tiles[j, right] * u
    return top * (1 - v) + (tiles[below, i] * (1 - u) + tiles[below, right] * u) * v


class Noise:
    """Soft random fields over the same pixels."""

    def __init__(self, seed, x, y):
        self.luck, self.x, self.y = np.random.default_rng(seed), x - x.min(), y - y.min()

    def at(self, size, rounds=1):
        found, weight = np.zeros(self.x.shape, np.float32), 0.0
        for n in range(rounds):
            each = size / 2 ** n
            knots = self.luck.random((int(self.y.max() / each) + 3, int(self.x.max() / each) + 3), np.float32)
            found += spread(knots, self.x / each + 0.5, self.y / each + 0.5) / 2 ** n
            weight += 1 / 2 ** n
        return found / weight


def picture_of(pixels):
    """(tall, wide, 3) numbers from 0 to 255 as a QImage."""
    data = np.ascontiguousarray(np.clip(pixels, 0, 255).astype(np.uint8))
    return QImage(data.data, data.shape[1], data.shape[0], 3 * data.shape[1], QImage.Format.Format_RGB888).copy()


def pixels_of(wide, tall, ratio, left, top, cell):
    """Where each pixel is, in tiles."""
    across, down = max(8, round(wide * ratio * FINE)), max(8, round(tall * ratio * FINE))
    x = (np.arange(across, dtype=np.float32) + 0.5) * wide / across
    y = (np.arange(down, dtype=np.float32) + 0.5) * tall / down
    return np.meshgrid((x - left) / cell, (y - top) / cell)


def canvas(pixels, wide, tall, ratio):
    picture = QPixmap(round(wide * ratio), round(tall * ratio))
    picture.setDevicePixelRatio(ratio)
    painter = QPainter(picture)
    painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    painter.drawImage(QRectF(0, 0, wide, tall), picture_of(pixels))
    return picture, painter


# --- The realm ---

def paint_realm(realm, chapter, cell, left, top, wide, tall, ratio):
    """The whole map without its places. left, top: where the first tile is."""
    look, seed = BIOMES[(chapter - 1) % len(BIOMES)], realm.land_seed % (1 << 31)
    luck = random.Random(seed)
    x, y = pixels_of(wide, tall, ratio, left, top, cell)
    noise = Noise(seed, x, y)
    def mask(*kinds): return np.array([[realm.land.get((a, b)) in kinds for a in range(realm.cols)] for b in range(realm.rows)], np.float32)
    bend_x, bend_y = x + (noise.at(1.1, 2) - 0.5) * 0.75, y + (noise.at(1.1, 2) - 0.5) * 0.75
    broad, small, grain = noise.at(5, 2), noise.at(0.9, 3), noise.luck.random(x.shape, np.float32) - 0.5
    ground = mix(rgb(look["grass"][0]), rgb(look["grass"][1]), np.clip(broad * 0.75 + small * 0.5 - 0.1, 0, 1))
    ground += ((small - 0.5) * 26 + grain * 13)[..., None]
    trees, rocks, water = spread(mask(land.FOREST), bend_x, bend_y), spread(mask(land.MOUNTAIN), bend_x, bend_y), spread(mask(land.WATER, land.BRIDGE), bend_x, bend_y)
    ground = mix(ground, ground * 0.7, np.clip(trees * 1.5 - 0.35, 0, 1))
    ground = mix(ground, rgb(look["rock"]) * (0.72 + 0.4 * small[..., None]), np.clip(rocks * 2.4 - 0.7, 0, 0.95))
    ground = mix(ground, rgb(look["sand"]) + (grain * 12)[..., None], np.clip((water - 0.3) * 9, 0, 1))
    deep = mix(rgb(look["water"][0]), rgb(look["water"][1]), np.clip((water - 0.5) * 2.3 + (small - 0.5) * 0.35, 0, 1)) + (np.sin(y * 21 + small * 9) * 3)[..., None]
    ground = mix(ground, deep, np.clip((water - 0.47) * 26, 0, 1))
    ground = mix(ground, rgb("#ffffff"), np.clip(1 - np.abs(water - 0.515) * 60, 0, 1) * 0.6)
    edge = np.maximum(np.abs(x / realm.cols - 0.5), np.abs(y / realm.rows - 0.5)) * 2
    ground *= (1 - 0.3 * np.clip(edge - 0.72, 0, 1) / 0.28)[..., None]
    picture, painter = canvas(ground, wide, tall, ratio)
    painter.translate(left, top)
    painter.scale(cell, cell) # From here on, one unit is one tile
    draw_roads(painter, realm, look, luck)
    around = {(p["x"] + dx, p["y"] + dy) for p in realm.places for dx, dy in ((0, 0), (0, 1))}
    roads = {tile for tile, what in realm.land.items() if what in (land.ROAD, land.BRIDGE)}
    tall_things = []
    for b in range(-1, realm.rows + 1):
        for a in range(-1, realm.cols + 1): # Also a little over the edge, so the map doesn't end there
            what = realm.land.get((min(realm.cols - 1, max(0, a)), min(realm.rows - 1, max(0, b)))) if (a, b) not in realm.land and not (0 <= a < realm.cols and 0 <= b < realm.rows) else realm.land.get((a, b))
            if what == land.FOREST:
                for _ in range(luck.randint(4, 6)): tall_things.append((b + luck.uniform(0.2, 1.02), a + luck.uniform(0.02, 0.98), "tree", luck.uniform(0.42, 0.62)))
            elif what == land.MOUNTAIN:
                tall_things.append((b + luck.uniform(0.8, 1.0), a + luck.uniform(0.35, 0.65), "peak", luck.uniform(1.1, 1.5)))
                tall_things.append((b + luck.uniform(0.95, 1.1), a + luck.uniform(0.0, 1.0), "peak", luck.uniform(0.5, 0.8)))
            elif what is None and (a, b) not in around and (a, b) not in realm.taken and 0 <= a < realm.cols and 0 <= b < realm.rows:
                draw_small_things(painter, a, b, look, luck)
                if luck.random() < 0.13: tall_things.append((b + luck.uniform(0.5, 0.95), a + luck.uniform(0.2, 0.8), "tree", luck.uniform(0.4, 0.6)))
    for bottom, middle, what, size in sorted(tall_things):
        if what == "tree":
            if (math.floor(middle), math.floor(bottom - 0.08)) in roads and luck.random() < 0.9: continue
            draw_tree(painter, middle, bottom, size, look, luck)
        else: draw_peak(painter, middle, bottom, size, look, luck)
    painter.end()
    return picture


def draw_roads(painter, realm, look, luck):
    """Winding lines from tile to tile."""
    roads = sorted(tile for tile, what in realm.land.items() if what in (land.ROAD, land.BRIDGE))
    knots = {tile: QPointF(tile[0] + 0.5 + luck.uniform(-0.13, 0.13), tile[1] + 0.55 + luck.uniform(-0.12, 0.12)) for tile in roads}
    path = QPainterPath()
    for (a, b), knot in knots.items():
        sides = [t for t in ((a + 1, b), (a, b + 1)) if t in knots]
        if (a + 1, b) in knots and (a, b + 1) in knots and (a + 1, b + 1) in knots: sides = sides[luck.randrange(2):][:1] # Not a plaza
        for other in sides:
            path.moveTo(knot)
            path.quadTo((knot + knots[other]) / 2 + QPointF(luck.uniform(-0.09, 0.09), luck.uniform(-0.09, 0.09)), knots[other])
        for dx, dy in land.AROUND: # Up to the doors
            place = realm.taken.get((a + dx, b + dy))
            if place and (not dx or not dy):
                path.moveTo(knot)
                path.lineTo(QPointF(a + dx + 0.5, b + dy + 0.86))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    road = QColor(look["road"])
    for width, color in ((0.36, art.tint(road.darker(165), 0.55)), (0.28, road), (0.13, art.tint(road.lighter(112), 0.75))):
        painter.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(path)
    painter.setPen(Qt.PenStyle.NoPen)
    for (a, b), knot in knots.items(): # Pebbles
        painter.setBrush(art.tint(road.darker(135), 0.6))
        for _ in range(4): painter.drawEllipse(knot + QPointF(luck.uniform(-0.16, 0.16), luck.uniform(-0.12, 0.12)), 0.018, 0.014)
    for tile in roads:
        if realm.land[tile] != land.BRIDGE: continue
        a, b = tile
        upright = (a, b - 1) in knots or (a, b + 1) in knots
        if upright and ((a - 1, b) in knots or (a + 1, b) in knots): upright = realm.land.get((a, b + 1)) == land.BRIDGE or realm.land.get((a, b - 1)) == land.BRIDGE
        painter.save()
        painter.translate(a + 0.5, b + 0.5)
        if upright: painter.rotate(90)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 70))
        painter.drawRect(QRectF(-0.58, -0.2, 1.16, 0.52))
        for i in range(9):
            painter.setBrush(QColor("#a9783f").lighter(92 + luck.randrange(24)))
            painter.drawRect(QRectF(-0.58 + i * 0.13, -0.24, 0.115, 0.48))
        painter.setPen(QPen(QColor("#6b4524"), 0.06))
        for side in (-0.25, 0.25): painter.drawLine(QPointF(-0.6, side), QPointF(0.6, side))
        painter.restore()


def draw_tree(painter, x, bottom, size, look, luck):
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(10, 20, 20, 75))
    painter.drawEllipse(QPointF(x + size * 0.14, bottom), size * 0.4, size * 0.15)
    painter.setBrush(QColor("#5e4027"))
    painter.drawRect(QRectF(x - size * 0.05, bottom - size * 0.3, size * 0.1, size * 0.3))
    if luck.random() < 0.42: # A fir
        color = QColor(look["needles"]).lighter(92 + luck.randrange(26))
        for i in range(3):
            y, half = bottom - size * (0.16 + 0.27 * i), size * (0.36 - 0.085 * i)
            painter.setBrush(color.lighter(100 + 14 * i))
            painter.drawPolygon(art.shape((x - half, y), (x, y - size * 0.46), (x + half, y)))
            painter.setBrush(QColor(0, 0, 0, 38))
            painter.drawPolygon(art.shape((x + half * 0.1, y), (x, y - size * 0.46), (x + half, y)))
        return
    color = QColor(luck.choice(look["leaves"])).lighter(94 + luck.randrange(16))
    crown = bottom - size * 0.55
    for dx, dy, r, light in ((0, 0.1, 0.36, 78), (-0.17, 0.02, 0.26, 100), (0.17, 0.04, 0.24, 90), (0, -0.14, 0.27, 108), (-0.09, -0.16, 0.14, 128)):
        painter.setBrush(color.lighter(light) if light >= 100 else color.darker(10000 // light))
        painter.drawEllipse(QPointF(x + dx * size, crown + dy * size), r * size, r * size * 0.92)


def draw_peak(painter, x, bottom, size, look, luck):
    """A mountain with its bright side on the left."""
    rock, half, high = QColor(look["rock"]).lighter(92 + luck.randrange(18)), size * 0.56, size * luck.uniform(0.85, 1.1)
    tip = QPointF(x + luck.uniform(-0.06, 0.06) * size, bottom - high)
    ridge = [QPointF(tip.x() + luck.uniform(-0.05, 0.09) * size, bottom - high * (1 - part)) for part in (0.3, 0.6)] + [QPointF(x + 0.05 * size, bottom + 0.03 * size)]
    left = [QPointF(tip.x() - half * part + luck.uniform(-0.04, 0.04) * size, bottom - high * (1 - part) + luck.uniform(-0.03, 0.03) * size) for part in (0.35, 0.7)] + [QPointF(x - half, bottom)]
    right = [QPointF(tip.x() + half * part + luck.uniform(-0.04, 0.04) * size, bottom - high * (1 - part) + luck.uniform(-0.03, 0.03) * size) for part in (0.35, 0.7)] + [QPointF(x + half, bottom)]
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(10, 12, 24, 70))
    painter.drawEllipse(QPointF(x + size * 0.12, bottom), half * 1.05, size * 0.12)
    for side, color in ((left, rock.lighter(122)), (right, rock.darker(138))):
        shade = QLinearGradient(tip, QPointF(x, bottom))
        shade.setColorAt(0, color)
        shade.setColorAt(1, color.darker(122))
        painter.setBrush(shade)
        painter.drawPolygon(QPolygonF([tip, *side, *reversed(ridge)]))
    if size > 0.7: # Snow, or whatever lies up there
        snow = QColor(look["peak"])
        for side, color in ((left, snow), (right, snow.darker(122))):
            edge = tip + (side[0] - tip) * 0.95
            middle = tip + (ridge[0] - tip) * 0.8
            painter.setBrush(color)
            painter.drawPolygon(QPolygonF([tip, edge, tip + (edge - tip) * 0.55 + (middle - tip) * 0.45, (edge + middle) / 2 + QPointF(0, 0.05 * size), middle]))
    painter.setPen(QPen(art.tint(rock.darker(170), 0.5), 0.014))
    painter.drawLine(left[1], left[1] + QPointF(0.13 * size, 0.1 * size))


def draw_small_things(painter, a, b, look, luck):
    painter.setPen(Qt.PenStyle.NoPen)
    blade = QColor(look["grass"][1]).darker(118)
    for _ in range(luck.randint(1, 4)): # Grass
        x, y = a + luck.random(), b + luck.random()
        painter.setPen(QPen(art.tint(blade, 0.8), 0.02, cap=Qt.PenCapStyle.RoundCap))
        for lean in (-0.04, 0, 0.04): painter.drawLine(QPointF(x, y), QPointF(x + lean, y - 0.08))
    painter.setPen(Qt.PenStyle.NoPen)
    if luck.random() < 0.3:
        color = QColor(luck.choice(look["flowers"]))
        for _ in range(luck.randint(3, 6)):
            painter.setBrush(color)
            painter.drawEllipse(QPointF(a + luck.uniform(0.15, 0.85), b + luck.uniform(0.15, 0.85)), 0.026, 0.026)
    if luck.random() < 0.16:
        x, y, size = a + luck.uniform(0.2, 0.8), b + luck.uniform(0.3, 0.8), luck.uniform(0.06, 0.13)
        painter.setBrush(QColor(0, 0, 0, 60))
        painter.drawEllipse(QPointF(x + size * 0.3, y + size * 0.5), size * 1.1, size * 0.5)
        painter.setBrush(QColor(look["rock"]))
        painter.drawPolygon(art.shape((x - size, y + size * 0.5), (x - size * 0.6, y - size * 0.4), (x + size * 0.2, y - size * 0.7), (x + size, y + size * 0.5)))


def draw_glints(painter, realm, clock, middle_of, cell):
    """Light on the water, the only part of the land that moves."""
    for number, (tile, what) in enumerate(realm.land.items()):
        if what != land.WATER: continue
        part = (clock * 0.22 + number * 0.37) % 1
        luck = random.Random(number * 31 + int(clock * 0.22 + number * 0.37))
        at = middle_of(*tile) + QPointF(luck.uniform(-0.3, 0.3) * cell, luck.uniform(-0.3, 0.3) * cell)
        painter.setPen(QPen(QColor(255, 255, 255, round(110 * math.sin(math.pi * part))), max(1.0, cell * 0.022), cap=Qt.PenCapStyle.RoundCap))
        painter.drawLine(at - QPointF(cell * 0.09, 0), at + QPointF(cell * 0.09, 0))


# --- Dungeons ---

def stones(x, y, wide, tall, seed, gap=0.03):
    """Stones in rows that don't line up: (how dark each one is, where the gaps are)."""
    row = np.floor(y / tall)
    shift = np.modf(np.sin(row * 12.99 + seed % 97) * 43758.5)[0]
    column = np.floor(x / wide + shift)
    tone = np.abs(np.modf(np.sin(row * 78.2 + column * 37.7 + seed % 89) * 43758.5)[0])
    across, down = (x / wide + shift - column) * wide, y - row * tall
    return tone, (np.minimum(across, wide - across) < gap / 2) | (np.minimum(down, tall - down) < gap / 2)


def paint_dungeon(dungeon, cell, ratio, seed):
    """Floors, walls and what stands around, in full light."""
    theme, seed = dungeon.theme, seed % (1 << 31)
    floor, other, front, above, _ = (rgb(c) for c in INSIDES[theme])
    wide, tall, luck = dungeon.cols * cell, dungeon.rows * cell, random.Random(seed)
    x, y = pixels_of(wide, tall, ratio, 0, 0, cell)
    noise = Noise(seed, x, y)
    free = np.array([[c == "." for c in row] for row in dungeon.grid], np.float32)
    rough = theme in ("cave", "mine", "ember", "dump")
    small, broad, grain = noise.at(0.7, 3), noise.at(3, 2), noise.luck.random(x.shape, np.float32) - 0.5
    if rough: bx, by = x + (noise.at(0.8, 2) - 0.5) * 0.6, y + (noise.at(0.8, 2) - 0.5) * 0.6
    else: bx, by = x, y
    inside = spread(free, bx, by, rough) > 0.42
    face = (spread(free, bx, by + 0.46, rough) > 0.42) & ~inside
    # The floor
    ground = mix(floor, other, np.clip(small * 0.7 + broad * 0.6 - 0.15, 0, 1))
    if not rough:
        size = {"halls": (0.83, 0.55), "crypt": (1.27, 0.71), "temple": (0.67, 0.67), "inn": (1.9, 0.25)}[theme]
        tone, gaps = stones(x + 0.21, y + 0.13, *size, seed)
        ground *= (0.87 + 0.24 * tone)[..., None]
        ground[gaps] *= 0.68
    ground += ((small - 0.5) * 20 + grain * 9)[..., None]
    if theme == "temple": ground = mix(ground, rgb("#5f8a45"), np.clip((broad + small * 0.5 - 0.86) * 5, 0, 0.75))
    if theme == "ember":
        veins = np.abs(noise.at(1.7, 2) - 0.5)
        ground = mix(ground, rgb("#ff7a1f"), np.clip(1 - veins * 34, 0, 1))
        ground = mix(ground, rgb("#ffe08a"), np.clip(1 - veins * 95, 0, 1))
    if theme == "cave": ground = mix(ground, rgb("#3f6f86"), np.clip((noise.at(2.2, 2) - 0.68) * 16, 0, 0.7)) # Puddles
    # The walls: their front where one looks at it, and their top
    wall = np.broadcast_to(front, ground.shape) * (0.8 + 0.4 * small)[..., None]
    if not rough:
        tone, gaps = stones(x, y, 0.36, 0.153, seed + 5, 0.022)
        wall = np.broadcast_to(front, ground.shape) * (0.86 + 0.3 * tone)[..., None]
        wall[gaps] *= 0.66
    elif theme == "mine": wall = wall * (0.86 + 0.14 * np.sin(y * 34 + small * 8))[..., None]
    close = spread(free, x, y)
    for dx, dy in ((0.6, 0), (-0.6, 0), (0, 0.6), (0, -0.6)): close = np.maximum(close, spread(free, x + dx, y + dy))
    top = above * (0.35 + 0.9 * np.clip(close, 0, 1) + 0.3 * (small - 0.5))[..., None]
    rim = (spread(free, bx, by + 0.52, rough) > 0.42) & ~face & ~inside
    ground *= np.where(spread(free, bx, by - 0.2, rough) > 0.42, 1.0, 0.68)[..., None] # The shadow of the wall behind it
    pixels = np.where(inside[..., None], ground, np.where(face[..., None], wall, np.where(rim[..., None], front * 1.35, top)))
    picture, painter = canvas(pixels, wide, tall, ratio)
    painter.scale(cell, cell)
    busy = {(t["x"], t["y"]) for t in dungeon.things} | {tuple(dungeon.start)} | {(l[0], l[1]) for l in dungeon.lights}
    for b in range(dungeon.rows):
        for a in range(dungeon.cols):
            if dungeon.grid[b][a] != ".": continue
            behind = b > 0 and dungeon.grid[b - 1][a] == "#"
            if behind and luck.random() < 0.3: draw_on_wall(painter, a, b, theme, luck)
            if theme != "inn" and dungeon.key != land.LAST and (a, b) not in busy and luck.random() < 0.2: draw_litter(painter, a + luck.uniform(0.25, 0.75), b + luck.uniform(0.35, 0.75), theme, luck)
    for a, b, reach in dungeon.lights:
        if (a, b) != tuple(dungeon.start) and not any((t["x"], t["y"]) == (a, b) and t["kind"] == "camp" for t in dungeon.things): draw_lamp(painter, a, b, theme)
    painter.end()
    return picture


def draw_on_wall(painter, a, b, theme, luck):
    """Something on the wall behind tile a, b."""
    painter.setPen(Qt.PenStyle.NoPen)
    if theme == "mine":
        painter.setBrush(QColor("#4a3320"))
        for x in (0.06, 0.84): painter.drawRect(QRectF(a + x, b - 0.48, 0.1, 0.52))
        painter.drawRect(QRectF(a, b - 0.5, 1, 0.1))
    elif theme == "temple":
        for _ in range(4):
            x = a + luck.random()
            painter.setPen(QPen(QColor("#4f7d3c").lighter(90 + luck.randrange(40)), 0.035, cap=Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(x, b - 0.5), QPointF(x + luck.uniform(-0.05, 0.05), b - luck.uniform(0.05, 0.25)))
    elif theme == "crypt":
        painter.setBrush(QColor("#20223a"))
        painter.drawRoundedRect(QRectF(a + 0.28, b - 0.4, 0.44, 0.36), 0.18, 0.18)
        painter.setBrush(QColor("#d8d9cf"))
        painter.drawEllipse(QPointF(a + 0.5, b - 0.18), 0.1, 0.09)
        painter.setBrush(QColor("#20223a"))
        for x in (-0.04, 0.04): painter.drawEllipse(QPointF(a + 0.5 + x, b - 0.19), 0.022, 0.026)
    elif theme == "halls":
        painter.setBrush(QColor(luck.choice(["#8d3646", "#3c5a94", "#7a5a9a"])))
        painter.drawPolygon(art.shape((a + 0.34, b - 0.46), (a + 0.66, b - 0.46), (a + 0.66, b - 0.12), (a + 0.5, b - 0.03), (a + 0.34, b - 0.12)))
        painter.setBrush(art.GOLD)
        painter.drawEllipse(QPointF(a + 0.5, b - 0.27), 0.06, 0.06)
    elif theme == "inn": # A picture of somebody's holiday
        painter.setBrush(QColor("#5b3a20"))
        painter.drawRect(QRectF(a + 0.28, b - 0.44, 0.44, 0.32))
        painter.setBrush(QColor(luck.choice(["#7fb7d6", "#d6a35f", "#8fbf7a"])))
        painter.drawRect(QRectF(a + 0.32, b - 0.4, 0.36, 0.24))
        painter.setBrush(QColor("#4f7d4a"))
        painter.drawPolygon(art.shape((a + 0.32, b - 0.16), (a + 0.44, b - 0.3), (a + 0.54, b - 0.21), (a + 0.6, b - 0.27), (a + 0.68, b - 0.16)))
    else: # Stones that hang down
        painter.setBrush(QColor(INSIDES[theme][2]).lighter(125))
        x = a + luck.uniform(0.2, 0.7)
        painter.drawPolygon(art.shape((x, b - 0.47), (x + 0.14, b - 0.47), (x + 0.07, b - luck.uniform(0.05, 0.25))))


def draw_litter(painter, x, y, theme, luck):
    painter.save()
    painter.translate(x, y)
    painter.scale(1.5, 1.5)
    x = y = 0
    painter.setPen(Qt.PenStyle.NoPen)
    what = luck.choice({"halls": ["crack", "bones", "stones"], "cave": ["stones", "mushroom", "bones"], "crypt": ["bones", "bones", "crack", "candle"], "mine": ["stones", "crate", "stones"], "temple": ["grass", "crack", "stones"],
                        "ember": ["stones", "bones"], "dump": ["paper", "paper", "crate", "stones"]}[theme])
    if what == "crack":
        painter.setPen(QPen(QColor(0, 0, 0, 90), 0.025))
        painter.drawPolyline(art.shape((x - 0.15, y - 0.1), (x, y), (x + 0.05, y + 0.12), (x + 0.2, y + 0.15)))
    elif what == "bones":
        painter.setPen(QPen(QColor("#d9d6c4"), 0.035, cap=Qt.PenCapStyle.RoundCap))
        for _ in range(2):
            angle = luck.uniform(0, 3.14)
            painter.drawLine(QPointF(x - 0.1 * math.cos(angle), y - 0.06 * math.sin(angle)), QPointF(x + 0.1 * math.cos(angle), y + 0.06 * math.sin(angle)))
    elif what == "stones":
        for _ in range(3):
            size, at = luck.uniform(0.025, 0.065), QPointF(x + luck.uniform(-0.16, 0.16), y + luck.uniform(-0.1, 0.1))
            painter.setBrush(QColor(0, 0, 0, 80))
            painter.drawEllipse(at + QPointF(0.015, 0.02), size * 1.1, size * 0.8)
            painter.setBrush(QColor(INSIDES[theme][2]).lighter(118))
            painter.drawEllipse(at, size, size * 0.75)
    elif what == "mushroom":
        for _ in range(3):
            at, size = QPointF(x + luck.uniform(-0.14, 0.14), y + luck.uniform(-0.06, 0.06)), luck.uniform(0.04, 0.07)
            painter.setBrush(QColor("#e8e0d0"))
            painter.drawRect(QRectF(at.x() - 0.012, at.y(), 0.024, 0.07))
            painter.setBrush(QColor("#58b7d6"))
            painter.drawChord(QRectF(at.x() - size, at.y() - size * 0.8, size * 2, size * 1.7), 0, 180 * 16)
    elif what == "candle":
        painter.setBrush(QColor("#e9e2cc"))
        painter.drawRect(QRectF(x - 0.02, y - 0.1, 0.04, 0.1))
    elif what == "crate":
        painter.setPen(QPen(QColor("#4a3320"), 0.02))
        painter.setBrush(QColor("#8d6539"))
        painter.drawRect(QRectF(x - 0.13, y - 0.15, 0.26, 0.24))
        painter.drawLine(QPointF(x - 0.13, y - 0.15), QPointF(x + 0.13, y + 0.09))
    elif what == "grass":
        painter.setPen(QPen(QColor("#5f9a45"), 0.028, cap=Qt.PenCapStyle.RoundCap))
        for lean in (-0.07, -0.02, 0.03, 0.08): painter.drawLine(QPointF(x + lean * 0.4, y), QPointF(x + lean, y - luck.uniform(0.07, 0.14)))
    elif what == "paper":
        painter.save()
        painter.translate(x, y)
        painter.rotate(luck.uniform(0, 180))
        painter.setBrush(QColor("#e8e6dc").darker(100 + luck.randrange(30)))
        painter.drawRect(QRectF(-0.08, -0.1, 0.16, 0.2))
        painter.restore()
    painter.restore()


def draw_lamp(painter, a, b, theme):
    """What a dungeon's own light comes from. It stands in the corner of its tile, so somebody can stand there too."""
    x, y = a + 0.16, b + 0.2
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(0, 0, 0, 90))
    painter.drawEllipse(QPointF(x, y + 0.06), 0.16, 0.06)
    if theme == "cave":
        for dx, size in ((-0.07, 0.09), (0.07, 0.12), (0.0, 0.07)):
            painter.setBrush(QColor("#d8f6ff"))
            painter.drawRect(QRectF(x + dx - 0.015, y - 0.05, 0.03, 0.1))
            painter.setBrush(QColor("#57d5ff"))
            painter.drawChord(QRectF(x + dx - size, y - 0.05 - size * 0.8, size * 2, size * 1.7), 0, 180 * 16)
        return
    painter.setPen(QPen(QColor("#1d1a26"), 0.02))
    painter.setBrush(QColor("#5a5566") if theme != "dump" else QColor("#7a6a4a"))
    painter.drawPolygon(art.shape((x - 0.13, y - 0.08), (x + 0.13, y - 0.08), (x + 0.07, y + 0.07), (x - 0.07, y + 0.07)))


def draw_flames(painter, dungeon, clock, middle_of, cell, visible):
    """The moving part of the lights, and their glow on the floor."""
    color = INSIDES[dungeon.theme][4]
    camps = {(t["x"], t["y"]) for t in dungeon.things if t["kind"] == "camp"}
    for a, b, reach in dungeon.lights:
        if (a, b) not in visible: continue
        at, start = middle_of(a, b), (a, b) == tuple(dungeon.start)
        art.glow(painter, at.x(), at.y(), cell * reach * 0.9, "#bfe3ff" if start else "#ff9a3d" if (a, b) in camps else color, (0.3 if start else 0.24) + 0.02 * math.sin(clock * 7 + a))
        if start or (a, b) in camps or dungeon.theme == "cave": continue
        base = at + QPointF(-0.34 * cell, -0.36 * cell)
        painter.setPen(Qt.PenStyle.NoPen)
        for size, tone in ((0.15, QColor(color)), (0.09, QColor("#fff3c4"))):
            high = size * (1.7 + 0.35 * math.sin(clock * 11 + b + size * 40))
            flame = QPainterPath(base + QPointF(0, -high * cell))
            flame.quadTo(base + QPointF(size * cell, -size * 0.6 * cell), base + QPointF(0, 0.02 * cell))
            flame.quadTo(base + QPointF(-size * cell, -size * 0.6 * cell), base + QPointF(0, -high * cell))
            painter.fillPath(flame, tone)


# --- Darkness ---

def darkness(dungeon, party):
    """What lies over each tile, as (rows, cols, 4) numbers: blue, green, red and how dense it is. The colors are multiplied with that already."""
    found = np.zeros((dungeon.rows, dungeon.cols, 4), np.float32)
    lights = [(a, b, reach) for a, b, reach in dungeon.lights] + [(m.x, m.y, land.light_of(m)) for m in party if land.light_of(m)]
    eyes = [(m.x, m.y, m.eyes) for m in party if m.is_up and m.eyes]
    for y in range(dungeon.rows):
        for x in range(dungeon.cols):
            tile = x, y
            if tile not in dungeon.seen: dense, color = 1.0, (5, 4, 9)
            elif tile not in dungeon.sight: dense, color = 0.8, (9, 9, 20) # Remembered
            elif tile in dungeon.bright:
                part = min((math.hypot(a - x, b - y) / (reach + 0.5) for a, b, reach in lights), default=1)
                dense, color = 0.04 + 0.46 * min(1.0, part) ** 2, (30, 15, 8)
            elif any(math.hypot(a - x, b - y) <= reach + 0.5 for a, b, reach in eyes): dense, color = 0.5, (16, 30, 62) # Without colors, as eyes see in the dark
            else: dense, color = 0.62, (12, 11, 22) # Only felt
            found[y, x] = color[2] * dense, color[1] * dense, color[0] * dense, 255 * dense
    return found


def dark_picture(found, each=7):
    """A soft picture of darkness(), a few pixels for each tile."""
    rows, cols = found.shape[:2]
    x, y = np.meshgrid((np.arange(cols * each, dtype=np.float32) + 0.5) / each, (np.arange(rows * each, dtype=np.float32) + 0.5) / each)
    pixels = np.ascontiguousarray(np.clip(np.stack([spread(found[..., i], x, y) for i in range(4)], -1), 0, 255).astype(np.uint8))
    return QImage(pixels.data, cols * each, rows * each, 4 * cols * each, QImage.Format.Format_ARGB32_Premultiplied).copy()
