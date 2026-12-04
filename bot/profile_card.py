from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from bot.db import Member, TopUp

# Geometry for the existing profile banner (800x313).
DEFAULT_BG = Path(__file__).resolve().parent / "assets" / "profile_bg.jpg"

# Full previous-avatar slot (covers yellow placeholder completely).
# Fits inside the white corner brackets (~32..269 on the 800x313 banner).
AVATAR_BOX = (40, 40, 268, 268)  # left, top, right, bottom
AVATAR_RADIUS = 32

# Top-right text block (old ID + CULT COMMUNITY).
HEADER_CLEAR = (255, 24, 680, 135)
HEADER_POS = (275, 58)

# Earnings panel text (label + amount).
EARN_CLEAR = (300, 175, 655, 255)
EARN_LABEL_POS = (330, 185)
EARN_VALUE_POS = (330, 212)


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
) -> None:
    draw = ImageDraw.Draw(image)
    draw.rectangle(box, fill=color)


def _fit_cover(img: Image.Image, size: int) -> Image.Image:
    """Scale/crop like CSS background-size: cover."""
    src = img.convert("RGBA")
    sw, sh = src.size
    scale = max(size / sw, size / sh)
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
    # Reliable alpha apply even if source already has transparency.
    r, g, b, a = base.split()
    a = Image.composite(a, Image.new("L", (size, size), 0), mask)
    # Prefer hard rounded mask for the visible avatar edge.
    a = mask
    return Image.merge("RGBA", (r, g, b, a))


def _load_background(background_bytes: bytes | None) -> Image.Image:
    if background_bytes:
        try:
            return Image.open(io.BytesIO(background_bytes)).convert("RGBA")
        except Exception:
            pass
    if DEFAULT_BG.exists():
        return Image.open(DEFAULT_BG).convert("RGBA")
    return Image.new("RGBA", (800, 313), (20, 20, 22, 255))


def render_profile_card(
    member: Member,
    *,
    avatar_bytes: bytes | None = None,
    topups: list[TopUp] | None = None,
    background_bytes: bytes | None = None,
) -> bytes:
    """
    Compose the admin profile banner:
    - avatar stretched into the old yellow slot with rounded corners
    - one header row: GREEN COMMUNITY + ID
    - earnings value in the lower panel
    """
    del topups  # shown in caption
    bg = _load_background(background_bytes)
    scale_x = bg.width / 800
    scale_y = bg.height / 313

    def sx(v: int) -> int:
        return int(round(v * scale_x))

    def sy(v: int) -> int:
        return int(round(v * scale_y))

    # 1) Fully erase old yellow avatar, then paste rounded cover-fit avatar.
    left, top, right, bottom = AVATAR_BOX
    box = (sx(left), sy(top), sx(right), sy(bottom))
    size = min(box[2] - box[0], box[3] - box[1])
    # Paint over leftover yellow/golden glow inside the slot.
    _cover_box(bg, box, (18, 18, 20))

    avatar_img = None
    if avatar_bytes:
        try:
            avatar_img = Image.open(io.BytesIO(avatar_bytes))
        except Exception:
            avatar_img = None

    radius = max(12, int(round(AVATAR_RADIUS * min(scale_x, scale_y))))
    avatar = _rounded_avatar(avatar_img, member.nickname, size, radius)
    ax = box[0] + (box[2] - box[0] - size) // 2
    ay = box[1] + (box[3] - box[1] - size) // 2
    bg.paste(avatar, (ax, ay), avatar)

    # 2) One header row: GREEN COMMUNITY + ID
    header_clear = (
        sx(HEADER_CLEAR[0]),
        sy(HEADER_CLEAR[1]),
        sx(HEADER_CLEAR[2]),
        sy(HEADER_CLEAR[3]),
    )
    sample = bg.getpixel((sx(270), sy(18)))[:3]
    _cover_box(bg, header_clear, sample)

    draw = ImageDraw.Draw(bg)
    community_font = _font(max(18, int(26 * min(scale_x, scale_y))), bold=True)
    id_font = _font(max(20, int(30 * min(scale_x, scale_y))), bold=True)
    community = "GREEN COMMUNITY"
    user_id = str(member.user_id)
    x0, y0 = sx(HEADER_POS[0]), sy(HEADER_POS[1])
    draw.text((x0, y0), community, fill=(210, 210, 210, 255), font=community_font)
    community_bbox = draw.textbbox((x0, y0), community, font=community_font)
    gap = sx(18)
    id_x = community_bbox[2] + gap
    # Vertically align ID with community baseline/center.
    community_h = community_bbox[3] - community_bbox[1]
    id_bbox = draw.textbbox((0, 0), user_id, font=id_font)
    id_h = id_bbox[3] - id_bbox[1]
    id_y = y0 + (community_h - id_h) // 2
    draw.text((id_x, id_y), user_id, fill=(245, 245, 245, 255), font=id_font)

    # 3) Earnings label + value aligned in one panel column
    earn_clear = (
        sx(EARN_CLEAR[0]),
        sy(EARN_CLEAR[1]),
        sx(EARN_CLEAR[2]),
        sy(EARN_CLEAR[3]),
    )
    earn_sample = bg.getpixel((sx(360), sy(165)))[:3]
    _cover_box(bg, earn_clear, earn_sample)
    label_font = _font(max(14, int(20 * min(scale_x, scale_y))))
    earn_font = _font(max(28, int(44 * min(scale_x, scale_y))), bold=True)
    draw.text(
        (sx(EARN_LABEL_POS[0]), sy(EARN_LABEL_POS[1])),
        "Всего заработали",
        fill=(170, 170, 170, 255),
        font=label_font,
    )
    earned_txt = (
        f"$ {member.earned:.0f}"
        if float(member.earned).is_integer()
        else f"$ {member.earned:.1f}"
    )
    draw.text(
        (sx(EARN_VALUE_POS[0]), sy(EARN_VALUE_POS[1])),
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
