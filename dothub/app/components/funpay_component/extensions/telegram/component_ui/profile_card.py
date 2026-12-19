from __future__ import annotations

import io
import math
from typing import TYPE_CHECKING
from pathlib import Path

from PIL import Image, ImageOps, ImageDraw, ImageFont, ImageFilter


if TYPE_CHECKING:
    from funpaybotengine.types.pages import ProfilePage


FONTS_DIR = Path(__file__).parent / 'fonts'


def render_profile_card(profile: ProfilePage, avatar: bytes | None = None) -> bytes:
    """
    Draws the FunPay account card: avatar, username, ID, rating, balance and open orders.

    CPU-bound (~200 ms), so call it with ``asyncio.to_thread`` from async code.

    :param profile: profile page of the account.
    :param avatar: avatar image (any format Pillow can open). If it is ``None`` or broken,
        the first letter of the username is drawn instead.

    :return: PNG image.
    """
    scale = 2  # everything is drawn 2x bigger and then scaled down: smooth edges
    width, height = 1000, 420
    card_top, card_bottom = 28, 392

    bg_top, bg_bottom = (20, 22, 36), (11, 12, 20)
    card, tile, line = (27, 30, 48), (35, 39, 62), (52, 57, 88)
    text, muted, ghost = (238, 241, 255), (140, 148, 182), (33, 37, 60)
    accent, accent_2 = (124, 108, 255), (86, 196, 255)
    gold, green = (255, 196, 66), (74, 222, 128)

    def px(value: float) -> int:
        return round(value * scale)

    def box(x0: float, y0: float, x1: float, y1: float) -> tuple[int, int, int, int]:
        return px(x0), px(y0), px(x1), px(y1)

    def font(bold: bool, size: int) -> ImageFont.FreeTypeFont:
        name = 'NotoSans-Bold.ttf' if bold else 'NotoSans-Regular.ttf'
        return ImageFont.truetype(FONTS_DIR / name, px(size))

    def text_width(value: str, f: ImageFont.FreeTypeFont) -> float:
        return draw.textlength(value, font=f) / scale

    def gradient(size: tuple[int, int]) -> Image.Image:
        """Diagonal gradient from ``accent`` to ``accent_2``."""
        small = Image.new('RGB', (64, 64))
        for y in range(64):
            for x in range(64):
                t = (x + y) / 126
                small.putpixel(
                    (x, y),
                    tuple(round(a + (b - a) * t) for a, b in zip(accent, accent_2)),
                )
        return small.resize(size, Image.BILINEAR)

    def star(cx: float, cy: float, r: float, fill: tuple[int, int, int]) -> None:
        points = []
        for i in range(10):
            radius = r if i % 2 == 0 else r * 0.42
            angle = -math.pi / 2 + i * math.pi / 5
            points.append((px(cx + radius * math.cos(angle)), px(cy + radius * math.sin(angle))))
        draw.polygon(points, fill=fill)

    # ---------- background ----------
    image = Image.new('RGB', (px(width), px(height)))
    draw = ImageDraw.Draw(image)
    for y in range(image.height):
        t = y / (image.height - 1)
        color = tuple(round(a + (b - a) * t) for a, b in zip(bg_top, bg_bottom))
        draw.line([(0, y), (image.width, y)], fill=color)

    glow = Image.new('RGBA', image.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse(box(-60, -80, 420, 330), fill=(*accent, 70))
    glow = glow.filter(ImageFilter.GaussianBlur(px(70)))
    image.paste(glow, (0, 0), glow)

    shadow = Image.new('RGBA', image.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        box(32, card_top + 12, 968, card_bottom + 6),
        px(28),
        fill=(0, 0, 0, 150),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(px(18)))
    image.paste(shadow, (0, 0), shadow)

    # ---------- card ----------
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(
        box(30, card_top, 970, card_bottom),
        px(28),
        fill=card,
        outline=line,
        width=px(1.5),
    )

    # accent strip: the top 6px of the card itself, so it follows the rounded corners
    strip = gradient((px(940), px(6)))
    mask = Image.new('L', strip.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, strip.width - 1, px(card_bottom - card_top)),
        px(28),
        fill=255,
    )
    image.paste(strip, (px(30), px(card_top)), mask)

    # ghost watermark in the empty middle of the header
    draw.text((px(540), px(64)), '.hub', font=font(True, 100), fill=ghost)
    draw.text((px(552), px(188)), 'FunPay integration', font=font(False, 14), fill=(70, 76, 110))

    # ---------- header ----------
    av_x, av_y, av_r = 74, 78, 56
    ring = gradient((px(av_r * 2 + 12), px(av_r * 2 + 12)))
    ring_mask = Image.new('L', ring.size, 0)
    ImageDraw.Draw(ring_mask).ellipse((0, 0, ring.width - 1, ring.height - 1), fill=255)
    image.paste(ring, (px(av_x - 6), px(av_y - 6)), ring_mask)
    draw.ellipse(box(av_x, av_y, av_x + av_r * 2, av_y + av_r * 2), fill=(44, 48, 78))

    photo = None
    if avatar is not None:
        try:
            photo = Image.open(io.BytesIO(avatar)).convert('RGB')
        except OSError:
            pass  # broken image: draw the letter instead

    if photo is not None:
        # square crop a bit above the center (faces are usually there), then a circle
        size = px(av_r * 2)
        photo = ImageOps.fit(photo, (size, size), Image.LANCZOS, centering=(0.5, 0.35))
        circle = Image.new('L', (size, size), 0)
        ImageDraw.Draw(circle).ellipse((0, 0, size - 1, size - 1), fill=255)
        image.paste(photo, (px(av_x), px(av_y)), circle)
    else:
        letter_font = font(True, 58)
        letter = profile.username[:1].upper()
        x = av_x + av_r - text_width(letter, letter_font) / 2
        draw.text((px(x), px(av_y + av_r - 41)), letter, font=letter_font, fill=text)

    draw.text((px(216), px(88)), profile.username, font=font(True, 40), fill=text)
    draw.text(
        (px(216), px(144)),
        f'ID {profile.user_id}   ·   {profile.registration_date_text}',
        font=font(False, 19),
        fill=muted,
    )

    # rating on the right
    rating = profile.rating
    stars = rating.stars if rating is not None else None
    reviews = rating.reviews_amount if rating is not None else 0

    right = 926
    big = font(True, 52)
    stars_text = f'{stars:.1f}' if stars is not None else '—'
    draw.text((px(right - text_width(stars_text, big)), px(72)), stars_text, font=big, fill=text)
    for i in range(5):
        filled = stars is not None and i < round(stars)
        star(right - 104 + i * 22, 146, 10, gold if filled else line)

    if reviews % 10 == 1 and reviews % 100 != 11:
        word = 'отзыв'
    elif 2 <= reviews % 10 <= 4 and not 12 <= reviews % 100 <= 14:
        word = 'отзыва'
    else:
        word = 'отзывов'
    reviews_text = f'{reviews:,} {word}'.replace(',', ' ')
    small = font(False, 17)
    draw.text(
        (px(right - text_width(reviews_text, small)), px(164)),
        reviews_text,
        font=small,
        fill=muted,
    )

    draw.line([(px(62), px(228)), (px(938), px(228))], fill=line, width=px(1.5))

    # ---------- stat tiles ----------
    header = profile.header
    balance = '—'
    if header.balance is not None:
        balance = f'{header.balance.value:,} {header.balance.character}'.replace(',', ' ')

    tiles = [
        ('Баланс', balance, None, accent_2),
        ('Продажи', header.sales, 'в работе', green),
        ('Покупки', header.purchases, 'в работе', gold),
    ]
    tile_x, tile_y, tile_w, tile_h, gap = 62, 252, 164, 112, 14
    for i, (label, value, note, color) in enumerate(tiles):
        if value is None:
            value, note = '—', None
        value = str(value)
        x0 = tile_x + i * (tile_w + gap)
        draw.rounded_rectangle(box(x0, tile_y, x0 + tile_w, tile_y + tile_h), px(18), fill=tile)
        draw.rounded_rectangle(box(x0 + 16, tile_y + 18, x0 + 22, tile_y + 40), px(3), fill=color)
        draw.text((px(x0 + 32), px(tile_y + 17)), label, font=font(False, 16), fill=muted)

        value_font = font(True, 30)
        if text_width(value, value_font) > tile_w - 32:  # long balance
            value_font = font(True, 22)
        draw.text((px(x0 + 16), px(tile_y + 58)), value, font=value_font, fill=text)
        if note:
            x = x0 + 16 + text_width(value, value_font) + 8
            draw.text((px(x), px(tile_y + 70)), note, font=font(False, 15), fill=muted)

    # ---------- rating distribution ----------
    dist_x = tile_x + 3 * (tile_w + gap) + 18
    draw.text((px(dist_x), px(250)), 'Оценки покупателей', font=font(True, 18), fill=text)
    distribution = [
        (5, rating.five_star_reviews_percentage if rating else 0),
        (4, rating.four_star_reviews_percentage if rating else 0),
        (3, rating.three_star_reviews_percentage if rating else 0),
        (2, rating.two_star_reviews_percentage if rating else 0),
        (1, rating.one_star_reviews_percentage if rating else 0),
    ]
    bar_x = dist_x + 38
    bar_w = 938 - 60 - bar_x - 8
    for i, (stars_amount, percent) in enumerate(distribution):
        y = 286 + i * 15.5
        draw.text((px(dist_x), px(y - 3)), str(stars_amount), font=font(False, 14), fill=muted)
        star(dist_x + 22, y + 7, 5.5, gold)
        draw.rounded_rectangle(box(bar_x, y + 2, bar_x + bar_w, y + 12), px(5), fill=tile)
        if percent > 0:
            bar_end = bar_x + max(bar_w * percent / 100, 10)
            draw.rounded_rectangle(box(bar_x, y + 2, bar_end, y + 12), px(5), fill=accent)
        draw.text(
            (px(bar_x + bar_w + 12), px(y - 3)),
            f'{percent:g}%',
            font=font(False, 14),
            fill=muted,
        )

    image = image.resize((width, height), Image.LANCZOS)
    result = io.BytesIO()
    image.save(result, format='PNG', optimize=True)
    return result.getvalue()
