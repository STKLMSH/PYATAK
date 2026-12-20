import io
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from .game import Game, Mark, WORD_LENGTH
from .words import DATA

INK, TEXT = "#101925", "#F5F7FF"
EMPTY, KEY_DEFAULT, KEY_MISS, KEY_MUTED = "#223149", "#455571", "#1D2839", "#93A3BA"
COLORS = {Mark.HIT: "#5FE0AC", Mark.NEAR: "#FFCF66", Mark.MISS: "#394559"}
KEYS = ("абвгдежз", "ийклмноп", "рстуфхцч", "шщъыьэюя")
FONT = "DejaVuSans-Bold.ttf"

WIDTH, PADDING = 1080, 24
TILE_HEIGHT, TILE_GAP = 144, 12
KEY_HEIGHT, KEY_GAP = 98, 10
SECTION_GAP = 32


@lru_cache(maxsize=8)
def get_font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(DATA / FONT), size)


def render(game: Game) -> io.BytesIO:
    inner = WIDTH - 2 * PADDING
    tile_width = (inner + TILE_GAP) // WORD_LENGTH - TILE_GAP
    key_width = (inner + KEY_GAP) // max(map(len, KEYS)) - KEY_GAP
    grid_height = game.max_attempts * (TILE_HEIGHT + TILE_GAP) - TILE_GAP
    keyboard_y = PADDING + grid_height + SECTION_GAP
    height = keyboard_y + len(KEYS) * (KEY_HEIGHT + KEY_GAP) - KEY_GAP + PADDING
    image = Image.new("RGB", (WIDTH, height), INK)
    draw = ImageDraw.Draw(image)

    def cell(x, y, w, h, letter, mark, keyboard=False):
        fill = COLORS.get(mark, KEY_DEFAULT if keyboard else EMPTY)
        color = INK if mark in (Mark.HIT, Mark.NEAR) else TEXT
        if keyboard and mark == Mark.MISS:
            fill, color = KEY_MISS, KEY_MUTED
        draw.rounded_rectangle((x, y, x + w - 1, y + h - 1), 12 if keyboard else 18, fill)
        if letter:
            font = get_font(62 if keyboard else 100)
            draw.text((x + w // 2, y + h // 2), letter.upper(), font=font,
                      fill=color, anchor="mm")

    left = (WIDTH - WORD_LENGTH * (tile_width + TILE_GAP) + TILE_GAP) // 2
    for row in range(game.max_attempts):
        attempt = game.attempts[row] if row < len(game.attempts) else None
        for col in range(WORD_LENGTH):
            x = left + col * (tile_width + TILE_GAP)
            y = PADDING + row * (TILE_HEIGHT + TILE_GAP)
            cell(x, y, tile_width, TILE_HEIGHT, attempt.word[col] if attempt else "",
                 attempt.marks[col] if attempt else None)

    marks = game.keyboard()
    for row, keys in enumerate(KEYS):
        left = (WIDTH - len(keys) * (key_width + KEY_GAP) + KEY_GAP) // 2
        for col, letter in enumerate(keys):
            cell(left + col * (key_width + KEY_GAP), keyboard_y + row * (KEY_HEIGHT + KEY_GAP),
                 key_width, KEY_HEIGHT, letter, marks.get(letter), keyboard=True)

    buffer = io.BytesIO()
    image.save(buffer, "PNG", compress_level=1)
    buffer.seek(0)
    return buffer
