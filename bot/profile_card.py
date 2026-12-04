from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from bot.db import Member, TopUp

# Geometry for the existing profile banner (800x313).
DEFAULT_BG = Path(__file__).resolve().parent / "assets" / "profile_bg.jpg"

# Previous avatar photo area (inside white corner brackets, not overlapping header).
AVATAR_BOX = (50, 50, 258, 258)  # left, top, right, bottom
AVATAR_RADIUS = 18

# Header text zone — must stay to the RIGHT of the avatar.
HEADER_CLEAR = (275, 28, 670, 130)
HEADER_X = 290
HEADER_Y = 42

# Earnings text only (inside the dark plaque, left of the CULT logo).
# Keep wipe fully inside the plaque so no edge "sticks out".
EARN_CLEAR = (334, 176, 662, 248)
EARN_CLEAR_RADIUS = 0
EARN_LABEL_POS = (340, 184)
EARN_VALUE_POS = (340, 210)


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
    """Scale/crop like CSS background-size: cover."""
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
    # Keep a 1px inset so the corner isn't clipped by later draws/JPEG.
    inset = 1
    ImageDraw.Draw(mask).rounded_rectangle(
        (inset, inset, size - 1 - inset, size - 1 - inset),
        radius=max(8, radius),
        fill=255,
    )
    r, g, b, _a = base.split()
    return Image.merge("RGBA", (r, g, b, mask))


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
    - team name and ID stacked in a column
    - earnings text redrawn cleanly inside the plaque
    """
    del topups  # shown in caption
    bg = _load_background(background_bytes)
    scale_x = bg.width / 800
    scale_y = bg.height / 313

    def sx(v: int) -> int:
        return int(round(v * scale_x))

    def sy(v: int) -> int:
        return int(round(v * scale_y))

    # Clear text areas FIRST so they never eat into the avatar.
    header_clear = (
        sx(HEADER_CLEAR[0]),
        sy(HEADER_CLEAR[1]),
        sx(HEADER_CLEAR[2]),
        sy(HEADER_CLEAR[3]),
    )
    sample = bg.getpixel((sx(290), sy(20)))[:3]
    _cover_box(bg, header_clear, sample)

    # Flat wipe inside the earnings plaque only (no extra rounded shape/edge).
    earn_clear = (
        sx(EARN_CLEAR[0]),
        sy(EARN_CLEAR[1]),
        sx(EARN_CLEAR[2]),
        sy(EARN_CLEAR[3]),
    )
    earn_sample = bg.getpixel((sx(400), sy(200)))[:3]
    _cover_box(bg, earn_clear, earn_sample, radius=0)

    # Avatar: erase old yellow with the SAME rounded shape, then paste photo.
    left, top, right, bottom = AVATAR_BOX
    box = (sx(left), sy(top), sx(right), sy(bottom))
    size = min(box[2] - box[0], box[3] - box[1])
    radius = max(10, int(round(AVATAR_RADIUS * min(scale_x, scale_y))))
    # Sample banner behind the slot so rounded corners blend, not black squares.
    slot_bg = bg.getpixel((sx(30), sy(30)))[:3]
    _cover_box(bg, box, slot_bg, radius=radius)

    avatar_img = None
    if avatar_bytes:
        try:
            avatar_img = Image.open(io.BytesIO(avatar_bytes))
        except Exception:
            avatar_img = None

    avatar = _rounded_avatar(avatar_img, member.nickname, size, radius)
    ax = box[0] + (box[2] - box[0] - size) // 2
    ay = box[1] + (box[3] - box[1] - size) // 2
    bg.paste(avatar, (ax, ay), avatar)

    draw = ImageDraw.Draw(bg)

    # Column: GREEN COMMUNITY, then ID — same left edge, one line each.
    community_font = _font(max(16, int(24 * min(scale_x, scale_y))), bold=True)
    id_font = _font(max(22, int(34 * min(scale_x, scale_y))), bold=True)
    x0, y0 = sx(HEADER_X), sy(HEADER_Y)
    draw.text((x0, y0), "GREEN COMMUNITY", fill=(200, 200, 200, 255), font=community_font)
    community_bbox = draw.textbbox((x0, y0), "GREEN COMMUNITY", font=community_font)
    id_y = community_bbox[3] + sy(10)
    draw.text(
        (x0, id_y),
        str(member.user_id),
        fill=(245, 245, 245, 255),
        font=id_font,
    )

    # Earnings plaque texts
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
