from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from bot.db import Member, TopUp

CARD_W = 900
CARD_H = 520
AVATAR_SIZE = 220


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf" if bold else "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def _circle_avatar(avatar: Image.Image | None, nickname: str) -> Image.Image:
    size = AVATAR_SIZE
    base = Image.new("RGBA", (size, size), (30, 40, 35, 255))
    if avatar is not None:
        img = avatar.convert("RGBA")
        img = img.resize((size, size), Image.Resampling.LANCZOS)
        base = img
    else:
        draw = ImageDraw.Draw(base)
        initial = (nickname or "?").strip()[:1].upper() or "?"
        font = _font(96, bold=True)
        bbox = draw.textbbox((0, 0), initial, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text(
            ((size - tw) / 2, (size - th) / 2 - 8),
            initial,
            fill=(180, 255, 190, 255),
            font=font,
        )

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(base, (0, 0))
    out.putalpha(mask)
    return out


def render_profile_card(
    member: Member,
    *,
    avatar_bytes: bytes | None = None,
    topups: list[TopUp] | None = None,
) -> bytes:
    """
    Build a profile card image.
    First text line on the card is the member ID (as requested).
    """
    bg = Image.new("RGB", (CARD_W, CARD_H), (18, 28, 22))
    draw = ImageDraw.Draw(bg)

    # Soft gradient-like bars
    for y in range(CARD_H):
        tone = 18 + int(10 * (y / CARD_H))
        draw.line([(0, y), (CARD_W, y)], fill=(tone, tone + 8, tone + 2))

    # Accent frame
    draw.rounded_rectangle(
        (24, 24, CARD_W - 24, CARD_H - 24),
        radius=28,
        outline=(70, 160, 95),
        width=3,
    )
    draw.rounded_rectangle(
        (40, 40, CARD_W - 40, CARD_H - 40),
        radius=22,
        outline=(40, 70, 50),
        width=1,
    )

    avatar_img = None
    if avatar_bytes:
        try:
            avatar_img = Image.open(io.BytesIO(avatar_bytes))
        except Exception:
            avatar_img = None

    avatar = _circle_avatar(avatar_img, member.nickname)
    bg.paste(avatar, (70, 110), avatar)

    # Ring around avatar
    ring = ImageDraw.Draw(bg)
    ax, ay = 70, 110
    ring.ellipse(
        (ax - 4, ay - 4, ax + AVATAR_SIZE + 4, ay + AVATAR_SIZE + 4),
        outline=(90, 200, 120),
        width=3,
    )

    text_x = 340
    y = 90
    font_id = _font(42, bold=True)
    font_title = _font(34, bold=True)
    font_body = _font(28)
    font_small = _font(24)

    # First line: ID
    draw.text((text_x, y), f"ID: {member.user_id}", fill=(230, 255, 235), font=font_id)
    y += 58

    draw.text((text_x, y), f"Псевдоним: {member.nickname}", fill=(210, 230, 215), font=font_title)
    y += 50
    draw.text((text_x, y), f"Дата входа: {member.joined_at}", fill=(170, 190, 175), font=font_body)
    y += 42
    draw.text(
        (text_x, y),
        f"Заработано: {member.earned:.1f}$",
        fill=(140, 230, 160),
        font=font_body,
    )
    y += 42
    draw.text(
        (text_x, y),
        f"Процент: {member.percent:.0f}%",
        fill=(170, 190, 175),
        font=font_body,
    )
    y += 50

    draw.text((text_x, y), "Пополнения (ворк):", fill=(200, 220, 205), font=font_small)
    y += 34
    items = topups or []
    if not items:
        draw.text((text_x, y), "пока нет", fill=(130, 150, 135), font=font_small)
    else:
        for item in items[:5]:
            line = f"• {item.title} — {item.amount:.1f}$"
            draw.text((text_x, y), line[:48], fill=(160, 210, 170), font=font_small)
            y += 30
            if y > CARD_H - 60:
                break
        if len(items) > 5:
            draw.text((text_x, y), f"… ещё {len(items) - 5}", fill=(130, 150, 135), font=font_small)

    # Brand corner
    draw.text((70, CARD_H - 70), "GREEN PROJECT", fill=(80, 140, 95), font=font_small)

    out = io.BytesIO()
    bg.save(out, format="PNG", optimize=True)
    return out.getvalue()


async def download_user_avatar(bot, user_id: int) -> bytes | None:
    try:
        photos = await bot.get_user_profile_photos(user_id, limit=1)
    except Exception:
        return None
    if not photos.total_count or not photos.photos:
        return None
    sizes = photos.photos[0]
    file_id = sizes[-1].file_id
    try:
        file = await bot.get_file(file_id)
        if not file.file_path:
            return None
        buffer = await bot.download_file(file.file_path)
        if buffer is None:
            return None
        data = buffer.read()
        return data if data else None
    except Exception:
        return None
