"""Option A Retro Solarpunk ribbon icons shared across the BPSS GTK apps.

Two-tier rollout:
  1. Tier 1 (`retro_svg`): remaps any Colibre or app SVG palette onto Option A's
     teal / gold / violet tones (dark SolarBase or light Solarpunk Dream) and
     sharpens rounded strokes to crisp mitered corners.
  2. Tier 2 (`hero_svg`): hand-crafted chamfered Option A SVGs for the shared
     high-frequency ribbon commands (Save, Open, New, Print, PDF, Undo, Redo,
     Cut, Copy, Paste, Bold, Italic, Underline, Align, Lists, Table, Image,
     Chart, Shape, Link, Comment, Find, Zoom, Play, Pause, Stop, etc.).

Set BPSS_RETRO_ICONS=0 to bypass the Option A transform for side-by-side checks.
"""
import colorsys
import os
import re

ENABLED = os.environ.get("BPSS_RETRO_ICONS", "1") != "0"

# Option A palettes: (primary, gold, violet, surface)
DARK_PAL = {
    "primary": "#00f5d4",   # neon teal
    "gold": "#ffb347",      # warm solar gold
    "violet": "#9e8dff",    # accent violet
    "surface": "#1c163e",   # deep night purple
    "muted": "#c8c4e8",     # light secondary stroke
    "tint_gold": "rgba(255,179,71,0.24)",
    "tint_teal": "rgba(0,245,212,0.20)",
    "tint_violet": "rgba(108,92,208,0.28)",
}
LIGHT_PAL = {
    "primary": "#0f766e",   # deep solarpunk teal
    "gold": "#b45309",      # warm amber gold
    "violet": "#5b4db5",    # deep violet
    "surface": "#fffdf8",   # warm cream paper
    "muted": "#3a324d",     # dark secondary stroke
    "tint_gold": "rgba(217,119,6,0.22)",
    "tint_teal": "rgba(15,118,110,0.16)",
    "tint_violet": "rgba(91,77,181,0.18)",
}

_HEX = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![0-9a-fA-F])")
_RGB = re.compile(r"rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)")
_JOIN = re.compile(r'stroke-linejoin\s*=\s*["\']round["\']')
_CAP = re.compile(r'stroke-linecap\s*=\s*["\']round["\']')

_HUE_TEAL_DARK = 172 / 360.0
_HUE_TEAL_LIGHT = 175 / 360.0
_HUE_GOLD_DARK = 35 / 360.0
_HUE_GOLD_LIGHT = 32 / 360.0


def _map_rgb(r, g, b, dark):
    h, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
    # Neutral greys (ink and paper fills)
    if s < 0.14:
        if dark:
            # Very dark ink -> neon teal / crisp off-white; paper fills -> deep purple
            if l < 0.25:
                return (0x00, 0xf5, 0xd4)
            if l < 0.52:
                return (0xb7, 0xae, 0xe6)
            if l > 0.85:
                return (0x1c, 0x16, 0x3e)
            return (0x53, 0x47, 0x9b)
        else:
            # Light mode: dark ink -> deep teal; keep paper white/cream
            if l < 0.25:
                return (0x0f, 0x76, 0x6e)
            if l < 0.52:
                return (0x4b, 0x40, 0x6b)
            return (r, g, b)
    # Blues / cyans -> teal (or violet for deep saturated blues)
    if 0.45 <= h <= 0.74:
        th = _HUE_TEAL_DARK if dark else _HUE_TEAL_LIGHT
        tl = max(0.48, min(0.72, l * 1.15)) if dark else max(0.24, min(0.55, l * 0.82))
        ts = min(0.95, max(0.65, s)) if dark else min(0.85, max(0.55, s * 0.9))
        nr, ng, nb = colorsys.hls_to_rgb(th, tl, ts)
        return int(round(nr * 255)), int(round(ng * 255)), int(round(nb * 255))
    # Oranges / yellows / ambers -> solar gold
    if 0.05 <= h <= 0.17:
        gh = _HUE_GOLD_DARK if dark else _HUE_GOLD_LIGHT
        gl = max(0.56, min(0.74, l)) if dark else max(0.32, min(0.52, l * 0.85))
        gs = min(1.0, max(0.75, s))
        nr, ng, nb = colorsys.hls_to_rgb(gh, gl, gs)
        return int(round(nr * 255)), int(round(ng * 255)), int(round(nb * 255))
    # Leave meaningful reds (errors/delete/record) and greens (success) alone
    return (r, g, b)


