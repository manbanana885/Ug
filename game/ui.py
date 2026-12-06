"""Readable text: a soft dark outline all round each letter (not an offset drop shadow), and optionally a dark
rounded plate behind it for text that floats over the world. Rendered surfaces are cached."""
import pygame

OUTLINE = (12, 8, 6)
PLATE = (22, 17, 12)
_cache = {}
_RING = [(dx, dy) for dx in range(-2, 3) for dy in range(-2, 3) if 0 < dx * dx + dy * dy <= 5]


def text_surface(s, font, color, outline=True, plate=False):
    key = (s, id(font), tuple(color), outline, plate)
    img = _cache.get(key)
    if img is not None:
        return img
    if len(_cache) > 900:
        _cache.clear()
    fg = font.render(s, True, color)
    if not outline:
        img = fg
    else:
        w, h = fg.get_width() + 4, fg.get_height() + 4
        img = pygame.Surface((w, h), pygame.SRCALPHA)
        dark = font.render(s, True, OUTLINE)
        for dx, dy in _RING:
            img.blit(dark, (2 + dx, 2 + dy))
        img.blit(fg, (2, 2))
    if plate:
        px, py = 12, 4
        w, h = img.get_width() + px * 2, img.get_height() + py * 2
        back = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(back, (*PLATE, 190), (0, 0, w, h), border_radius=8)
        back.blit(img, (px, py))
        img = back
    _cache[key] = img
    return img


def wrap(s, font, width):
    """Split s into lines no wider than width (in pixels)."""
    words, lines, cur = s.split(), [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if font.size(t)[0] <= width or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines
