"""ArteDrink look: concept mark, zellige pattern and the bottle shelf. All drawn here, no external files."""
from html import escape
from urllib.parse import quote

BOTTLE = "M15 2h10v7c0 4 7 7 7 15v50a6 6 0 0 1-6 6H14a6 6 0 0 1-6-6V24c0-8 7-11 7-15z"


def mark(tile, drop, size=38):
    """Eight-point Moroccan star holding a water drop. Concept only: the brief has no official logo."""
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 48 48" aria-hidden="true"><g fill="{tile}">'
            f'<rect x="8" y="8" width="32" height="32" rx="2"/><rect x="8" y="8" width="32" height="32" rx="2" transform="rotate(45 24 24)"/></g>'
            f'<path d="M24 12c5 7 8 11 8 15.500a8 8 0 0 1-16 0C16 23 19 19 24 12z" fill="{drop}"/></svg>')


def zellige(stroke):
    """Repeating star lattice as a CSS background image."""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="72" height="72" viewBox="0 0 72 72" fill="none" stroke="{stroke}">'
           '<rect x="18" y="18" width="36" height="36"/><rect x="18" y="18" width="36" height="36" transform="rotate(45 36 36)"/>'
           '<path d="M36 0v10.500M36 61.500V72M0 36h10.500M61.500 36H72M0 0l18 18M72 0 54 18M0 72l18-18M72 72 54 54"/></svg>')
    return f"url(\"data:image/svg+xml,{quote(svg)}\")"


def shelf(shares, selected, title, fmt):
    """One bottle per brand, filled to its true share of net revenue."""
    out = []
    for i, (b, s) in enumerate(shares):
        level = 80 - 78 * max(0.0, min(1.0, s))
        dim = ' style="opacity:.35"' if selected and b not in selected else ""
        out.append(
            f'<div class="ad-bottle"{dim}><svg viewBox="0 0 40 82" aria-hidden="true"><defs><clipPath id="adb{i}"><path d="{BOTTLE}"/></clipPath></defs>'
            f'<path d="{BOTTLE}" fill="#FFFFFF" fill-opacity=".10"/><rect x="0" y="{level:.1f}" width="40" height="82" fill="#6FD3E3" clip-path="url(#adb{i})"/>'
            f'<path d="{BOTTLE}" fill="none" stroke="#CFEAF0" stroke-width="1.500"/></svg><b>{escape(str(b))}</b><span>{escape(fmt(s))}</span></div>')
    return f'<div class="ad-shelf" dir="ltr"><div class="ad-shelf-l">{escape(title)}</div><div class="ad-shelf-r">{"".join(out)}</div></div>'