def retro_svg(svg, dark=False):
    """Tier 1: remap any SVG's colours and joins to Option A."""
    if not ENABLED or not svg:
        return svg

    def repl_hex(m):
        hx = m.group(1)
        if len(hx) == 3:
            hx = "".join(c * 2 for c in hx)
        r, g, b = int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)
        return "#%02x%02x%02x" % _map_rgb(r, g, b, dark)

    def repl_rgb(m):
        r, g, b = (int(x) for x in m.groups())
        return "rgb(%d,%d,%d)" % _map_rgb(r, g, b, dark)

    out = _HEX.sub(repl_hex, svg)
    out = _RGB.sub(repl_rgb, out)
    out = _JOIN.sub('stroke-linejoin="miter"', out)
    out = _CAP.sub('stroke-linecap="square"', out)
    return out


# ---- Tier 2: hand-crafted chamfered Option A hero icons (24x24 viewBox)
def _wrap(body):
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        'width="24" height="24" fill="none" stroke-linejoin="miter" '
        f'stroke-linecap="square">{body}</svg>'
    )


_HERO_BODIES = {
    "save": (
        '<polygon points="3,3 17.5,3 21,6.5 21,21 3,21" fill="{surface}" stroke="{primary}" stroke-width="1.8"/>'
        '<rect x="7" y="3" width="9" height="6" fill="{tint_gold}" stroke="{gold}" stroke-width="1.5"/>'
        '<rect x="13" y="4.5" width="1.8" height="3" fill="{gold}"/>'
        '<rect x="6.5" y="13" width="11" height="8" fill="{tint_violet}" stroke="{primary}" stroke-width="1.4"/>'
        '<line x1="9" y1="16" x2="15" y2="16" stroke="{gold}" stroke-width="1.3"/>'
    ),
    "saveas": (
        '<polygon points="3,3 15.5,3 19,6.5 19,19 3,19" fill="{surface}" stroke="{primary}" stroke-width="1.7"/>'
        '<rect x="6" y="3" width="8" height="5" fill="{tint_gold}" stroke="{gold}" stroke-width="1.4"/>'
        '<polygon points="13,17 19.5,10.5 22,13 15.5,19.5 12,20.5" fill="{surface}" stroke="{gold}" stroke-width="1.4"/>'
    ),
    "open": (
        '<polygon points="2.5,6 9,6 11,8.5 20.5,8.5 20.5,10.5 5.5,10.5 2.5,19" fill="{tint_violet}" stroke="{violet}" stroke-width="1.6"/>'
        '<polygon points="5.5,10.5 22,10.5 19.5,19.5 2.5,19.5" fill="{surface}" stroke="{primary}" stroke-width="1.8"/>'
        '<line x1="8" y1="14.5" x2="15" y2="14.5" stroke="{gold}" stroke-width="1.5"/>'
    ),
    "new": (
        '<polygon points="5,2.5 15,2.5 19.5,7 19.5,21.5 5,21.5" fill="{surface}" stroke="{primary}" stroke-width="1.8"/>'
        '<polyline points="14.5,2.5 14.5,7.5 19.5,7.5" fill="none" stroke="{gold}" stroke-width="1.5"/>'
        '<line x1="12" y1="11.5" x2="12" y2="17.5" stroke="{gold}" stroke-width="1.7"/>'
        '<line x1="9" y1="14.5" x2="15" y2="14.5" stroke="{gold}" stroke-width="1.7"/>'
    ),
    "print": (
        '<rect x="6.5" y="2.5" width="11" height="5.5" fill="{tint_violet}" stroke="{violet}" stroke-width="1.5"/>'
        '<polygon points="3,8 21,8 21,16.5 18.5,18 5.5,18 3,16.5" fill="{surface}" stroke="{primary}" stroke-width="1.8"/>'
        '<rect x="6.5" y="13.5" width="11" height="8" fill="{surface}" stroke="{gold}" stroke-width="1.5"/>'
        '<line x1="9" y1="17" x2="15" y2="17" stroke="{primary}" stroke-width="1.3"/>'
        '<circle cx="17.5" cy="11" r="1" fill="{gold}"/>'
    ),
    "pdf": (
        '<polygon points="4.5,2.5 15,2.5 19.5,7 19.5,21.5 4.5,21.5" fill="{surface}" stroke="{primary}" stroke-width="1.7"/>'
        '<polyline points="14.5,2.5 14.5,7.5 19.5,7.5" fill="none" stroke="{gold}" stroke-width="1.4"/>'
        '<rect x="2.5" y="11" width="19" height="7" fill="{tint_gold}" stroke="{gold}" stroke-width="1.4"/>'
        '<text x="12" y="16.4" text-anchor="middle" font-family="DejaVu Sans Mono, monospace" font-size="5.8" font-weight="bold" fill="{gold}">PDF</text>'
    ),
    "undo": (
        '<polyline points="19,19.5 19,12 15.5,8.5 5.5,8.5" fill="none" stroke="{primary}" stroke-width="2.1"/>'
        '<polyline points="10,4.2 4.5,8.5 10,12.8" fill="none" stroke="{gold}" stroke-width="2.1"/>'
        '<circle cx="19" cy="19.5" r="1.4" fill="{gold}"/>'
    ),
    "redo": (
        '<polyline points="5,19.5 5,12 8.5,8.5 18.5,8.5" fill="none" stroke="{primary}" stroke-width="2.1"/>'
        '<polyline points="14,4.2 19.5,8.5 14,12.8" fill="none" stroke="{gold}" stroke-width="2.1"/>'
        '<circle cx="5" cy="19.5" r="1.4" fill="{gold}"/>'
    ),
    "cut": (
        '<circle cx="6.5" cy="17.5" r="2.8" fill="{tint_violet}" stroke="{gold}" stroke-width="1.6"/>'
        '<circle cx="17.5" cy="17.5" r="2.8" fill="{tint_violet}" stroke="{gold}" stroke-width="1.6"/>'
        '<line x1="8.4" y1="15.3" x2="17" y2="3.5" stroke="{primary}" stroke-width="1.8"/>'
        '<line x1="15.6" y1="15.3" x2="7" y2="3.5" stroke="{primary}" stroke-width="1.8"/>'
        '<circle cx="12" cy="10.4" r="1.2" fill="{gold}"/>'
    ),
    "copy": (
        '<polygon points="3,3.5 12,3.5 15.5,7 15.5,17 3,17" fill="{surface}" stroke="{violet}" stroke-width="1.6"/>'
        '<polygon points="8.5,7.5 17.5,7.5 21,11 21,21 8.5,21" fill="{surface}" stroke="{primary}" stroke-width="1.7"/>'
        '<polyline points="17,7.5 17,11.5 21,11.5" fill="none" stroke="{gold}" stroke-width="1.4"/>'
        '<line x1="11.5" y1="14" x2="18" y2="14" stroke="{gold}" stroke-width="1.4"/>'
        '<line x1="11.5" y1="17.5" x2="16" y2="17.5" stroke="{primary}" stroke-width="1.3"/>'
    ),
    "paste": (
        '<polygon points="4.5,5.5 19.5,5.5 19.5,19 17,21.5 4.5,21.5" fill="{surface}" stroke="{primary}" stroke-width="1.7"/>'
        '<rect x="8.5" y="2.5" width="7" height="4.8" fill="{surface}" stroke="{gold}" stroke-width="1.6"/>'
        '<line x1="8" y1="11.5" x2="16" y2="11.5" stroke="{gold}" stroke-width="1.5"/>'
        '<line x1="8" y1="15" x2="16" y2="15" stroke="{primary}" stroke-width="1.4"/>'
        '<line x1="8" y1="18.2" x2="13.5" y2="18.2" stroke="{primary}" stroke-width="1.4"/>'
    ),
    "bold": (
        '<polygon points="4,3 20,3 20,18.5 17.5,21 4,21" fill="{surface}" stroke="{violet}" stroke-width="1.4"/>'
        '<text x="12" y="16.5" text-anchor="middle" font-family="DejaVu Sans Mono, monospace" font-size="14.5" font-weight="bold" fill="{gold}">B</text>'
        '<line x1="7" y1="18.5" x2="17" y2="18.5" stroke="{primary}" stroke-width="1.4"/>'
    ),
    "italic": (
        '<polygon points="4,3 20,3 20,18.5 17.5,21 4,21" fill="{surface}" stroke="{violet}" stroke-width="1.4"/>'
        '<line x1="10" y1="6.5" x2="16.5" y2="6.5" stroke="{gold}" stroke-width="1.8"/>'
        '<line x1="13.3" y1="6.5" x2="10.7" y2="16.5" stroke="{primary}" stroke-width="2.0"/>'
        '<line x1="7.5" y1="16.5" x2="14" y2="16.5" stroke="{gold}" stroke-width="1.8"/>'
    ),
    "underline": (
        '<polygon points="4,3 20,3 20,18.5 17.5,21 4,21" fill="{surface}" stroke="{violet}" stroke-width="1.4"/>'
        '<path d="M8,6.2 L8,11.5 C8,14 9.8,15.5 12,15.5 C14.2,15.5 16,14 16,11.5 L16,6.2" stroke="{primary}" stroke-width="1.9"/>'
        '<line x1="7" y1="18.2" x2="17" y2="18.2" stroke="{gold}" stroke-width="2.0"/>'
    ),
    "strikeout": (
        '<text x="12" y="17.5" text-anchor="middle" font-family="DejaVu Sans Mono, monospace" font-size="16" font-weight="bold" fill="{primary}">S</text>'
        '<line x1="3.5" y1="12" x2="20.5" y2="12" stroke="{gold}" stroke-width="2.0"/>'
    ),
    "alignleft": (
        '<line x1="3.5" y1="5.5" x2="20.5" y2="5.5" stroke="{primary}" stroke-width="1.9"/>'
        '<line x1="3.5" y1="10" x2="14.5" y2="10" stroke="{gold}" stroke-width="1.9"/>'
        '<line x1="3.5" y1="14.5" x2="19" y2="14.5" stroke="{primary}" stroke-width="1.9"/>'
        '<line x1="3.5" y1="19" x2="12" y2="19" stroke="{violet}" stroke-width="1.9"/>'
    ),
    "aligncenter": (
        '<line x1="3.5" y1="5.5" x2="20.5" y2="5.5" stroke="{primary}" stroke-width="1.9"/>'
        '<line x1="6.5" y1="10" x2="17.5" y2="10" stroke="{gold}" stroke-width="1.9"/>'
        '<line x1="4.5" y1="14.5" x2="19.5" y2="14.5" stroke="{primary}" stroke-width="1.9"/>'
        '<line x1="8" y1="19" x2="16" y2="19" stroke="{violet}" stroke-width="1.9"/>'
    ),
    "alignright": (
        '<line x1="3.5" y1="5.5" x2="20.5" y2="5.5" stroke="{primary}" stroke-width="1.9"/>'
        '<line x1="9.5" y1="10" x2="20.5" y2="10" stroke="{gold}" stroke-width="1.9"/>'
        '<line x1="5" y1="14.5" x2="20.5" y2="14.5" stroke="{primary}" stroke-width="1.9"/>'
        '<line x1="12" y1="19" x2="20.5" y2="19" stroke="{violet}" stroke-width="1.9"/>'
    ),
    "alignjustify": (
        '<line x1="3.5" y1="5.5" x2="20.5" y2="5.5" stroke="{primary}" stroke-width="1.9"/>'
        '<line x1="3.5" y1="10" x2="20.5" y2="10" stroke="{gold}" stroke-width="1.9"/>'
        '<line x1="3.5" y1="14.5" x2="20.5" y2="14.5" stroke="{primary}" stroke-width="1.9"/>'
        '<line x1="3.5" y1="19" x2="20.5" y2="19" stroke="{violet}" stroke-width="1.9"/>'
    ),
    "bulletlist": (
        '<rect x="3" y="4.5" width="3" height="3" fill="{gold}"/>'
        '<rect x="3" y="10.5" width="3" height="3" fill="{gold}"/>'
        '<rect x="3" y="16.5" width="3" height="3" fill="{gold}"/>'
        '<line x1="9" y1="6" x2="21" y2="6" stroke="{primary}" stroke-width="1.9"/>'
        '<line x1="9" y1="12" x2="21" y2="12" stroke="{primary}" stroke-width="1.9"/>'
        '<line x1="9" y1="18" x2="18" y2="18" stroke="{violet}" stroke-width="1.9"/>'
    ),
    "numberlist": (
        '<text x="4.5" y="7.8" text-anchor="middle" font-family="DejaVu Sans Mono, monospace" font-size="6.2" font-weight="bold" fill="{gold}">1</text>'
        '<text x="4.5" y="13.8" text-anchor="middle" font-family="DejaVu Sans Mono, monospace" font-size="6.2" font-weight="bold" fill="{gold}">2</text>'
        '<text x="4.5" y="19.8" text-anchor="middle" font-family="DejaVu Sans Mono, monospace" font-size="6.2" font-weight="bold" fill="{gold}">3</text>'
        '<line x1="9" y1="6" x2="21" y2="6" stroke="{primary}" stroke-width="1.9"/>'
        '<line x1="9" y1="12" x2="21" y2="12" stroke="{primary}" stroke-width="1.9"/>'
        '<line x1="9" y1="18" x2="18" y2="18" stroke="{violet}" stroke-width="1.9"/>'
    ),
    "table": (
        '<rect x="3" y="3.5" width="18" height="17" fill="{surface}" stroke="{primary}" stroke-width="1.7"/>'
        '<rect x="3" y="3.5" width="18" height="4.8" fill="{tint_gold}" stroke="{gold}" stroke-width="1.4"/>'
        '<line x1="9" y1="8.3" x2="9" y2="20.5" stroke="{violet}" stroke-width="1.3"/>'
        '<line x1="15" y1="8.3" x2="15" y2="20.5" stroke="{violet}" stroke-width="1.3"/>'
        '<line x1="3" y1="14.2" x2="21" y2="14.2" stroke="{violet}" stroke-width="1.3"/>'
    ),
    "image": (
        '<polygon points="3,4 19,4 21,6 21,20 3,20" fill="{surface}" stroke="{primary}" stroke-width="1.7"/>'
        '<polygon points="4.5,18.5 9.5,12 13,16 15.5,13 19.5,18.5" fill="{tint_teal}" stroke="{primary}" stroke-width="1.4"/>'
        '<circle cx="15.5" cy="8.5" r="2" fill="{gold}"/>'
    ),
    "chart": (
        '<line x1="2.5" y1="20.5" x2="21.5" y2="20.5" stroke="{primary}" stroke-width="1.7"/>'
        '<rect x="4" y="12.5" width="4" height="8" fill="{tint_violet}" stroke="{primary}" stroke-width="1.4"/>'
        '<rect x="10" y="6.2" width="4" height="14.3" fill="{tint_gold}" stroke="{gold}" stroke-width="1.5"/>'
        '<rect x="16" y="9.8" width="4" height="10.7" fill="{tint_teal}" stroke="{primary}" stroke-width="1.4"/>'
        '<circle cx="12" cy="3.5" r="1.4" fill="{gold}"/>'
    ),
    "shape": (
        '<polygon points="4,19 10,6 16,19" fill="{tint_teal}" stroke="{primary}" stroke-width="1.6"/>'
        '<circle cx="16.5" cy="8.5" r="4.2" fill="{tint_gold}" stroke="{gold}" stroke-width="1.6"/>'
    ),
    "link": (
        '<path d="M9.5,14.5 L14.5,9.5" stroke="{gold}" stroke-width="1.9"/>'
        '<polygon points="4,14 9,9 12,12 7,17" fill="{surface}" stroke="{primary}" stroke-width="1.7"/>'
        '<polygon points="12,12 17,7 20,10 15,15" fill="{surface}" stroke="{violet}" stroke-width="1.7"/>'
    ),
    "comment": (
        '<polygon points="3,4 21,4 21,16 12,16 7,20.5 7,16 3,16" fill="{surface}" stroke="{primary}" stroke-width="1.7"/>'
        '<line x1="7" y1="8.8" x2="17" y2="8.8" stroke="{gold}" stroke-width="1.6"/>'
        '<line x1="7" y1="12.4" x2="13.5" y2="12.4" stroke="{violet}" stroke-width="1.5"/>'
    ),
    "find": (
        '<circle cx="10.2" cy="10.2" r="6" fill="{tint_teal}" stroke="{primary}" stroke-width="1.8"/>'
        '<line x1="14.6" y1="14.6" x2="20.5" y2="20.5" stroke="{gold}" stroke-width="2.2"/>'
        '<line x1="7.8" y1="8.6" x2="11.2" y2="8.6" stroke="{gold}" stroke-width="1.3"/>'
    ),
    "zoom": (
        '<circle cx="10.2" cy="10.2" r="6" fill="{surface}" stroke="{primary}" stroke-width="1.8"/>'
        '<line x1="14.6" y1="14.6" x2="20.5" y2="20.5" stroke="{violet}" stroke-width="2.2"/>'
        '<line x1="10.2" y1="7.4" x2="10.2" y2="13" stroke="{gold}" stroke-width="1.6"/>'
        '<line x1="7.4" y1="10.2" x2="13" y2="10.2" stroke="{gold}" stroke-width="1.6"/>'
    ),
    "play": (
        '<polygon points="5.5,3.5 20.5,12 5.5,20.5" fill="{tint_teal}" stroke="{primary}" stroke-width="1.9"/>'
        '<line x1="5.5" y1="3.5" x2="5.5" y2="20.5" stroke="{gold}" stroke-width="2.0"/>'
    ),
    "pause": (
        '<rect x="5.5" y="4" width="4.8" height="16" fill="{tint_teal}" stroke="{primary}" stroke-width="1.8"/>'
        '<rect x="13.7" y="4" width="4.8" height="16" fill="{tint_gold}" stroke="{gold}" stroke-width="1.8"/>'
    ),
    "stop": (
        '<polygon points="5,5 17,5 19,7 19,19 7,19 5,17" fill="{tint_gold}" stroke="{gold}" stroke-width="1.9"/>'
        '<rect x="9" y="9" width="6" height="6" fill="{primary}" fill-opacity="0.35" stroke="{primary}" stroke-width="1.3"/>'
    ),
    "brush": (
        '<polygon points="15.5,3 20.5,8 12,16.5 7,11.5" fill="{tint_violet}" stroke="{violet}" stroke-width="1.5"/>'
        '<polygon points="7,11.5 12,16.5 7.5,21 3,21 3,16.5" fill="{tint_gold}" stroke="{gold}" stroke-width="1.5"/>'
    ),
}

