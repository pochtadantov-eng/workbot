from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from bot.db import Member, TopUp

DEFAULT_BG = Path(__file__).resolve().parent / "assets" / "profile_bg.jpg"
CARD_SIZE = (800, 313)

# Avatar must fully cover the old yellow photo (orig ~55..257); stretch a few
# px past it so no underlay peeks on the right/bottom edges.
AVATAR_BOX = (50, 50, 262, 262)
AVATAR_RADIUS = 20
# Hard wipe of the yellow slot BEFORE the rounded avatar (rounded cover alone
# leaves yellow in the corners outside the mask).
YELLOW_KILL = (48, 48, 264, 264)

# Clear original banner header text only past the white corner brackets
# (brackets ~x=267..281, y~31..55). New stacked text sits just after the avatar.
HEADER_CLEAR = (286, 28, 680, 145)
HEADER_X = 270  # column, left-aligned, tight against the avatar frame
HEADER_Y = 48

# Tight wipe of original "$ 0" only — never paste/replace the whole plaque.
EARN_VALUE_CLEAR = (336, 212, 402, 252)
EARN_VALUE_POS = (340, 214)
EARN_VALUE_FILL = (16, 15, 21)


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"
        if bold
        else "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def _cover_box(
    image: Image.Image,
    box: tuple[int, int, int, int],
    color: tuple[int, int, int],
    *,
    radius: int = 0,
) -> None:
    draw = ImageDraw.Draw(image)
    if radius > 0:
        draw.rounded_rectangle(box, radius=radius, fill=color)
    else:
        draw.rectangle(box, fill=color)


def _fit_cover(img: Image.Image, size: int) -> Image.Image:
    src = img.convert("RGBA")
    sw, sh = src.size
    scale = max(size / max(sw, 1), size / max(sh, 1))
    nw, nh = max(1, int(round(sw * scale))), max(1, int(round(sh * scale)))
    resized = src.resize((nw, nh), Image.Resampling.LANCZOS)
    left = max(0, (nw - size) // 2)
    top = max(0, (nh - size) // 2)
    return resized.crop((left, top, left + size, top + size))


def _rounded_avatar(
    avatar: Image.Image | None,
    nickname: str,
    size: int,
    radius: int,
) -> Image.Image:
    if avatar is not None:
        base = _fit_cover(avatar, size)
    else:
        base = Image.new("RGBA", (size, size), (40, 42, 48, 255))
        draw = ImageDraw.Draw(base)
        initial = (nickname or "?").strip()[:1].upper() or "?"
        font = _font(max(40, size // 2), bold=True)
        bbox = draw.textbbox((0, 0), initial, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text(
            ((size - tw) / 2, (size - th) / 2 - 4),
            initial,
            fill=(230, 230, 230, 255),
            font=font,
        )

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, size - 1, size - 1),
        radius=max(8, radius),
        fill=255,
    )
    r, g, b, _a = base.split()
    return Image.merge("RGBA", (r, g, b, mask))


def _load_background(background_bytes: bytes | None) -> Image.Image:
    img = None
    if background_bytes:
        try:
            img = Image.open(io.BytesIO(background_bytes)).convert("RGBA")
        except Exception:
            img = None
    if img is None and DEFAULT_BG.exists():
        img = Image.open(DEFAULT_BG).convert("RGBA")
    if img is None:
        img = Image.new("RGBA", CARD_SIZE, (20, 20, 22, 255))
    if img.size != CARD_SIZE:
        img = img.resize(CARD_SIZE, Image.Resampling.LANCZOS)
    return img


def render_profile_card(
    member: Member,
    *,
    avatar_bytes: bytes | None = None,
    topups: list[TopUp] | None = None,
    background_bytes: bytes | None = None,
) -> bytes:
    del topups
    bg = _load_background(background_bytes)

    # 1) Clear old header text ONLY past the white corner brackets.
    assert HEADER_CLEAR[0] >= AVATAR_BOX[2], "header clear must not overlap avatar"
    header_sample = bg.getpixel((290, 20))[:3]
    _cover_box(bg, HEADER_CLEAR, header_sample)

    # 2) Kill yellow underlay with a hard rect, then stretch rounded avatar over it.
    left, top, right, bottom = AVATAR_BOX
    size = min(right - left, bottom - top)
    radius = AVATAR_RADIUS
    slot_bg = bg.getpixel((30, 30))[:3]
    _cover_box(bg, YELLOW_KILL, slot_bg, radius=0)

    avatar_img = None
    if avatar_bytes:
        try:
            avatar_img = Image.open(io.BytesIO(avatar_bytes))
        except Exception:
            avatar_img = None
    avatar = _rounded_avatar(avatar_img, member.nickname, size, radius)
    ax = left + (right - left - size) // 2
    ay = top + (bottom - top - size) // 2
    bg.paste(avatar, (ax, ay), avatar)

    # 3) Team + ID in a COLUMN, left-aligned, close to the avatar.
    draw = ImageDraw.Draw(bg)
    community_font = _font(22, bold=True)
    id_font = _font(32, bold=True)
    x0, y0 = HEADER_X, HEADER_Y
    draw.text((x0, y0), "GREEN COMMUNITY", fill=(200, 200, 200, 255), font=community_font)
    community_h = draw.textbbox((x0, y0), "GREEN COMMUNITY", font=community_font)[3] - y0
    draw.text(
        (x0, y0 + community_h + 8),
        str(member.user_id),
        fill=(245, 245, 245, 255),
        font=id_font,
    )

    # 4) Earnings: touch ONLY the "$ 0" glyphs. Never paste/replace the plaque.
    if abs(float(member.earned)) > 1e-9:
        _cover_box(bg, EARN_VALUE_CLEAR, EARN_VALUE_FILL, radius=0)
        earn_font = _font(42, bold=True)
        earned_txt = (
            f"$ {member.earned:.0f}"
            if float(member.earned).is_integer()
            else f"$ {member.earned:.1f}"
        )
        draw = ImageDraw.Draw(bg)
        text_w = draw.textbbox((0, 0), earned_txt, font=earn_font)[2]
        need_right = EARN_VALUE_POS[0] + text_w + 8
        if need_right > EARN_VALUE_CLEAR[2]:
            _cover_box(
                bg,
                (
                    EARN_VALUE_CLEAR[0],
                    EARN_VALUE_CLEAR[1],
                    min(need_right, 660),
                    EARN_VALUE_CLEAR[3],
                ),
                EARN_VALUE_FILL,
                radius=0,
            )
            draw = ImageDraw.Draw(bg)
        draw.text(
            EARN_VALUE_POS,
            earned_txt,
            fill=(245, 245, 245, 255),
            font=earn_font,
        )

    out = io.BytesIO()
    bg.convert("RGB").save(out, format="JPEG", quality=95, optimize=True)
    return out.getvalue()


async def download_telegram_file(bot, file_id: str) -> bytes | None:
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


async def download_user_avatar(bot, user_id: int) -> bytes | None:
    try:
        photos = await bot.get_user_profile_photos(user_id, limit=1)
    except Exception:
        return None
    if not photos.total_count or not photos.photos:
        return None
    file_id = photos.photos[0][-1].file_id
    return await download_telegram_file(bot, file_id)


async def load_profile_background(bot, store) -> bytes | None:
    """Prefer admin profile photo; always usable as 800x313 banner."""
    messages = await store.list_stage_messages("profile")
    for item in messages:
        if item.media_type == "photo" and item.media_file_id:
            data = await download_telegram_file(bot, item.media_file_id)
            if data:
                return data
    if DEFAULT_BG.exists():
        return DEFAULT_BG.read_bytes()
    return None
