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

# Full earnings plaque on the template (restored from clean bg, then value redrawn).
EARN_PANEL = (288, 158, 752, 260)
# Only the original "$ 0" glyphs (tight), leave label/texture/logo intact.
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

    # Keep a pristine copy for restoring the earnings plaque chrome.
    pristine = bg.copy()

    # Clear header FIRST so it never eats into the avatar.
    header_clear = (
        sx(HEADER_CLEAR[0]),
        sy(HEADER_CLEAR[1]),
        sx(HEADER_CLEAR[2]),
        sy(HEADER_CLEAR[3]),
    )
    sample = bg.getpixel((sx(290), sy(20)))[:3]
    _cover_box(bg, header_clear, sample)

    # Avatar: erase old yellow with the SAME rounded shape, then paste photo.
    left, top, right, bottom = AVATAR_BOX
    box = (sx(left), sy(top), sx(right), sy(bottom))
    size = min(box[2] - box[0], box[3] - box[1])
    radius = max(8, int(round(AVATAR_RADIUS * min(scale_x, scale_y))))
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

    # Put the white corner brackets back on top so they don't look "cut".
    marks_box = (sx(28), sy(28), sx(276), sy(276))
    marks = pristine.crop(marks_box)
    # Keep only near-white bracket pixels.
    marks_rgba = marks.convert("RGBA")
    pixels = marks_rgba.load()
    mw, mh = marks_rgba.size
    for yy in range(mh):
        for xx in range(mw):
            r, g, b, a = pixels[xx, yy]
            if r > 210 and g > 210 and b > 210:
                pixels[xx, yy] = (r, g, b, 255)
            else:
                pixels[xx, yy] = (0, 0, 0, 0)
    bg.paste(marks_rgba, (marks_box[0], marks_box[1]), marks_rgba)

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

    # Restore clean earnings plaque from pristine banner, then only replace "$ 0".
    panel = (
        sx(EARN_PANEL[0]),
        sy(EARN_PANEL[1]),
        sx(EARN_PANEL[2]),
        sy(EARN_PANEL[3]),
    )
    clean_plate = pristine.crop(panel)
    bg.paste(clean_plate, (panel[0], panel[1]))

    value_clear = (
        sx(EARN_VALUE_CLEAR[0]),
        sy(EARN_VALUE_CLEAR[1]),
        sx(EARN_VALUE_CLEAR[2]),
        sy(EARN_VALUE_CLEAR[3]),
    )
    _cover_box(bg, value_clear, EARN_VALUE_FILL, radius=0)

    # Wider wipe if the new amount is longer than "$ 0".
    earn_font = _font(max(28, int(44 * min(scale_x, scale_y))), bold=True)
    earned_txt = (
        f"$ {member.earned:.0f}"
        if float(member.earned).is_integer()
        else f"$ {member.earned:.1f}"
    )
    draw = ImageDraw.Draw(bg)
    text_w = draw.textbbox((0, 0), earned_txt, font=earn_font)[2]
    need_right = sx(EARN_VALUE_POS[0]) + text_w + sx(8)
    if need_right > value_clear[2]:
        _cover_box(
            bg,
            (value_clear[0], value_clear[1], need_right, value_clear[3]),
            EARN_VALUE_FILL,
            radius=0,
        )
        draw = ImageDraw.Draw(bg)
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