ALIASES = {
    "filesave": "save",
    "reel-save": "save",
    "saveas": "saveas",
    "filesaveas": "saveas",
    "fileopen": "open",
    "reel-open": "open",
    "filenew": "new",
    "newdoc": "new",
    "addtext": "new",
    "print": "print",
    "printpreview": "print",
    "exportdirecttopdf": "pdf",
    "exportpdf": "pdf",
    "editundo": "undo",
    "reel-undo": "undo",
    "editredo": "redo",
    "reel-redo": "redo",
    "editcut": "cut",
    "reel-cut": "cut",
    "editcopy": "copy",
    "editpaste": "paste",
    "leftpara": "alignleft",
    "alignleft": "alignleft",
    "centerpara": "aligncenter",
    "alignhorizontalcenter": "aligncenter",
    "rightpara": "alignright",
    "justifypara": "alignjustify",
    "defaultbullet": "bulletlist",
    "defaultnumbering": "numberlist",
    "inserttable": "table",
    "insertgraphic": "image",
    "insertimage": "image",
    "insertchart": "chart",
    "insertobjectchart": "chart",
    "insertshape": "shape",
    "basicshapes": "shape",
    "inserthyperlink": "link",
    "hyperlink": "link",
    "hyperlinkdialog": "link",
    "insertannotation": "comment",
    "comment": "comment",
    "searchdialog": "find",
    "find": "find",
    "zoom": "zoom",
    "zoomtool": "zoom",
    "presentation": "play",
    "reel-play": "play",
    "reel-pause": "pause",
    "reel-stop": "stop",
    "reel-export": "pdf",
    "formatpaintbrush": "brush",
}


def hero_svg(base, dark=False):
    """Tier 2: return custom chamfered Option A SVG for a command, or None."""
    if not ENABLED:
        return None
    b = re.sub(r"^cmd/(lc|sc)_", "", (base or "").replace(".uno:", "").lower())
    b = ALIASES.get(b, b)
    body = _HERO_BODIES.get(b)
    if not body:
        return None
    pal = DARK_PAL if dark else LIGHT_PAL
    return _wrap(body.format(**pal))
