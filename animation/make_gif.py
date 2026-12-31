# Draws docs/route_demo.gif from example_routes.json
#   python3 make_gif.py
import json
import os

import matplotlib
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")
WIDTH, ROW, HEAD, FOOT, FPS = 960, 142, 44, 34, 8
SLOW = 1.8                              # played slower than real time, so single packets can be followed
SCALE = 2                               # drawn twice as large and then reduced, so the lines look smooth
WHITE, INK, GREY, ROAD, PALE = "#ffffff", "#1f2a33", "#7a8894", "#33424e", "#e6eaee"
TRUCK, CAR, ARRIVED, LOST = "#f2a600", "#96a2ac", "#00907a", "#c8372d"
ROWS = (("AODV", "AODV", "fewest hops", "#257de0"),
        ("AOMDV", "AOMDV", "fewest hops, with backup paths", "#e0561a"),
        ("SNR-avg", "AODV-SNR (average)", "strong links only", "#6a4ce2"))
LANE_Y = {1.8: 0.80, 5.4: 0.50, 9.0: 0.20}      # lane position (m) -> height on the drawn road


def font(size, bold=False):
    return ImageFont.truetype(os.path.join(FONTS, "DejaVuSans%s.ttf" % ("-Bold" if bold else "")), size * SCALE)


SMALL, NORMAL, BOLD, SMALL_BOLD, TINY = font(11), font(13), font(15, True), font(11, True), font(9, True)


class Canvas:
    def __init__(self, height):
        self.image = Image.new("RGB", (WIDTH * SCALE, height * SCALE), WHITE)
        self.draw = ImageDraw.Draw(self.image)

    def box(self, x0, y0, x1, y1, color, radius=0):
        self.draw.rounded_rectangle([v * SCALE for v in (x0, y0, x1, y1)], radius * SCALE, fill=color)

    def line(self, a, b, color, width):
        self.draw.line([a[0] * SCALE, a[1] * SCALE, b[0] * SCALE, b[1] * SCALE], fill=color, width=round(width * SCALE))

    def text(self, x, y, text, font_, color=INK, anchor="lm"):
        self.draw.text((x * SCALE, y * SCALE), text, font=font_, fill=color, anchor=anchor)

    def finish(self):
        return self.image.resize((WIDTH, self.image.height // SCALE), Image.LANCZOS)


def draw_frame(example, time):
    cars, trucks, flow = example["cars"], example["trucks"], example["flow"]
    zero = min(x + v * time for x, _, v in cars)
    c = Canvas(HEAD + ROW * len(ROWS) + FOOT)
    c.text(20, 23, "The same 34 cars and 5 trucks, three ways to choose a route", BOLD)
    c.text(WIDTH - 20, 23, "second %.1f" % time, NORMAL, GREY, "rm")

    for i, (key, name, rule, color) in enumerate(ROWS):
        top = HEAD + i * ROW
        road_top, road_height = top + 26, 72
        packets = example["packets"][key]
        so_far = [p for p in packets if p["sent"] <= time]
        lost = bool(so_far) and not so_far[-1]["route"]
        arrived = sum(bool(p["route"]) for p in so_far)
        route = next((p["route"] for p in reversed(so_far) if p["route"]), [])

        def place(vehicle):
            x, y, v = vehicle
            return 28 + (x + v * time - zero) / 1650 * (WIDTH - 56), road_top + road_height * LANE_Y[y]

        c.text(20, top + 13, name, BOLD, color)
        c.text(20 + BOLD.getlength(name) / SCALE + 10, top + 14, rule, SMALL, GREY)
        c.text(WIDTH - 20, top + 13, "%d of %d packets arrived" % (arrived, len(so_far)), BOLD, ARRIVED if arrived > 0.9 * len(so_far) else LOST, "rm")
        c.box(0, road_top, WIDTH, road_top + road_height, ROAD)
        for y in (0.35, 0.65):
            for x in range(int(-(time * 60) % 40) - 40, WIDTH, 40):
                c.line((x, road_top + road_height * y), (x + 18, road_top + road_height * y), "#6b7a86", 1)
        for a, b in zip(route, route[1:]):
            c.line(place(cars[a]), place(cars[b]), "#71808c" if lost else WHITE, 2.4)
        for truck in trucks:
            x, y = place(truck)
            if -20 < x < WIDTH + 20:
                c.box(x - 13, y - 6, x + 13, y + 6, TRUCK, 2)
                c.text(x, y, "T", TINY, INK, "mm")
        for j, car in enumerate(cars):
            x, y = place(car)
            if j in flow:
                c.box(x - 10, y - 8, x + 10, y + 8, WHITE, 3)
                c.text(x, y, "S" if j == flow[0] else "D", SMALL_BOLD, INK, "mm")
            else:
                c.box(x - 8, y - 4.5, x + 8, y + 4.5, color if j in route and not lost else CAR, 3)
        if lost:
            c.box(WIDTH / 2 - 58, road_top + road_height / 2 - 12, WIDTH / 2 + 58, road_top + road_height / 2 + 12, LOST, 5)
            c.text(WIDTH / 2, road_top + road_height / 2, "packet lost", BOLD, WHITE, "mm")
        cell = (WIDTH - 40) / len(packets)
        for j in range(len(packets)):
            shown = j < len(so_far)
            c.box(20 + j * cell, road_top + road_height + 8, 20 + (j + 1) * cell - 1.5, road_top + road_height + 20,
                  (ARRIVED if packets[j]["route"] else LOST) if shown else PALE)

    x, y = 20, HEAD + ROW * len(ROWS) + 14
    c.text(x, y, "S sender   D receiver", SMALL)
    x += SMALL.getlength("S sender   D receiver") / SCALE + 24
    for color, label in ((TRUCK, "truck"), (ARRIVED, "packet arrived"), (LOST, "packet lost")):
        c.box(x, y - 5, x + 16, y + 5, color, 2)
        c.text(x + 23, y, label, SMALL)
        x += 23 + SMALL.getlength(label) / SCALE + 24
    c.text(WIDTH - 20, y, "real packets from one NS-2 simulation, medium fading", SMALL, GREY, "rm")
    return c.finish()


def make_palette():
    # A GIF has only 256 colors. Fixed colors and their mixes with the backgrounds keep every protocol recognizable
    def rgb(color):
        return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))

    colors = []
    for color in [WHITE, INK, GREY, ROAD, PALE, TRUCK, CAR, ARRIVED, LOST, "#71808c", "#6b7a86"] + [r[3] for r in ROWS]:
        for background in (WHITE, ROAD, LOST):
            for share in (1, 0.8, 0.6, 0.4, 0.2):
                mix = tuple(round(share * a + (1 - share) * b) for a, b in zip(rgb(color), rgb(background)))
                if mix not in colors:
                    colors.append(mix)
    image = Image.new("P", (1, 1))
    image.putpalette([v for color in colors[:256] for v in color])
    return image


if __name__ == "__main__":
    example = json.load(open(os.path.join(HERE, "example_routes.json")))
    count = round((example["end"] - example["start"]) * FPS)
    frames = [draw_frame(example, example["start"] + i / FPS) for i in range(1, count + 1)]
    palette = make_palette()
    frames = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    times = [round(SLOW * 1000 / FPS)] * (len(frames) - 1) + [3000]
    name = os.path.join(HERE, "..", "docs", "route_demo.gif")
    frames[0].save(name, save_all=True, append_images=frames[1:], duration=times, loop=0, optimize=False)
    print("Saved: docs/route_demo.gif, %d frames, %.1f MB" % (len(frames), os.path.getsize(name) / 1e6))
