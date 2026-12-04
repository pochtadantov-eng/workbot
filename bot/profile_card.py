from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from bot.db import Member, TopUp

# Geometry for the existing profile banner (800x313).
DEFAULT_BG = Path(__file__).resolve().parent / "assets" / "profile_bg.jpg"
AVATAR_BOX = (56, 56, 249, 249)  # left, top, right, bottom
ID_CLEAR = (260, 26, 620, 88)
ID_POS = (275, 34)
EARN_CLEAR = (310, 198, 640, 252)
EARN_POS = (330, 205)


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


def _rounded_avatar(avatar: Image.Image | None, nickname: str, size: int) -> Image.Image:
    base = Image.new("RGBA", (size, size), (35, 35, 40, 255))
    if avatar is not None:
        img = avatar.convert("RGBA")
        img = img.resize((size, size), Image.Resampling.LANCZOS)
        base = img
    else:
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

    radius = max(18, size // 10)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size - 1, size - 1), radius=radius, fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(base, (0, 0))
    out.putalpha(mask)
    return out


def _cover_rect(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], color: tuple[int, int, int]) -> None:
    draw.rectangle(box, fill=color)


def _load_background(background_bytes: bytes | None) -> Image.Image:
    if background_bytes:
        try:
            return Image.open(io.BytesIO(background_bytes)).convert("RGBA")
        except Exception:
            pass
    if DEFAULT_BG.exists():
        return Image.open(DEFAULT_BG).convert("RGBA")
    # Last-resort dark canvas matching the banner ratio.
    return Image.new("RGBA", (800, 313), (20, 20, 22, 255))


def render_profile_card(
    member: Member,
    *,
    avatar_bytes: bytes | None = None,
    topups: list[TopUp] | None = None,
    background_bytes: bytes | None = None,
) -> bytes:
    """
    Compose the admin's profile banner with this member's avatar, ID and earned $.
    First text line on the photo is the user ID.
    """
    del topups  # shown in caption, not enough room on the banner
    bg = _load_background(background_bytes)
    # Fit geometry to the actual image size (template is 800x313).
    scale_x = bg.width / 800
    scale_y = bg.height / 313

    def sx(v: int) -> int:
        return int(round(v * scale_x))

    def sy(v: int) -> int:
        return int(round(v * scale_y))

    avatar_img = None
    if avatar_bytes:
        try:
            avatar_img = Image.open(io.BytesIO(avatar_bytes))
        except Exception:
            avatar_img = None

    left, top, right, bottom = AVATAR_BOX
    box = (sx(left), sy(top), sx(right), sy(bottom))
    size = min(box[2] - box[0], box[3] - box[1])
    avatar = _rounded_avatar(avatar_img, member.nickname, size)
    # Center in avatar slot
    ax = box[0] + (box[2] - box[0] - size) // 2
    ay = box[1] + (box[3] - box[1] - size) // 2
    bg.paste(avatar, (ax, ay), avatar)

    draw = ImageDraw.Draw(bg)
    # Sample dark fill from near the ID area.
    sample = bg.getpixel((sx(270), sy(20)))[:3]
    id_clear = (sx(ID_CLEAR[0]), sy(ID_CLEAR[1]), sx(ID_CLEAR[2]), sy(ID_CLEAR[3]))
    _cover_rect(draw, id_clear, sample)

    id_font = _font(max(22, int(36 * min(scale_x, scale_y))), bold=True)
    draw.text(
        (sx(ID_POS[0]), sy(ID_POS[1])),
        str(member.user_id),
        fill=(245, 245, 245, 255),
        font=id_font,
    )

    earn_clear = (sx(EARN_CLEAR[0]), sy(EARN_CLEAR[1]), sx(EARN_CLEAR[2]), sy(EARN_CLEAR[3]))
    # Sample from earnings panel (slightly darker)
    earn_sample = bg.getpixel((sx(360), sy(170)))[:3]
    _cover_rect(draw, earn_clear, earn_sample)
    earn_font = _font(max(28, int(48 * min(scale_x, scale_y))), bold=True)
    earned_txt = f"$ {member.earned:.0f}" if float(member.earned).is_integer() else f"$ {member.earned:.1f}"
    draw.text(
        (sx(EARN_POS[0]), sy(EARN_POS[1])),
        earned_txt,
        fill=(245, 245, 245, 255),
        font=earn_font,
    )

    out = io.BytesIO()
    bg.convert("RGB").save(out, format="JPEG", quality=92, optimize=True)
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
    """Prefer the photo configured in admin profile stage; else bundled template."""
    messages = await store.list_stage_messages("profile")
    for item in messages:
        if item.media_type == "photo" and item.media_file_id:
            data = await download_telegram_file(bot, item.media_file_id)
            if data:
                return data
    if DEFAULT_BG.exists():
        return DEFAULT_BG.read_bytes()
    return None
