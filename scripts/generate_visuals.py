#!/usr/bin/env python3
"""
Orion Visual Architecture & Animation Generator (100% Self-Contained)

Generates all publication-grade repository visuals from scratch using only
Python 3 stdlib + Pillow (PIL):
  - 6 Architecture Diagrams as both Vector SVGs and editable Excalidraw v2 JSONs
    in `docs/diagrams/`
  - 4 Supersampled (2x LANCZOS) Animated GIFs in `docs/diagrams/animated/`

Run from anywhere:
    python3 scripts/generate_visuals.py
"""

import json
import math
import os
import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DIAG_DIR = ROOT / "docs" / "diagrams"
ANIM_DIR = DIAG_DIR / "animated"
REPO_URL = "https://github.com/samarthmahendraneu/Orion"

# =============================================================================
# SHARED EDITORIAL PALETTE (Light-First Apple HIG / O'Reilly)
# =============================================================================
PALETTE = {
    "bg": "#ffffff",
    "banner_bg": "#fbfbfd",
    "border": "#e5e7eb",
    "ink": "#1d1d1f",
    "muted": "#6e6e73",
    "slate": "#475569",
    "crimson": "#b83b28",
    "blue": "#0071e3",
    "sky": "#0284c7",
    "emerald": "#15803d",
    "amber": "#b45309",
    "violet": "#6d28d9",
    "red": "#dc2626",
}

RGB = {
    "bg": (255, 255, 255),
    "banner_bg": (251, 251, 253),
    "border": (229, 231, 235),
    "ink": (29, 29, 31),
    "muted": (110, 110, 115),
    "slate": (71, 85, 105),
    "crimson": (184, 59, 40),
    "blue": (0, 113, 227),
    "sky": (2, 132, 199),
    "emerald": (21, 128, 61),
    "amber": (180, 83, 9),
    "violet": (109, 40, 217),
    "red": (220, 38, 38),
}


def esc_xml(s: str) -> str:
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


# =============================================================================
# PART 1: EXCALIDRAW v2 BUILDER (Multi-Primitive Grouped Domain Stamps)
# =============================================================================
class ExcalidrawDoc:
    def __init__(self, name: str, source_url: str = REPO_URL, width: int = 1280, height: int = 740):
        self.name = name
        self.source_url = source_url
        self.width = width
        self.height = height
        self.elements = []
        self._rng = random.Random(hash(name) & 0xFFFFFFFF)
        self._id_counter = 0

    def _next_id(self, prefix="el"):
        self._id_counter += 1
        return f"{prefix}_{self._id_counter:04d}"

    def _base(self, typ, x, y, w, h, stroke="#1d1d1f", bg="transparent",
              fill_style="solid", sw=2, ss="solid", rough=1, opacity=100,
              roundness=None, groups=None):
        return {
            "id": self._next_id(typ[:3]),
            "type": typ,
            "x": round(x, 1),
            "y": round(y, 1),
            "width": round(max(w, 1), 1),
            "height": round(max(h, 1), 1),
            "angle": 0,
            "strokeColor": stroke,
            "backgroundColor": bg,
            "fillStyle": fill_style,
            "strokeWidth": sw,
            "strokeStyle": ss,
            "roughness": rough,
            "opacity": opacity,
            "groupIds": list(groups) if groups else [],
            "frameId": None,
            "roundness": roundness,
            "seed": self._rng.randint(1, 2_000_000_000),
            "version": 1,
            "versionNonce": self._rng.randint(1, 2_000_000_000),
            "isDeleted": False,
            "boundElements": None,
            "updated": 1765000000000,
            "link": None,
            "locked": False,
        }

    def rect(self, x, y, w, h, stroke="#1d1d1f", bg="transparent", fill_style="solid",
             sw=2, ss="solid", rough=1, rounded=True, opacity=100, groups=None):
        el = self._base("rectangle", x, y, w, h, stroke, bg, fill_style, sw, ss, rough,
                        opacity, {"type": 3} if rounded else None, groups)
        self.elements.append(el)
        return el

    def ellipse(self, x, y, w, h, stroke="#1d1d1f", bg="transparent", fill_style="solid",
                sw=2, ss="solid", rough=1, opacity=100, groups=None):
        el = self._base("ellipse", x, y, w, h, stroke, bg, fill_style, sw, ss, rough,
                        opacity, {"type": 2}, groups)
        self.elements.append(el)
        return el

    def polygon(self, pts, stroke="#1d1d1f", bg="transparent", fill_style="solid",
                sw=2, ss="solid", rough=1, opacity=100, groups=None, closed=True):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x0, y0 = min(xs), min(ys)
        w, h = max(xs) - x0, max(ys) - y0
        rel = [[round(p[0] - x0, 1), round(p[1] - y0, 1)] for p in pts]
        if closed and rel[0] != rel[-1]:
            rel.append(rel[0])
        el = self._base("line", x0, y0, max(w, 1), max(h, 1), stroke, bg, fill_style,
                        sw, ss, rough, opacity, None, groups)
        el["points"] = rel
        el["lastCommittedPoint"] = None
        el["startBinding"] = None
        el["endBinding"] = None
        el["startArrowhead"] = None
        el["endArrowhead"] = None
        self.elements.append(el)
        return el

    def text(self, x, y, content, size=14, color="#1d1d1f", align="left", font=2, groups=None):
        lines = str(content).split("\n")
        max_len = max((len(l) for l in lines), default=1)
        w = max(max_len * size * 0.58, 24)
        h = len(lines) * size * 1.3
        el = self._base("text", x, y, w, h, color, "transparent", "solid", 1, "solid",
                        0, 100, None, groups)
        el["text"] = str(content)
        el["fontSize"] = size
        el["fontFamily"] = font
        el["textAlign"] = align
        el["verticalAlign"] = "top"
        el["containerId"] = None
        el["originalText"] = str(content)
        el["lineHeight"] = 1.25
        self.elements.append(el)
        return el

    def arrow(self, pts, stroke="#0071e3", sw=2.2, ss="solid", start_head=None,
              end_head="arrow", label=None, label_color=None, rough=1, lx=None, ly=None):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x0, y0 = pts[0][0], pts[0][1]
        rel = [[round(p[0] - x0, 1), round(p[1] - y0, 1)] for p in pts]
        el = self._base("arrow", x0, y0, max(max(xs) - min(xs), 1), max(max(ys) - min(ys), 1),
                        stroke, "transparent", "solid", sw, ss, rough, 100, {"type": 2}, None)
        el["points"] = rel
        el["lastCommittedPoint"] = None
        el["startBinding"] = None
        el["endBinding"] = None
        el["startArrowhead"] = start_head
        el["endArrowhead"] = end_head
        self.elements.append(el)
        if label:
            mx = lx if lx is not None else (pts[0][0] + pts[-1][0]) / 2
            my = ly if ly is not None else (pts[0][1] + pts[-1][1]) / 2 - 18
            self.text(mx - len(label) * 3.5, my, label, size=11.5, color=label_color or stroke, font=3)
        return el

    def title_banner(self, title, subtitle, accent="#b83b28"):
        self.rect(20, 16, self.width - 40, 64, stroke="#e2e4ea", bg="#fbfbfd", sw=1.5, rough=0)
        self.rect(20, 16, 6, 64, stroke=accent, bg=accent, sw=1, rough=0, rounded=False)
        self.text(42, 26, title, size=19, color="#1d1d1f", font=2)
        self.text(42, 54, subtitle, size=12, color="#6e6e73", font=2)

    def zone(self, x, y, w, h, title, color="#475569", bg="#f8fafc", dashed=True):
        self.rect(x, y, w, h, stroke=color, bg=bg, sw=1.5, ss="dashed" if dashed else "solid", rough=0)
        self.text(x + 14, y + 10, title.upper(), size=11, color=color, font=2)

    def card(self, x, y, w, h, title, lines, accent="#0071e3", bg="#ffffff"):
        g = [self._next_id("grp_card")]
        self.rect(x, y, w, h, stroke="#cbd5e1", bg=bg, sw=1.5, rough=0, groups=g)
        self.rect(x, y, w, 5, stroke=accent, bg=accent, sw=1, rough=0, rounded=False, groups=g)
        self.text(x + 12, y + 12, title, size=12.5, color=accent, font=2, groups=g)
        if lines:
            self.text(x + 12, y + 34, "\n".join(lines), size=10.5, color="#374151", font=3, groups=g)

    def laptop(self, x, y, label, sub="", accent="#0071e3"):
        g = [self._next_id("grp_lap")]
        self.rect(x + 14, y, 120, 74, stroke="#5a6270", bg="#d8dce3", sw=2, groups=g)
        self.rect(x + 20, y + 6, 108, 62, stroke="#2d3340", bg="#151924", sw=1.5, groups=g)
        self.rect(x + 26, y + 14, 30, 46, stroke=accent, bg=accent, sw=1, opacity=75, groups=g)
        self.rect(x + 62, y + 14, 58, 18, stroke="#94a3b8", bg="#263044", sw=1, groups=g)
        self.rect(x + 62, y + 38, 58, 22, stroke="#94a3b8", bg="#1f2937", sw=1, groups=g)
        self.polygon([(x + 10, y + 75), (x + 138, y + 75), (x + 150, y + 95), (x - 2, y + 95)],
                     stroke="#5a6270", bg="#d8dce3", sw=2, groups=g)
        self.text(x + 8, y + 102, label, size=12.5, color="#1d1d1f", font=2, groups=g)
        if sub:
            self.text(x + 8, y + 120, sub, size=10, color="#6e6e73", font=3, groups=g)

    def server_rack(self, x, y, label, sub="", accent="#15803d", fault_slot=None):
        g = [self._next_id("grp_srv")]
        self.rect(x, y, 112, 96, stroke="#334155", bg="#475569", sw=2, groups=g)
        for i in range(4):
            by = y + 9 + i * 20
            fault = (fault_slot == i)
            self.rect(x + 10, by, 72, 14, stroke="#ef4444" if fault else "#94a3b8",
                      bg="#7f1d1d" if fault else "#1e293b", sw=1.2, rough=0, groups=g)
            led = "#ef4444" if fault else "#22c55e"
            self.ellipse(x + 90, by + 3, 9, 9, stroke=led, bg=led, sw=1, rough=0, groups=g)
        self.text(x + 2, y + 104, label, size=12.5, color="#1d1d1f", font=2, groups=g)
        if sub:
            self.text(x + 2, y + 122, sub, size=10, color="#6e6e73", font=3, groups=g)

    def database(self, x, y, label, sub="", accent="#b45309", bg="#fef3c7"):
        g = [self._next_id("grp_db")]
        self.rect(x, y + 14, 104, 64, stroke=accent, bg=bg, sw=2, rounded=False, groups=g)
        self.ellipse(x, y, 104, 26, stroke=accent, bg="#ffffff", sw=2, groups=g)
        self.ellipse(x, y + 64, 104, 24, stroke=accent, bg=bg, sw=2, groups=g)
        self.polygon([(x + 6, y + 36), (x + 98, y + 36)], stroke=accent, sw=1.2, closed=False, groups=g)
        self.polygon([(x + 6, y + 54), (x + 98, y + 54)], stroke=accent, sw=1.2, closed=False, groups=g)
        self.text(x + 4, y + 94, label, size=12.5, color="#1d1d1f", font=2, groups=g)
        if sub:
            self.text(x + 4, y + 112, sub, size=10, color="#6e6e73", font=3, groups=g)

    def worker_blade(self, x, y, w, h, title, lines, accent="#15803d", fault=False):
        g = [self._next_id("grp_wrk")]
        st = "#dc2626" if fault else accent
        bg = "#fef2f2" if fault else "#ffffff"
        self.rect(x, y, w, h, stroke=st, bg=bg, sw=1.6, rough=0, groups=g)
        self.rect(x, y, 8, h, stroke=st, bg=st, sw=1, rough=0, rounded=False, groups=g)
        led = "#ef4444" if fault else "#22c55e"
        self.ellipse(x + w - 20, y + 12, 10, 10, stroke=led, bg=led, sw=1, rough=0, groups=g)
        self.text(x + 18, y + 10, title, size=12, color=st, font=2, groups=g)
        if lines:
            self.text(x + 18, y + 32, "\n".join(lines), size=10, color="#374151", font=3, groups=g)

    def cpu_chip(self, x, y, label, sub="", accent="#0071e3"):
        g = [self._next_id("grp_cpu")]
        self.rect(x + 12, y + 12, 82, 82, stroke="#334155", bg="#1e293b", sw=2, groups=g)
        self.rect(x + 24, y + 24, 58, 58, stroke=accent, bg="#334155", sw=1.5, groups=g)
        for i in range(4):
            off = 20 + i * 19
            self.rect(x + off, y, 6, 12, stroke="#b45309", bg="#f59e0b", sw=1, rough=0, rounded=False, groups=g)
            self.rect(x + off, y + 94, 6, 12, stroke="#b45309", bg="#f59e0b", sw=1, rough=0, rounded=False, groups=g)
            self.rect(x, y + off, 12, 6, stroke="#b45309", bg="#f59e0b", sw=1, rough=0, rounded=False, groups=g)
            self.rect(x + 94, y + off, 12, 6, stroke="#b45309", bg="#f59e0b", sw=1, rough=0, rounded=False, groups=g)
        self.text(x + 4, y + 112, label, size=12.5, color="#1d1d1f", font=2, groups=g)
        if sub:
            self.text(x + 4, y + 130, sub, size=10, color="#6e6e73", font=3, groups=g)

    def queue_pipe(self, x, y, label, sub="", accent="#6d28d9"):
        g = [self._next_id("grp_q")]
        self.rect(x, y, 146, 52, stroke=accent, bg="#f5f3ff", sw=2, groups=g)
        for i in range(4):
            self.rect(x + 10 + i * 33, y + 10, 26, 32, stroke=accent, bg="#ddd6fe", sw=1.5, rough=0, groups=g)
        self.text(x + 4, y + 60, label, size=12, color="#1d1d1f", font=2, groups=g)
        if sub:
            self.text(x + 4, y + 78, sub, size=10, color="#6e6e73", font=3, groups=g)

    def hex_badge(self, cx, cy, r, label, stroke="#b45309", bg="#fef3c7"):
        g = [self._next_id("grp_hex")]
        pts = [(cx + r * math.cos(math.radians(60 * i - 30)),
                cy + r * math.sin(math.radians(60 * i - 30))) for i in range(6)]
        self.polygon(pts, stroke=stroke, bg=bg, sw=2, groups=g)
        self.text(cx - len(label) * 3.5, cy - 8, label, size=11, color=stroke, font=3, groups=g)

    def save(self, path: Path):
        payload = {
            "type": "excalidraw",
            "version": 2,
            "source": self.source_url,
            "elements": self.elements,
            "appState": {"gridSize": None, "viewBackgroundColor": "#ffffff"},
            "files": {},
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


# =============================================================================
# PART 2: PUBLICATION-GRADE VECTOR SVG RENDERER
# =============================================================================
SVG_DEFS = """  <defs>
    <style>
      .t-title { font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Helvetica Neue", Arial, sans-serif; font-weight: 700; fill: #1d1d1f; }
      .t-sub   { font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Helvetica Neue", Arial, sans-serif; font-weight: 400; fill: #6e6e73; }
      .t-lbl   { font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Helvetica Neue", Arial, sans-serif; font-weight: 600; fill: #1d1d1f; }
      .t-mono  { font-family: "SF Mono", Menlo, Consolas, monospace; font-weight: 500; }
      .t-pill  { font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", sans-serif; font-weight: 600; }
    </style>
    <filter id="cardShadow" x="-10%" y="-10%" width="125%" height="130%">
      <feDropShadow dx="0" dy="5" stdDeviation="7" flood-color="#0f172a" flood-opacity="0.08"/>
    </filter>
    <linearGradient id="aluGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#f1f3f7"/><stop offset="50%" stop-color="#dde1e8"/><stop offset="100%" stop-color="#c3c9d4"/>
    </linearGradient>
    <linearGradient id="rackGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#5a6577"/><stop offset="100%" stop-color="#2e3748"/>
    </linearGradient>
    <linearGradient id="screenGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#1c2438"/><stop offset="100%" stop-color="#0f1422"/>
    </linearGradient>
    <linearGradient id="amberGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#fde68a"/><stop offset="55%" stop-color="#f59e0b"/><stop offset="100%" stop-color="#b45309"/>
    </linearGradient>
    <linearGradient id="blueGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#bfdbfe"/><stop offset="55%" stop-color="#3b82f6"/><stop offset="100%" stop-color="#1d4ed8"/>
    </linearGradient>
    <linearGradient id="greenGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#bbf7d0"/><stop offset="55%" stop-color="#22c55e"/><stop offset="100%" stop-color="#15803d"/>
    </linearGradient>
    <linearGradient id="violetGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#e9d5ff"/><stop offset="55%" stop-color="#8b5cf6"/><stop offset="100%" stop-color="#5b21b6"/>
    </linearGradient>
    <linearGradient id="redGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#fecaca"/><stop offset="55%" stop-color="#ef4444"/><stop offset="100%" stop-color="#991b1b"/>
    </linearGradient>
    <linearGradient id="crimsonGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#fca5a5"/><stop offset="55%" stop-color="#dc2626"/><stop offset="100%" stop-color="#991b1b"/>
    </linearGradient>
    <marker id="arrBlue" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#0071e3"/></marker>
    <marker id="arrCrimson" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#b83b28"/></marker>
    <marker id="arrAmber" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#b45309"/></marker>
    <marker id="arrGreen" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#15803d"/></marker>
    <marker id="arrViolet" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#6d28d9"/></marker>
    <marker id="arrRed" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#dc2626"/></marker>
    <marker id="arrSlate" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse"><path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#475569"/></marker>
  </defs>"""


class RichSvg:
    def __init__(self, width=1280, height=740, title="", subtitle="", accent="#b83b28"):
        self.w = width
        self.h = height
        self.parts = []
        self.parts.append(
            f'<rect x="0" y="0" width="{width}" height="{height}" rx="16" '
            f'fill="#ffffff" stroke="#e5e7eb" stroke-width="1.5"/>'
        )
        if title:
            self.parts.append(
                f'<rect x="20" y="16" width="{width - 40}" height="64" rx="10" '
                f'fill="#fbfbfd" stroke="#ebedf2" stroke-width="1"/>'
            )
            self.parts.append(f'<rect x="20" y="16" width="5" height="64" rx="2.5" fill="{accent}"/>')
            self.parts.append(f'<text x="40" y="42" class="t-title" font-size="18">{esc_xml(title)}</text>')
            self.parts.append(f'<text x="40" y="64" class="t-sub" font-size="12">{esc_xml(subtitle)}</text>')

    def add(self, raw: str):
        self.parts.append(raw)

    def zone_box(self, x, y, w, h, title, color="#475569", bg="#f8fafc", dashed=True):
        dash = ' stroke-dasharray="6,5"' if dashed else ''
        self.add(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" '
            f'fill="{bg}" stroke="{color}" stroke-opacity="0.35" stroke-width="1.5"{dash}/>'
        )
        self.add(
            f'<text x="{x+14}" y="{y+22}" class="t-pill" font-size="10.5" '
            f'fill="{color}" letter-spacing="0.06em">{esc_xml(title.upper())}</text>'
        )

    def pill(self, x, y, text, color="#0071e3", bg="#e0f2fe", w=None):
        pw = w if w else max(len(text) * 7.2 + 22, 62)
        self.add(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{pw:.1f}" height="22" rx="11" '
            f'fill="{bg}" stroke="{color}" stroke-opacity="0.35" stroke-width="1"/>'
        )
        self.add(
            f'<text x="{x + pw/2:.1f}" y="{y + 15:.1f}" text-anchor="middle" '
            f'class="t-pill" font-size="10" fill="{color}">{esc_xml(text)}</text>'
        )

    def card(self, x, y, w, h, title, lines, accent="#0071e3", bg="#ffffff"):
        self.add(
            f'<g filter="url(#cardShadow)">'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{bg}" stroke="#e2e8f0" stroke-width="1.2"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="4" rx="2" fill="{accent}"/></g>'
        )
        self.add(f'<text x="{x+14}" y="{y+24}" class="t-lbl" font-size="12" fill="{accent}">{esc_xml(title)}</text>')
        for i, ln in enumerate(lines):
            self.add(f'<text x="{x+14}" y="{y+44 + i*17}" class="t-mono" font-size="10" fill="#374151">{esc_xml(ln)}</text>')

    def worker_blade(self, x, y, w, h, title, lines, accent="#15803d", fault=False, badge=None):
        st = "#dc2626" if fault else accent
        bg = "#fef2f2" if fault else "#ffffff"
        led = "#ef4444" if fault else "#22c55e"
        self.add(
            f'<g filter="url(#cardShadow)">'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="11" fill="{bg}" stroke="{st}" stroke-opacity="0.55" stroke-width="1.5"/>'
            f'<rect x="{x}" y="{y}" width="7" height="{h}" rx="3.5" fill="{st}"/>'
            f'<circle cx="{x + w - 18}" cy="{y + 18}" r="4.5" fill="{led}"/>'
            f'<circle cx="{x + w - 18}" cy="{y + 18}" r="8" fill="{led}" fill-opacity="0.22"/>'
            f'</g>'
        )
        self.add(f'<text x="{x+18}" y="{y+22}" class="t-lbl" font-size="12" fill="{st}">{esc_xml(title)}</text>')
        for i, ln in enumerate(lines):
            self.add(f'<text x="{x+18}" y="{y+42 + i*17}" class="t-mono" font-size="9.8" fill="#374151">{esc_xml(ln)}</text>')
        if badge:
            pw = max(len(badge[0]) * 7.2 + 22, 60)
            self.pill(x + w - pw - 34, y + 7, badge[0], badge[1], badge[2], w=pw)

    def laptop(self, x, y, label, sub="", accent="#0071e3", badge=None):
        s = [f'<g transform="translate({x},{y})" filter="url(#cardShadow)">']
        s.append('<rect x="12" y="0" width="120" height="74" rx="8" fill="url(#aluGrad)" stroke="#8e96a4" stroke-width="1.5"/>')
        s.append('<rect x="18" y="6" width="108" height="62" rx="4" fill="url(#screenGrad)"/>')
        s.append('<rect x="62" y="6" width="20" height="4" rx="2" fill="#0b0d14"/>')
        s.append('<rect x="24" y="15" width="24" height="46" rx="3" fill="#ffffff" fill-opacity="0.12"/>')
        s.append(f'<rect x="54" y="15" width="66" height="18" rx="3" fill="{accent}" fill-opacity="0.38"/>')
        s.append('<rect x="54" y="37" width="30" height="24" rx="3" fill="#ffffff" fill-opacity="0.10"/>')
        s.append('<rect x="90" y="37" width="30" height="24" rx="3" fill="#ffffff" fill-opacity="0.10"/>')
        s.append('<polygon points="10,75 134,75 148,95 -4,95" fill="url(#aluGrad)" stroke="#8e96a4" stroke-width="1.5" stroke-linejoin="round"/>')
        s.append('<polygon points="20,78 124,78 130,86 14,86" fill="#2d3340"/>')
        s.append('<rect x="57" y="88" width="30" height="5" rx="1.5" fill="#aeb6c4"/>')
        s.append('</g>')
        self.add("\n".join(s))
        self.add(f'<text x="{x+72}" y="{y+114}" text-anchor="middle" class="t-lbl" font-size="12">{esc_xml(label)}</text>')
        if sub:
            self.add(f'<text x="{x+72}" y="{y+130}" text-anchor="middle" class="t-mono" font-size="9.8" fill="#6e6e73">{esc_xml(sub)}</text>')
        if badge:
            self.pill(x + 30, y - 26, badge[0], badge[1], badge[2])

    def server_rack(self, x, y, label, sub="", fault_slot=None, badge=None):
        s = [f'<g transform="translate({x},{y})" filter="url(#cardShadow)">']
        s.append('<polygon points="10,-8 118,-8 110,0 0,0" fill="#64748b" stroke="#334155" stroke-width="1.2" stroke-linejoin="round"/>')
        s.append('<polygon points="110,0 118,-8 118,88 110,96" fill="#1e293b" stroke="#334155" stroke-width="1.2" stroke-linejoin="round"/>')
        s.append('<rect x="0" y="0" width="110" height="96" rx="7" fill="url(#rackGrad)" stroke="#334155" stroke-width="1.5"/>')
        for i in range(4):
            by = 9 + i * 20
            fault = (fault_slot == i)
            bfill = "#450a0a" if fault else "#111827"
            bstr = "#ef4444" if fault else "#64748b"
            led = "#ef4444" if fault else "#22c55e"
            s.append(f'<rect x="10" y="{by}" width="72" height="14" rx="3" fill="{bfill}" stroke="{bstr}" stroke-width="1.2"/>')
            s.append(f'<rect x="16" y="{by+4.5}" width="20" height="5" rx="1.5" fill="#334155"/>')
            for d in range(4):
                s.append(f'<circle cx="{48 + d*7}" cy="{by+7}" r="1.2" fill="#475569"/>')
            s.append(f'<circle cx="94" cy="{by+7}" r="3.4" fill="{led}"/>')
            s.append(f'<circle cx="94" cy="{by+7}" r="5.8" fill="{led}" fill-opacity="0.22"/>')
        s.append('</g>')
        self.add("\n".join(s))
        self.add(f'<text x="{x+56}" y="{y+114}" text-anchor="middle" class="t-lbl" font-size="12">{esc_xml(label)}</text>')
        if sub:
            self.add(f'<text x="{x+56}" y="{y+130}" text-anchor="middle" class="t-mono" font-size="9.8" fill="#6e6e73">{esc_xml(sub)}</text>')
        if badge:
            pw = max(len(badge[0]) * 7.2 + 22, 60)
            self.pill(x + 56 - pw / 2, y - 34, badge[0], badge[1], badge[2], w=pw)

    def database(self, x, y, label, sub="", accent="#b45309", fill_bg="#fffbeb", badge=None):
        s = [f'<g transform="translate({x},{y})" filter="url(#cardShadow)">']
        s.append(f'<path d="M 0 14 V 70 A 50 13 0 0 0 100 70 V 14 Z" fill="{fill_bg}" stroke="{accent}" stroke-width="1.8"/>')
        s.append(f'<ellipse cx="50" cy="14" rx="50" ry="13" fill="#ffffff" stroke="{accent}" stroke-width="1.8"/>')
        s.append(f'<path d="M 0 33 A 50 12 0 0 0 100 33" fill="none" stroke="{accent}" stroke-opacity="0.45" stroke-width="1.3"/>')
        s.append(f'<path d="M 0 51 A 50 12 0 0 0 100 51" fill="none" stroke="{accent}" stroke-opacity="0.45" stroke-width="1.3"/>')
        s.append('</g>')
        self.add("\n".join(s))
        self.add(f'<text x="{x+50}" y="{y+99}" text-anchor="middle" class="t-lbl" font-size="12">{esc_xml(label)}</text>')
        if sub:
            self.add(f'<text x="{x+50}" y="{y+115}" text-anchor="middle" class="t-mono" font-size="9.8" fill="#6e6e73">{esc_xml(sub)}</text>')
        if badge:
            pw = max(len(badge[0]) * 7.2 + 22, 60)
            self.pill(x + 50 - pw / 2, y - 28, badge[0], badge[1], badge[2], w=pw)

    def cpu_chip(self, x, y, label, sub="", accent="#0071e3", core_lbl="CORE", badge=None):
        s = [f'<g transform="translate({x},{y})" filter="url(#cardShadow)">']
        for i in range(4):
            off = 17 + i * 18
            s.append(f'<rect x="{off}" y="0" width="6" height="11" rx="1.5" fill="#d97706"/>')
            s.append(f'<rect x="{off}" y="87" width="6" height="11" rx="1.5" fill="#d97706"/>')
            s.append(f'<rect x="0" y="{off}" width="11" height="6" rx="1.5" fill="#d97706"/>')
            s.append(f'<rect x="87" y="{off}" width="11" height="6" rx="1.5" fill="#d97706"/>')
        s.append('<rect x="10" y="10" width="78" height="78" rx="11" fill="url(#rackGrad)" stroke="#1e293b" stroke-width="1.8"/>')
        s.append(f'<rect x="21" y="21" width="56" height="56" rx="7" fill="#0f172a" stroke="{accent}" stroke-width="1.8"/>')
        s.append(f'<text x="49" y="53" text-anchor="middle" class="t-mono" font-size="10.5" font-weight="700" fill="#e2e8f0">{esc_xml(core_lbl)}</text>')
        s.append('</g>')
        self.add("\n".join(s))
        self.add(f'<text x="{x+49}" y="{y+115}" text-anchor="middle" class="t-lbl" font-size="12">{esc_xml(label)}</text>')
        if sub:
            self.add(f'<text x="{x+49}" y="{y+131}" text-anchor="middle" class="t-mono" font-size="9.8" fill="#6e6e73">{esc_xml(sub)}</text>')
        if badge:
            pw = max(len(badge[0]) * 7.2 + 22, 60)
            self.pill(x + 49 - pw / 2, y - 26, badge[0], badge[1], badge[2], w=pw)

    def queue_pipe(self, x, y, label, sub="", accent="#6d28d9", items=("E1", "E2", "E3", "E4")):
        s = [f'<g transform="translate({x},{y})" filter="url(#cardShadow)">']
        s.append(f'<rect x="0" y="0" width="150" height="50" rx="12" fill="#faf5ff" stroke="{accent}" stroke-width="1.8"/>')
        for i, it in enumerate(items[:4]):
            bx = 10 + i * 34
            s.append(f'<rect x="{bx}" y="9" width="28" height="32" rx="6" fill="url(#violetGrad)" stroke="#4c1d95" stroke-width="1"/>')
            s.append(f'<text x="{bx+14}" y="29" text-anchor="middle" class="t-mono" font-size="9.5" fill="#ffffff">{esc_xml(it)}</text>')
        s.append('</g>')
        self.add("\n".join(s))
        self.add(f'<text x="{x+75}" y="{y+68}" text-anchor="middle" class="t-lbl" font-size="12">{esc_xml(label)}</text>')
        if sub:
            self.add(f'<text x="{x+75}" y="{y+84}" text-anchor="middle" class="t-mono" font-size="9.8" fill="#6e6e73">{esc_xml(sub)}</text>')

    def hex_badge(self, cx, cy, r, label, kind="amber"):
        fills = {
            "amber": ("url(#amberGrad)", "#92400e"),
            "blue": ("url(#blueGrad)", "#1e40af"),
            "green": ("url(#greenGrad)", "#166534"),
            "violet": ("url(#violetGrad)", "#4c1d95"),
            "red": ("url(#redGrad)", "#991b1b"),
            "crimson": ("url(#crimsonGrad)", "#991b1b"),
        }
        fill, st = fills[kind]
        pts = " ".join(
            f"{cx + r*math.cos(math.radians(60*i-30)):.1f},{cy + r*math.sin(math.radians(60*i-30)):.1f}"
            for i in range(6)
        )
        self.add(f'<polygon points="{pts}" fill="{fill}" stroke="{st}" stroke-width="1.5"/>')
        self.add(f'<text x="{cx}" y="{cy+4}" text-anchor="middle" class="t-mono" font-size="9.5" font-weight="700" fill="#ffffff">{esc_xml(label)}</text>')

    def arrow(self, d_path, color="#0071e3", marker="arrBlue", sw=2.2, dashed=False,
              both=False, label=None, lx=0, ly=0):
        dash = ' stroke-dasharray="6,4"' if dashed else ''
        mstart = f' marker-start="url(#{marker})"' if both else ''
        self.add(
            f'<path d="{d_path}" fill="none" stroke="{color}" stroke-width="{sw}"'
            f'{dash}{mstart} marker-end="url(#{marker})" stroke-linecap="round"/>'
        )
        if label:
            pw = max(len(label) * 7.2 + 22, 58)
            self.add(
                f'<rect x="{lx - pw/2:.1f}" y="{ly - 12:.1f}" width="{pw:.1f}" height="21" rx="10.5" '
                f'fill="#ffffff" stroke="{color}" stroke-opacity="0.42" stroke-width="1.1"/>'
            )
            self.add(
                f'<text x="{lx:.1f}" y="{ly+2:.1f}" text-anchor="middle" '
                f'class="t-mono" font-size="9.6" fill="{color}">{esc_xml(label)}</text>'
            )

    def save(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        out = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
            f'width="{self.w}" height="{self.h}">\n{SVG_DEFS}\n'
            + "\n".join(self.parts)
            + "\n</svg>\n"
        )
        path.write_text(out, encoding="utf-8")


# =============================================================================
# PART 3: 6 ARCHITECTURE DIAGRAMS (SVG + MATCHING EXCALIDRAW v2)
# =============================================================================
def build_01_system_architecture():
    stem = "01-system-architecture"
    title = "Orion — End-to-End Distributed Build & Task Execution Architecture"
    sub = "C++23 Dataflow Engine · 3-Replica Raft Control Plane · Merkle Action Cache & Streaming CAS · Sandboxed Worker Fleet"

    svg = RichSvg(1280, 740, title, sub, accent=PALETTE["crimson"])
    ex = ExcalidrawDoc(stem, REPO_URL, 1280, 740)
    ex.title_banner(title, sub, accent=PALETTE["crimson"])

    # Zones
    svg.zone_box(20, 96, 224, 424, "Client · orion_client", PALETTE["blue"], "#f0f9ff")
    ex.zone(20, 96, 224, 424, "Client · orion_client", PALETTE["blue"], "#f0f9ff")

    svg.zone_box(336, 96, 514, 424, "HA Control Plane · ./head :50050 (gRPC)", PALETTE["crimson"], "#fff7f6")
    ex.zone(336, 96, 514, 424, "HA Control Plane · ./head :50050 (gRPC)", PALETTE["crimson"], "#fff7f6")

    svg.zone_box(942, 96, 318, 424, "Worker Fleet · ./node :6001", PALETTE["emerald"], "#f0fdf4")
    ex.zone(942, 96, 318, 424, "Worker Fleet · ./node :6001", PALETTE["emerald"], "#f0fdf4")

    svg.zone_box(20, 544, 1240, 178, "Observability & Introspection Plane · HTTP :9090 & OTLP :4318", PALETTE["violet"], "#faf5ff")
    ex.zone(20, 544, 1240, 178, "Observability & Introspection Plane · HTTP :9090 & OTLP :4318", PALETTE["violet"], "#faf5ff")

    # Client layer
    svg.laptop(60, 152, "orion_client CLI", "Makefile -> DAGNode", accent=PALETTE["blue"],
               badge=("GLOBAL UPLIFT", PALETTE["blue"], "#e0f2fe"))
    ex.laptop(60, 152, "orion_client CLI", "Makefile -> DAGNode", accent=PALETTE["blue"])

    c_lines = [
        "1. Parse Makefile DAG",
        "2. SHA-256 leaf sources",
        "3. Upload .c/.h/.cpp/.hpp",
        "4. SubmitTask (gRPC)",
        "5. Poll GetTaskStatus",
        "6. Fetch final binary",
    ]
    svg.card(34, 312, 196, 192, "Build Orchestration", c_lines, accent=PALETTE["blue"])
    ex.card(34, 312, 196, 192, "Build Orchestration", c_lines, accent=PALETTE["blue"])

    # Control Plane top row
    svg.server_rack(358, 162, "head-0 (Leader)", "Raft + ClusterHead",
                    badge=("RAFT QUORUM", PALETTE["crimson"], "#fee2e2"))
    ex.server_rack(358, 162, "head-0 (Leader)", "Raft + ClusterHead", accent=PALETTE["crimson"])

    raft_lines = [
        "3-Replica StatefulSet",
        "Batch: 128 / 10ms wait",
        "AppendEntries (500ms)",
        "Election: 500-1000ms",
        "WhoIsLeader redirect",
    ]
    svg.card(494, 152, 194, 146, "RaftConsensus", raft_lines, accent=PALETTE["crimson"])
    ex.card(494, 152, 194, 146, "RaftConsensus", raft_lines, accent=PALETTE["crimson"])

    svg.database(716, 166, "CasStore + Cache", "./storage/cas",
                 accent=PALETTE["amber"], fill_bg="#fffbeb",
                 badge=("64KB STREAM", PALETTE["amber"], "#fef3c7"))
    ex.database(716, 166, "CasStore + Cache", "./storage/cas", accent=PALETTE["amber"], bg="#fef3c7")

    # Control Plane bottom row
    sched_lines = [
        "Plan-then-Dispatch (std::async)",
        "LatencyTracker: 2x med >= 1s",
        "Speculative clone + CancelTask",
        "SHA-256 canonical verification",
        "Retry: 3x jitter exp backoff",
        "DLQ + 120s hard/dep timeouts",
    ]
    svg.card(354, 316, 248, 188, "ClusterScheduler", sched_lines, accent=PALETTE["blue"])
    ex.card(354, 316, 248, 188, "ClusterScheduler", sched_lines, accent=PALETTE["blue"])

    reg_lines = [
        "NodeRegistry: O(1) Round-Robin",
        "Heartbeat TTL: 10s -> evict",
        "ActionCache: orion/v7 SHA-256",
        "CasService: Fetch / UploadBlob",
        "CAS sweep: 10s TTL/LRU/GC",
        "--standalone Raft bypass mode",
    ]
    svg.card(618, 316, 216, 188, "Registry & CAS Services", reg_lines, accent=PALETTE["amber"])
    ex.card(618, 316, 216, 188, "Registry & CAS Services", reg_lines, accent=PALETTE["amber"])

    # Worker Fleet
    w1_lines = [
        "WorkerPool -> sandboxes/node-1/w0",
        "Fetch input_map -> shell_execute",
        "Upload artifact -> ReportObject",
    ]
    w2_lines = [
        "Clean sandbox wipe per task",
        "FunctionRegistry: shell/add/id",
        "CancelTask abort + Heartbeat 2s",
    ]
    w3_lines = [
        "Auto-follows leader_address",
        "Sentinel: __ORION_TASK_FAILED__",
        "10x ReportObjectCreated retries",
    ]
    svg.worker_blade(958, 134, 286, 114, "node-1 · :6001 (Worker)", w1_lines, accent=PALETTE["emerald"])
    ex.worker_blade(958, 134, 286, 114, "node-1 · :6001 (Worker)", w1_lines, accent=PALETTE["emerald"])

    svg.worker_blade(958, 264, 286, 114, "node-2 · :6001 (Speculative)", w2_lines, accent=PALETTE["blue"])
    ex.worker_blade(958, 264, 286, 114, "node-2 · :6001 (Speculative)", w2_lines, accent=PALETTE["blue"])

    svg.worker_blade(958, 394, 286, 114, "node-3 · :6001 (Failover)", w3_lines, accent=PALETTE["emerald"])
    ex.worker_blade(958, 394, 286, 114, "node-3 · :6001 (Failover)", w3_lines, accent=PALETTE["emerald"])

    # Observability Plane
    obs_cards = [
        (38, 280, "HttpServer (:9090, BSD)", PALETTE["violet"], [
            "GET /metrics (Prometheus)",
            "GET /cluster (JSON state)",
            "GET /healthz (200 OK)",
            "16 lock-free atomic counters",
        ]),
        (344, 284, "Tracer & JSON Logger", PALETTE["blue"], [
            "128-bit tr-* / 64-bit sp-*",
            "Protobuf TraceContext flow",
            "Thread-local trace_id logs",
            "OtlpExporter: 10-span batch",
        ]),
        (654, 284, "OTel Collector (:4318)", PALETTE["amber"], [
            "POST /v1/traces & /v1/metrics",
            "Prometheus scrape on :8889",
            "Tempo OTLP gRPC on :4317",
            "Loki OTLP HTTP on :3100",
        ]),
        (964, 278, "Grafana Dashboard (:3000)", PALETTE["emerald"], [
            "Orion Cluster Dashboard (v2)",
            "Prom + Loki + Tempo sources",
            "Submitted vs Completed rate",
            "Cache ratio & online nodes",
        ]),
    ]
    for cx, cw, ct, cc, cl in obs_cards:
        svg.card(cx, 580, cw, 126, ct, cl, accent=cc)
        ex.card(cx, 580, cw, 126, ct, cl, accent=cc)

    # Arrows: Client <-> Control Plane (gutter x=244..336 -> center 290)
    svg.arrow("M 238 192 L 348 192", PALETTE["blue"], "arrBlue", label="SubmitTask", lx=290, ly=176)
    ex.arrow([(238, 192), (348, 192)], PALETTE["blue"], label="SubmitTask", lx=290, ly=172)

    svg.arrow("M 238 242 L 348 242", PALETTE["amber"], "arrAmber", both=True, label="CAS 64KB", lx=290, ly=260)
    ex.arrow([(238, 242), (348, 242)], PALETTE["amber"], start_head="arrow", label="CAS 64KB", lx=290, ly=254)

    # Control Plane <-> Worker Fleet (gutter x=850..942 -> center 896)
    svg.arrow("M 848 188 L 950 188", PALETTE["emerald"], "arrGreen", label="ExecuteTask", lx=896, ly=172)
    ex.arrow([(848, 188), (950, 188)], PALETTE["emerald"], label="ExecuteTask", lx=896, ly=168)

    svg.arrow("M 950 318 L 848 318", PALETTE["amber"], "arrAmber", both=True, label="Fetch/Put", lx=896, ly=302)
    ex.arrow([(950, 318), (848, 318)], PALETTE["amber"], start_head="arrow", label="Fetch/Put", lx=896, ly=298)

    svg.arrow("M 950 448 L 848 448", PALETTE["crimson"], "arrCrimson", dashed=True, label="Report/HB", lx=896, ly=432)
    ex.arrow([(950, 448), (848, 448)], PALETTE["crimson"], ss="dashed", label="Report/HB", lx=896, ly=428)

    # Control Plane / Workers -> Observability (gutter y=520..544)
    svg.arrow("M 480 510 L 480 572", PALETTE["violet"], "arrViolet", dashed=True, label="OTLP :4318", lx=548, ly=534)
    ex.arrow([(480, 510), (480, 572)], PALETTE["violet"], ss="dashed", label="OTLP :4318", lx=548, ly=530)

    svg.arrow("M 628 644 L 650 644", PALETTE["amber"], "arrAmber")
    ex.arrow([(628, 644), (650, 644)], PALETTE["amber"])
    svg.arrow("M 938 644 L 960 644", PALETTE["emerald"], "arrGreen")
    ex.arrow([(938, 644), (960, 644)], PALETTE["emerald"])

    svg.save(DIAG_DIR / f"{stem}.svg")
    ex.save(DIAG_DIR / f"{stem}.excalidraw")


def build_02_layered_core_runtime():
    stem = "02-layered-core-runtime"
    title = "Three-Tier Layered Runtime & Pluggable Transport Boundary"
    sub = "Network-agnostic Core Engine (src/core/) -> Local Runtime & Builder -> InProcess vs gRPC Multi-Process Isolation"

    svg = RichSvg(1280, 740, title, sub, accent=PALETTE["blue"])
    ex = ExcalidrawDoc(stem, REPO_URL, 1280, 740)
    ex.title_banner(title, sub, accent=PALETTE["blue"])

    # Tier 1: Core Engine
    svg.zone_box(24, 96, 390, 434, "Tier 1 · Core Dataflow Engine (src/core/)", PALETTE["blue"], "#f0f9ff")
    ex.zone(24, 96, 390, 434, "Tier 1 · Core Dataflow Engine (src/core/)", PALETTE["blue"], "#f0f9ff")

    t_lines = [
        "id, function_name, args[]",
        "deps: vector<ObjectRef>",
        "input_map: file -> sha256",
        "work: fn(args) -> std::any",
    ]
    svg.card(42, 134, 354, 114, "orion::Task & ObjectRef", t_lines, accent=PALETTE["blue"])
    ex.card(42, 134, 354, 114, "orion::Task & ObjectRef", t_lines, accent=PALETTE["blue"])

    svg.cpu_chip(52, 274, "Scheduler", "pending -> ready RR", accent=PALETTE["blue"], core_lbl="DAG")
    ex.cpu_chip(52, 274, "Scheduler", "pending -> ready RR", accent=PALETTE["blue"])

    svg.database(274, 278, "ObjectStore", "put / get_blocking", accent=PALETTE["amber"], fill_bg="#fffbeb")
    ex.database(274, 278, "ObjectStore", "put / get_blocking", accent=PALETTE["amber"], bg="#fef3c7")

    w_lines = [
        "Background std::thread per Worker",
        "Resolves deps via get_blocking()",
        "put() triggers on_put_callback_",
    ]
    svg.card(42, 424, 354, 90, "Worker Pool & GlobalObjectStore Hook", w_lines, accent=PALETTE["emerald"])
    ex.card(42, 424, 354, 90, "Worker Pool & GlobalObjectStore Hook", w_lines, accent=PALETTE["emerald"])

    # Tier 2: Local & Build Engine
    svg.zone_box(462, 96, 326, 434, "Tier 2 · Local & Build Engine", PALETTE["emerald"], "#f0fdf4")
    ex.zone(462, 96, 326, 434, "Tier 2 · Local & Build Engine", PALETTE["emerald"], "#f0fdf4")

    rt_lines = [
        "Owns ObjectStore + N Workers",
        "Wires store callback -> Scheduler",
        "submit(task) -> ObjectRef",
        "wait(ref) / get(ref) / shutdown()",
    ]
    svg.card(480, 134, 290, 122, "orion::Runtime (src/local/)", rt_lines, accent=PALETTE["emerald"])
    ex.card(480, 134, 290, 122, "orion::Runtime (src/local/)", rt_lines, accent=PALETTE["emerald"])

    b_lines = [
        "BuildTarget {name, sources, cxx}",
        "1. Fan-out compile_<src> -> .o",
        "2. Link task depends on all .o",
        "Template over Runtime or Cluster",
    ]
    svg.card(480, 276, 290, 122, "Builder<SchedulerType>", b_lines, accent=PALETTE["sky"])
    ex.card(480, 276, 290, 122, "Builder<SchedulerType>", b_lines, accent=PALETTE["sky"])

    ctx_lines = [
        "thread_local node_id attribution",
        "Single API across local & cluster",
    ]
    svg.card(480, 420, 290, 94, "Thread Context (context.cpp)", ctx_lines, accent=PALETTE["slate"])
    ex.card(480, 420, 290, 94, "Thread Context (context.cpp)", ctx_lines, accent=PALETTE["slate"])

    # Tier 3: Distributed Transport
    svg.zone_box(840, 96, 416, 434, "Tier 3 · Pluggable NodeClient (src/distributed/)", PALETTE["crimson"], "#fff7f6")
    ex.zone(840, 96, 416, 434, "Tier 3 · Pluggable NodeClient (src/distributed/)", PALETTE["crimson"], "#fff7f6")

    nc_lines = [
        "[[nodiscard]] bool submit_task(node_id, Task)",
        "bool cancel_task(node_id, task_id, reason)",
    ]
    svg.card(860, 134, 376, 86, "Abstract NodeClient Interface", nc_lines, accent=PALETTE["crimson"])
    ex.card(860, 134, 376, 86, "Abstract NodeClient Interface", nc_lines, accent=PALETTE["crimson"])

    inp_lines = [
        "In-process NodeRuntime* map (zero network)",
        "Single-binary cluster simulation & tests",
        "Caveat: std::system() shares OS proc lock",
    ]
    svg.worker_blade(860, 246, 376, 114, "InProcessNodeClient (Testing)", inp_lines,
                     accent=PALETTE["amber"], badge=("~0.95x LOCK", PALETTE["amber"], "#fef3c7"))
    ex.worker_blade(860, 246, 376, 114, "InProcessNodeClient (Testing)", inp_lines, accent=PALETTE["amber"])

    grpc_lines = [
        "Persistent per-node gRPC channel/stub cache",
        "ExecuteTask (5s) + CancelTask (2s) deadlines",
        "Drops dead stub on transport error for retry",
    ]
    svg.worker_blade(860, 386, 376, 120, "GrpcNodeClient (Production)", grpc_lines,
                     accent=PALETTE["emerald"], badge=("5.6x SCALING", PALETTE["emerald"], "#dcfce7"))
    ex.worker_blade(860, 386, 376, 120, "GrpcNodeClient (Production)", grpc_lines, accent=PALETTE["emerald"])

    # Bottom Engineering Finding Banner
    svg.zone_box(24, 554, 1232, 164, "Systems Design Finding · Process Isolation Benchmark (BENCHMARK.md)", PALETTE["slate"], "#f8fafc", dashed=False)
    ex.zone(24, 554, 1232, 164, "Systems Design Finding · Process Isolation Benchmark (BENCHMARK.md)", PALETTE["slate"], "#f8fafc", dashed=False)

    f1 = [
        "Single-process benchmark_test (8 threads)",
        "Concurrent std::system() hits macOS",
        "parent-process kernel memory lock -> ~0.95x",
    ]
    f2 = [
        "Wide DAG (compiler_wide_dag, 4 gRPC nodes)",
        "6.42s sequential -> 1.63s distributed",
        "3.94x speedup (74.6% wall-time cut)",
    ]
    f3 = [
        "Redis 7.x Core (114 tasks, 6 K8s nodes)",
        "10.74s (1-node) -> 1.92s (6-node)",
        "5.6x speedup · 93% parallel efficiency",
    ]
    svg.card(44, 590, 380, 112, "In-Process Contention", f1, accent=PALETTE["red"])
    ex.card(44, 590, 380, 112, "In-Process Contention", f1, accent=PALETTE["red"])

    svg.card(450, 590, 380, 112, "gRPC Multi-Process Isolation", f2, accent=PALETTE["blue"])
    ex.card(450, 590, 380, 112, "gRPC Multi-Process Isolation", f2, accent=PALETTE["blue"])

    svg.card(856, 590, 380, 112, "Real-World Redis 7.x Build", f3, accent=PALETTE["emerald"])
    ex.card(856, 590, 380, 112, "Real-World Redis 7.x Build", f3, accent=PALETTE["emerald"])

    # Connecting arrows
    svg.arrow("M 152 322 L 266 322", PALETTE["amber"], "arrAmber", both=True, label="on_put", lx=209, ly=304)
    ex.arrow([(152, 322), (266, 322)], PALETTE["amber"], start_head="arrow", label="on_put", lx=209, ly=300)

    svg.arrow("M 416 196 L 474 196", PALETTE["emerald"], "arrGreen")
    ex.arrow([(416, 196), (474, 196)], PALETTE["emerald"])

    svg.arrow("M 790 176 L 854 176", PALETTE["crimson"], "arrCrimson")
    ex.arrow([(790, 176), (854, 176)], PALETTE["crimson"])

    svg.arrow("M 1048 222 L 1048 242", PALETTE["amber"], "arrAmber")
    ex.arrow([(1048, 222), (1048, 242)], PALETTE["amber"])

    svg.arrow("M 1048 362 L 1048 382", PALETTE["emerald"], "arrGreen")
    ex.arrow([(1048, 362), (1048, 382)], PALETTE["emerald"])

    svg.save(DIAG_DIR / f"{stem}.svg")
    ex.save(DIAG_DIR / f"{stem}.excalidraw")


def build_03_merkle_cas_pipeline():
    stem = "03-merkle-cas-pipeline"
    title = "Merkle Action Cache, Global Context Uplift & Streaming CAS"
    sub = "Deterministic SHA-256 Action Fingerprinting (orion/v7) · 64 KB gRPC Blob Streaming · 3-Pass TTL / LRU / Blob GC"

    svg = RichSvg(1280, 740, title, sub, accent=PALETTE["amber"])
    ex = ExcalidrawDoc(stem, REPO_URL, 1280, 740)
    ex.title_banner(title, sub, accent=PALETTE["amber"])

    # Step 1: Client Uplift
    svg.zone_box(20, 96, 266, 392, "1 · Global Context Uplift", PALETTE["blue"], "#f0f9ff")
    ex.zone(20, 96, 266, 392, "1 · Global Context Uplift", PALETTE["blue"], "#f0f9ff")

    svg.laptop(76, 148, "orion_client", "Recursive dir scan", accent=PALETTE["blue"])
    ex.laptop(76, 148, "orion_client", "Recursive dir scan", accent=PALETTE["blue"])

    up_lines = [
        "Scans project source tree",
        "Uploads .c .h .cpp .hpp .o .a",
        "64 KB streaming BlobChunk",
        "Builds input_map[file]=sha256",
        "Prevents missing-header errs",
    ]
    svg.card(36, 298, 234, 172, "CasClient::upload_blob", up_lines, accent=PALETTE["blue"])
    ex.card(36, 298, 234, 172, "CasClient::upload_blob", up_lines, accent=PALETTE["blue"])

    # Step 2: ActionCache Fingerprint
    svg.zone_box(336, 96, 446, 392, "2 · Merkle Action Hash & Cache Lookup", PALETTE["amber"], "#fffbeb")
    ex.zone(336, 96, 446, 392, "2 · Merkle Action Hash & Cache Lookup", PALETTE["amber"], "#fffbeb")

    h_lines = [
        "SHA-256( \"orion/v7\" | function_name |",
        "         args[] | sorted(dep::hash) |",
        "         platform=\"darwin-arm64\" )",
    ]
    svg.card(356, 134, 406, 108, "ActionCache::compute_action_hash", h_lines, accent=PALETTE["amber"])
    ex.card(356, 134, 406, 108, "ActionCache::compute_action_hash", h_lines, accent=PALETTE["amber"])

    hit_lines = [
        "cas_.lookup_action(action_hash)",
        "Refreshes LRU last_write_time",
        "Skips Raft + Worker execution!",
        "Returns output_hash in TaskReply",
    ]
    svg.worker_blade(356, 266, 406, 102, "CACHE HIT · Instant Short-Circuit", hit_lines,
                     accent=PALETTE["emerald"], badge=("0ms EXEC", PALETTE["emerald"], "#dcfce7"))
    ex.worker_blade(356, 266, 406, 102, "CACHE HIT · Instant Short-Circuit", hit_lines, accent=PALETTE["emerald"])

    miss_lines = [
        "Replicates TaskSubmitted via Raft",
        "Records task_to_action_[task_id]",
        "Dispatches to sandboxed worker",
    ]
    svg.worker_blade(356, 386, 406, 86, "CACHE MISS · Scheduled Build Path", miss_lines,
                     accent=PALETTE["crimson"])
    ex.worker_blade(356, 386, 406, 86, "CACHE MISS · Scheduled Build Path", miss_lines, accent=PALETTE["crimson"])

    # Step 3: Worker Sandbox Execution
    svg.zone_box(846, 96, 414, 392, "3 · Sandboxed Execution & CAS Link", PALETTE["emerald"], "#f0fdf4")
    ex.zone(846, 96, 414, 392, "3 · Sandboxed Execution & CAS Link", PALETTE["emerald"], "#f0fdf4")

    s_lines = [
        "1. Wipe storage/sandboxes/<node>/worker-0",
        "2. Fetch all input_map blobs (64 KB stream)",
        "3. Invoke shell_execute in sandbox_dir",
        "4. Detect output (-o <file>) & upload_blob",
        "5. ReportObjectCreated(task_id, sha256)",
        "6. Head runs cas_.link_action(act, out)",
    ]
    svg.card(866, 134, 374, 180, "NodeServiceImpl::ExecuteTask", s_lines, accent=PALETTE["emerald"])
    ex.card(866, 134, 374, 180, "NodeServiceImpl::ExecuteTask", s_lines, accent=PALETTE["emerald"])

    svg.database(996, 336, "CasServiceImpl", "FetchBlob / UploadBlob",
                 accent=PALETTE["amber"], fill_bg="#fffbeb")
    ex.database(996, 336, "CasServiceImpl", "FetchBlob / UploadBlob", accent=PALETTE["amber"], bg="#fef3c7")

    # Bottom Zone: On-Disk CAS Layout & 3-Pass Garbage Collector
    svg.zone_box(20, 512, 1240, 210, "4 · On-Disk CasStore Layout (./storage/cas) & 3-Pass Background Sweep (every 10s)", PALETTE["slate"], "#f8fafc", dashed=False)
    ex.zone(20, 512, 1240, 210, "4 · On-Disk CasStore Layout (./storage/cas) & 3-Pass Background Sweep (every 10s)", PALETTE["slate"], "#f8fafc", dashed=False)

    d_lines = [
        "./storage/cas/blob/<2-hex>/<sha256>",
        "./storage/cas/actions/<action_hash>",
        "2-level fanout prevents dir contention",
        "SHA-256 verified on every UploadBlob",
    ]
    p1_lines = [
        "Scan actions/ entries",
        "Compute age = now - mtime",
        "Evict if age >= ttl",
        "(head: 120s, default: 24h)",
    ]
    p2_lines = [
        "Sort remaining by mtime",
        "Lookup refreshes mtime",
        "Evict oldest above max_entries",
        "(head: 200, default: 5000)",
    ]
    p3_lines = [
        "Collect all referenced hashes",
        "Walk 2-level blob/<xx>/ dirs",
        "Delete unreferenced blobs",
        "Grace window: age >= 1 hour",
    ]
    svg.card(40, 550, 324, 152, "2-Level Content-Addressed Tree", d_lines, accent=PALETTE["amber"])
    ex.card(40, 550, 324, 152, "2-Level Content-Addressed Tree", d_lines, accent=PALETTE["amber"])

    svg.card(388, 550, 272, 152, "Sweep Pass 1 · TTL Expiry", p1_lines, accent=PALETTE["blue"])
    ex.card(388, 550, 272, 152, "Sweep Pass 1 · TTL Expiry", p1_lines, accent=PALETTE["blue"])

    svg.card(682, 550, 272, 152, "Sweep Pass 2 · LRU Cap", p2_lines, accent=PALETTE["violet"])
    ex.card(682, 550, 272, 152, "Sweep Pass 2 · LRU Cap", p2_lines, accent=PALETTE["violet"])

    svg.card(976, 550, 266, 152, "Sweep Pass 3 · Blob GC", p3_lines, accent=PALETTE["crimson"])
    ex.card(976, 550, 266, 152, "Sweep Pass 3 · Blob GC", p3_lines, accent=PALETTE["crimson"])

    # Connecting arrows
    svg.arrow("M 286 190 L 348 190", PALETTE["blue"], "arrBlue")
    ex.arrow([(286, 190), (348, 190)], PALETTE["blue"])

    svg.arrow("M 768 426 L 856 240", PALETTE["crimson"], "arrCrimson", label="Dispatch", lx=814, ly=310)
    ex.arrow([(768, 426), (856, 240)], PALETTE["crimson"], label="Dispatch", lx=814, ly=306)

    svg.arrow("M 1046 318 L 1046 334", PALETTE["amber"], "arrAmber", both=True)
    ex.arrow([(1046, 318), (1046, 334)], PALETTE["amber"], start_head="arrow")

    svg.arrow("M 660 626 L 680 626", PALETTE["slate"], "arrSlate")
    ex.arrow([(660, 626), (680, 626)], PALETTE["slate"])
    svg.arrow("M 954 626 L 974 626", PALETTE["slate"], "arrSlate")
    ex.arrow([(954, 626), (974, 626)], PALETTE["slate"])

    svg.save(DIAG_DIR / f"{stem}.svg")
    ex.save(DIAG_DIR / f"{stem}.excalidraw")


def build_04_raft_ha_control_plane():
    stem = "04-raft-ha-control-plane"
    title = "Raft Consensus, Batched Log Replication & Leader Failover"
    sub = "3-Replica Head StatefulSet · Group-Commit Batching (128 / 10ms) · Deterministic ClusterScheduler State Machine"

    svg = RichSvg(1280, 740, title, sub, accent=PALETTE["crimson"])
    ex = ExcalidrawDoc(stem, REPO_URL, 1280, 740)
    ex.title_banner(title, sub, accent=PALETTE["crimson"])

    # Left: Concurrent Ingress + Group Commit
    svg.zone_box(20, 96, 360, 412, "1 · Batched Ingress (RaftConsensus)", PALETTE["violet"], "#faf5ff")
    ex.zone(20, 96, 360, 412, "1 · Batched Ingress (RaftConsensus)", PALETTE["violet"], "#faf5ff")

    svg.queue_pipe(124, 150, "pending_batch_ Queue", "kMaxBatchSize=128 · 10ms wait",
                   accent=PALETTE["violet"], items=("T1", "T2", "T3", "T4"))
    ex.queue_pipe(124, 150, "pending_batch_ Queue", "kMaxBatchSize=128 · 10ms wait", accent=PALETTE["violet"])

    b_lines = [
        "replicate(OrionLogEntry) -> future<bool>",
        "Non-blocking: returns future to gRPC",
        "batch_worker_ flushes on >=128 or 10ms",
        "Drops mu_ during parallel AppendEntries",
        "Single-node fast path applies directly",
        "--standalone bypasses Raft completely",
    ]
    svg.card(38, 266, 324, 224, "Group-Commit Pipeline", b_lines, accent=PALETTE["violet"])
    ex.card(38, 266, 324, 224, "Group-Commit Pipeline", b_lines, accent=PALETTE["violet"])

    # Center-Right: 3-Replica Raft Cluster
    svg.zone_box(436, 96, 824, 412, "2 · 3-Replica Raft Group (orion-head-0 .. orion-head-2)", PALETTE["crimson"], "#fff7f6")
    ex.zone(436, 96, 824, 412, "2 · 3-Replica Raft Group (orion-head-0 .. orion-head-2)", PALETTE["crimson"], "#fff7f6")

    svg.server_rack(488, 168, "orion-head-0", "Leader · :50050",
                    badge=("LEADER", PALETTE["crimson"], "#fee2e2"))
    ex.server_rack(488, 168, "orion-head-0", "Leader · :50050", accent=PALETTE["crimson"])

    svg.server_rack(816, 146, "orion-head-1", "Follower · :50050",
                    badge=("FOLLOWER", PALETTE["blue"], "#e0f2fe"))
    ex.server_rack(816, 146, "orion-head-1", "Follower · :50050", accent=PALETTE["blue"])

    svg.server_rack(1082, 146, "orion-head-2", "Follower · :50050",
                    badge=("FOLLOWER", PALETTE["blue"], "#e0f2fe"))
    ex.server_rack(1082, 146, "orion-head-2", "Follower · :50050", accent=PALETTE["blue"])

    # Raft arrows
    svg.arrow("M 610 198 L 808 186", PALETTE["crimson"], "arrCrimson", label="AppendEntries (500ms)", lx=708, ly=172)
    ex.arrow([(610, 198), (808, 186)], PALETTE["crimson"], label="AppendEntries", lx=708, ly=168)

    svg.arrow("M 610 228 C 760 282, 920 282, 1074 218", PALETTE["crimson"], "arrCrimson", dashed=True,
              label="Heartbeat 100ms · Quorum >= 2/3", lx=852, ly=286)
    ex.arrow([(610, 228), (852, 276), (1074, 218)], PALETTE["crimson"], ss="dashed", label="Quorum >= 2/3", lx=852, ly=282)

    # Bottom half inside Raft zone: Election + State machine
    elec_lines = [
        "Election timer poll: 50ms",
        "Randomized timeout: 500-1000ms",
        "RequestVote RPC (500ms deadline)",
        "Higher term -> become_follower_()",
    ]
    svg.card(460, 326, 366, 162, "Leader Election & Term Safety", elec_lines, accent=PALETTE["amber"])
    ex.card(460, 326, 366, 162, "Leader Election & Term Safety", elec_lines, accent=PALETTE["amber"])

    sm_lines = [
        "OrionLogEntry oneof ops applied:",
        "TaskSubmitted · TaskDispatched",
        "TaskCompleted · TaskFailed",
        "TaskCancelled · NodeReg / Evicted",
    ]
    svg.card(854, 326, 384, 162, "ClusterScheduler::apply_log_entry()", sm_lines, accent=PALETTE["emerald"])
    ex.card(854, 326, 384, 162, "ClusterScheduler::apply_log_entry()", sm_lines, accent=PALETTE["emerald"])

    # Bottom Zone: Leader Discovery & Redirects
    svg.zone_box(20, 532, 1240, 190, "3 · Leader Discovery & Transparent Follower Redirection", PALETTE["blue"], "#f0f9ff", dashed=False)
    ex.zone(20, 532, 1240, 190, "3 · Leader Discovery & Transparent Follower Redirection", PALETTE["blue"], "#f0f9ff", dashed=False)

    r1 = [
        "WhoIsLeader() -> leader_id + addr",
        "SubmitTask on follower returns:",
        "accepted=false + leader_address",
    ]
    r2 = [
        "RegisterNode & Heartbeat replies",
        "carry leader_address hint; worker",
        "recreates gRPC channel on redirect",
    ]
    r3 = [
        "ReportObjectCreated on follower",
        "returns UNAVAILABLE; worker retries",
        "up to 10x after re-registration",
    ]
    svg.card(40, 570, 380, 134, "Client Redirects", r1, accent=PALETTE["blue"])
    ex.card(40, 570, 380, 134, "Client Redirects", r1, accent=PALETTE["blue"])

    svg.card(450, 570, 380, 134, "Worker Registration & Heartbeat", r2, accent=PALETTE["emerald"])
    ex.card(450, 570, 380, 134, "Worker Registration & Heartbeat", r2, accent=PALETTE["emerald"])

    svg.card(860, 570, 380, 134, "Completion RPC Resilience", r3, accent=PALETTE["crimson"])
    ex.card(860, 570, 380, 134, "Completion RPC Resilience", r3, accent=PALETTE["crimson"])

    # Link Zone 1 -> Zone 2
    svg.arrow("M 380 202 L 478 202", PALETTE["violet"], "arrViolet")
    ex.arrow([(380, 202), (478, 202)], PALETTE["violet"])

    svg.save(DIAG_DIR / f"{stem}.svg")
    ex.save(DIAG_DIR / f"{stem}.excalidraw")


def build_05_resilience_speculation_engine():
    stem = "05-resilience-speculation-engine"
    title = "Hardened Scheduler: Speculation, Integrity Guard & Fault Reclamation"
    sub = "Plan-then-Dispatch · Adaptive LatencyTracker · CancelTask Loser Abort · SHA-256 Poisonous-Worker Check · Retry/DLQ"

    svg = RichSvg(1280, 740, title, sub, accent=PALETTE["emerald"])
    ex = ExcalidrawDoc(stem, REPO_URL, 1280, 740)
    ex.title_banner(title, sub, accent=PALETTE["emerald"])

    # Top-Left: Plan-then-Dispatch
    svg.zone_box(20, 96, 376, 300, "1 · Plan-then-Dispatch Loop", PALETTE["blue"], "#f0f9ff")
    ex.zone(20, 96, 376, 300, "1 · Plan-then-Dispatch Loop", PALETTE["blue"], "#f0f9ff")

    p_lines = [
        "Under mu_: scan pending_ queue",
        "1. Cascade failed_objects_ -> fail",
        "2. Check deps_ready_internal_()",
        "3. Honor not_before_ backoff time",
        "4. pick_node() -> record in_flight_",
        "Drop mu_: parallel std::async RPC",
    ]
    svg.card(38, 134, 340, 174, "Lock-Free Parallel Dispatch", p_lines, accent=PALETTE["blue"])
    ex.card(38, 134, 340, 174, "Lock-Free Parallel Dispatch", p_lines, accent=PALETTE["blue"])

    svg.pill(40, 330, "1s Monitor Thread: Evict -> Speculate -> Timeouts -> Schedule", PALETTE["slate"], "#f1f5f9", w=338)

    # Top-Right: Adaptive Speculation & Integrity
    svg.zone_box(436, 96, 824, 300, "2 · Adaptive Speculative Execution, Cancellation & SHA-256 Guard", PALETTE["amber"], "#fffbeb")
    ex.zone(436, 96, 824, 300, "2 · Adaptive Speculative Execution, Cancellation & SHA-256 Guard", PALETTE["amber"], "#fffbeb")

    lt_lines = [
        "Sliding window: 100 samples/fn",
        "Threshold: max(2x median, 1000ms)",
        "Cold-start default: 5s (<5 samples)",
        "Clone placed on distinct alive node",
    ]
    svg.card(456, 134, 260, 152, "LatencyTracker Straggler", lt_lines, accent=PALETTE["amber"])
    ex.card(456, 134, 260, 152, "LatencyTracker Straggler", lt_lines, accent=PALETTE["amber"])

    ver_lines = [
        "First completer sets canonical_hash",
        "Clone reports same SHA-256 -> OK",
        "Mismatch -> CRITICAL + reject clone",
        "Counter: integrity_mismatches_total",
    ]
    svg.card(738, 134, 250, 152, "SHA-256 Integrity Check", ver_lines, accent=PALETTE["crimson"])
    ex.card(738, 134, 250, 152, "SHA-256 Integrity Check", ver_lines, accent=PALETTE["crimson"])

    can_lines = [
        "Losing node -> pending_cancels_",
        "cancel_worker drains every 250ms",
        "CancelTask RPC (2s deadline)",
        "Worker aborts before execution",
    ]
    svg.card(1008, 134, 232, 152, "Speculative CancelTask", can_lines, accent=PALETTE["emerald"])
    ex.card(1008, 134, 232, 152, "Speculative CancelTask", can_lines, accent=PALETTE["emerald"])

    svg.pill(460, 318, "Speculative Win -> increments orion_speculative_wins_total & orion_cancels_sent_total", PALETTE["amber"], "#fef3c7", w=776)

    # Bottom: 4-Path Failure Reclamation -> Retry Policy -> DLQ
    svg.zone_box(20, 422, 1240, 300, "3 · Four-Path Failure Reclamation, Jittered Exponential Backoff & Dead-Letter Queue", PALETTE["crimson"], "#fff7f6")
    ex.zone(20, 422, 1240, 300, "3 · Four-Path Failure Reclamation, Jittered Exponential Backoff & Dead-Letter Queue", PALETTE["crimson"], "#fff7f6")

    # 4 Fault Triggers on Left
    triggers = [
        (40, 458, "1. Dispatch RPC Failure", "submit_task=false -> remove_node + rollback", PALETTE["red"]),
        (40, 522, "2. Heartbeat TTL Eviction", "Node silent > 10s -> on_node_evicted()", PALETTE["amber"]),
        (40, 586, "3. Fast Failure Sentinel", "__ORION_TASK_FAILED__ -> instant requeue", PALETTE["crimson"]),
        (40, 650, "4. In-Flight Hard Timeout", "Silent crash > 120s -> reaper reclaims", PALETTE["violet"]),
    ]
    for tx, ty, tt, ts, tc in triggers:
        svg.worker_blade(tx, ty, 380, 54, tt, [ts], accent=tc, fault=(tc == PALETTE["red"]))
        ex.worker_blade(tx, ty, 380, 54, tt, [ts], accent=tc, fault=(tc == PALETTE["red"]))

    # Center: Retry Policy Box
    retry_lines = [
        "requeue_or_deadletter_locked_()",
        "Budget: max_attempts_ = 3",
        "Backoff: 100ms * 2^(a-1) * U(0.5, 1.5)",
        "Cap: 30,000ms · stored in not_before_",
        "Counter: orion_retries_total",
    ]
    svg.card(488, 492, 336, 174, "Retry Policy (attempt < 3)", retry_lines, accent=PALETTE["blue"])
    ex.card(488, 492, 336, 174, "Retry Policy (attempt < 3)", retry_lines, accent=PALETTE["blue"])

    # Right: DLQ & Cascade
    dlq_lines = [
        "attempt >= 3 -> dead_letter_.insert()",
        "Also inserted into failed_objects_",
        "Pending dependents cascade-fail fast",
        "Pending dep wait > 120s -> dep_timeout",
        "GetTaskStatus returns failed=true",
    ]
    svg.card(894, 492, 344, 174, "Dead-Letter Queue & Cascade", dlq_lines, accent=PALETTE["red"])
    ex.card(894, 492, 344, 174, "Dead-Letter Queue & Cascade", dlq_lines, accent=PALETTE["red"])

    # Arrows
    svg.arrow("M 396 212 L 450 212", PALETTE["amber"], "arrAmber")
    ex.arrow([(396, 212), (450, 212)], PALETTE["amber"])
    svg.arrow("M 716 212 L 734 212", PALETTE["crimson"], "arrCrimson")
    ex.arrow([(716, 212), (734, 212)], PALETTE["crimson"])
    svg.arrow("M 988 212 L 1004 212", PALETTE["emerald"], "arrGreen")
    ex.arrow([(988, 212), (1004, 212)], PALETTE["emerald"])

    # Triggers -> Retry
    for ty in (485, 549, 613, 677):
        svg.arrow(f"M 424 {ty} L 482 578", PALETTE["crimson"], "arrCrimson", sw=1.8)
    ex.arrow([(424, 578), (482, 578)], PALETTE["crimson"])

    # Retry -> DLQ
    svg.arrow("M 826 578 L 888 578", PALETTE["red"], "arrRed", label="Exhausted", lx=857, ly=558)
    ex.arrow([(826, 578), (888, 578)], PALETTE["red"], label="Exhausted", lx=857, ly=554)

    # Retry loop back up to Plan-then-Dispatch
    svg.arrow("M 656 490 L 656 408 L 210 408 L 210 398", PALETTE["blue"], "arrBlue", dashed=True,
              label="Re-enqueue with not_before_", lx=430, ly=408)
    ex.arrow([(656, 490), (656, 408), (210, 408), (210, 398)], PALETTE["blue"], ss="dashed",
             label="Re-enqueue", lx=430, ly=404)

    svg.save(DIAG_DIR / f"{stem}.svg")
    ex.save(DIAG_DIR / f"{stem}.excalidraw")


def build_06_observability_k8s_topology():
    stem = "06-observability-k8s-topology"
    title = "Kubernetes Cluster Topology & OpenTelemetry Observability Stack"
    sub = "k8s/ Manifests · 3-Head StatefulSet + 6-Worker Deployment + RWX PVC · OTLP Collector -> Prometheus, Tempo, Loki, Grafana"

    svg = RichSvg(1280, 740, title, sub, accent=PALETTE["violet"])
    ex = ExcalidrawDoc(stem, REPO_URL, 1280, 740)
    ex.title_banner(title, sub, accent=PALETTE["violet"])

    # Top Band: Kubernetes Compute Namespace
    svg.zone_box(20, 96, 1240, 224, "Kubernetes Compute Plane (k8s/head-deployment.yaml · node-deployment.yaml · storage.yaml)", PALETTE["blue"], "#f0f9ff")
    ex.zone(20, 96, 1240, 224, "Kubernetes Compute Plane (head-deployment · node-deployment · storage)", PALETTE["blue"], "#f0f9ff")

    svg.server_rack(50, 160, "orion-head (x3)", "StatefulSet :50050",
                    badge=("HEADLESS SVC", PALETTE["crimson"], "#fee2e2"))
    ex.server_rack(50, 160, "orion-head (x3)", "StatefulSet :50050", accent=PALETTE["crimson"])

    h_k8s = [
        "Service: orion-head-service (clusterIP: None)",
        "Dynamic Raft peer list: orion-head-0..2",
        "Ports: 50050 (gRPC) · 9090 (HTTP metrics)",
        "Mounts PVC at /orion-workspace",
    ]
    svg.card(186, 146, 336, 150, "Control Plane StatefulSet", h_k8s, accent=PALETTE["crimson"])
    ex.card(186, 146, 336, 150, "Control Plane StatefulSet", h_k8s, accent=PALETTE["crimson"])

    svg.server_rack(576, 160, "orion-node (x6)", "Deployment :6001",
                    badge=("1 CPU / POD", PALETTE["emerald"], "#dcfce7"))
    ex.server_rack(576, 160, "orion-node (x6)", "Deployment :6001", accent=PALETTE["emerald"])

    n_k8s = [
        "HEAD_HOST=orion-head-0.orion-head-service",
        "Registers POD_IP:6001 via Downward API",
        "1 CPU limit/pod for deterministic profiling",
        "Isolated sandboxes + OTLP metrics push (1s)",
    ]
    svg.card(712, 146, 338, 150, "Worker Fleet Deployment", n_k8s, accent=PALETTE["emerald"])
    ex.card(712, 146, 338, 150, "Worker Fleet Deployment", n_k8s, accent=PALETTE["emerald"])

    svg.database(1110, 166, "orion-workspace", "RWX PVC · 5Gi",
                 accent=PALETTE["amber"], fill_bg="#fffbeb")
    ex.database(1110, 166, "orion-workspace", "RWX PVC · 5Gi", accent=PALETTE["amber"], bg="#fef3c7")

    # Middle Band: In-Process Telemetry Primitives
    svg.zone_box(20, 344, 1240, 134, "In-Process Zero-Dependency Instrumentation (src/distributed/observability/)", PALETTE["slate"], "#f8fafc")
    ex.zone(20, 344, 1240, 134, "In-Process Zero-Dependency Instrumentation (src/distributed/observability/)", PALETTE["slate"], "#f8fafc")

    i1 = ["BSD-socket GET-only HTTP/1.1", "/metrics · /cluster · /healthz"]
    i2 = ["16 lock-free atomic uint64 counters", "tasks, retries, spec, evictions, DLQ"]
    i3 = ["128-bit tr-* / 64-bit sp-* IDs", "Propagated in proto TraceContext"]
    i4 = ["Raw socket POST to :4318", "10-span batches + 1s metric push"]

    svg.card(40, 378, 276, 84, "HttpServer (:9090)", i1, accent=PALETTE["blue"])
    ex.card(40, 378, 276, 84, "HttpServer (:9090)", i1, accent=PALETTE["blue"])
    svg.card(342, 378, 286, 84, "Metrics Registry", i2, accent=PALETTE["emerald"])
    ex.card(342, 378, 286, 84, "Metrics Registry", i2, accent=PALETTE["emerald"])
    svg.card(654, 378, 286, 84, "Tracer & JSON Logger", i3, accent=PALETTE["amber"])
    ex.card(654, 378, 286, 84, "Tracer & JSON Logger", i3, accent=PALETTE["amber"])
    svg.card(966, 378, 274, 84, "OtlpExporter", i4, accent=PALETTE["violet"])
    ex.card(966, 378, 274, 84, "OtlpExporter", i4, accent=PALETTE["violet"])

    # Bottom Band: Observability Namespace
    svg.zone_box(20, 504, 1240, 218, "Observability Namespace (k8s/observability-stack.yaml)", PALETTE["violet"], "#faf5ff")
    ex.zone(20, 504, 1240, 218, "Observability Namespace (k8s/observability-stack.yaml)", PALETTE["violet"], "#faf5ff")

    svg.cpu_chip(56, 566, "OTel Collector", ":4318 HTTP · :4317 gRPC", accent=PALETTE["violet"], core_lbl="OTLP")
    ex.cpu_chip(56, 566, "OTel Collector", ":4318 HTTP · :4317 gRPC", accent=PALETTE["violet"])

    t_lines = ["OTLP gRPC :4317", "Query HTTP :3200", "Local WAL + traces", "Task DAG lineage"]
    l_lines = ["OTLP HTTP :3100", "JSON log ingestion", "Correlates trace_id", "Head + worker logs"]
    pr_lines = ["Scrapes :8889 (5s)", "TSDB on 2Gi PVC", "Port :9090 PromQL", "16 orion_* counters"]
    gr_lines = ["Port :3000 (1Gi PVC)", "Auto-provisioned v2", "Build rate & cache %", "Online worker stat"]

    svg.card(230, 550, 224, 152, "Tempo (Traces)", t_lines, accent=PALETTE["amber"])
    ex.card(230, 550, 224, 152, "Tempo (Traces)", t_lines, accent=PALETTE["amber"])

    svg.card(482, 550, 224, 152, "Loki (Logs)", l_lines, accent=PALETTE["sky"])
    ex.card(482, 550, 224, 152, "Loki (Logs)", l_lines, accent=PALETTE["sky"])

    svg.card(734, 550, 224, 152, "Prometheus (TSDB)", pr_lines, accent=PALETTE["crimson"])
    ex.card(734, 550, 224, 152, "Prometheus (TSDB)", pr_lines, accent=PALETTE["crimson"])

    svg.card(996, 550, 244, 152, "Grafana (UI)", gr_lines, accent=PALETTE["emerald"])
    ex.card(996, 550, 244, 152, "Grafana (UI)", gr_lines, accent=PALETTE["emerald"])

    # Arrows
    svg.arrow("M 526 218 L 570 218", PALETTE["blue"], "arrBlue", both=True)
    ex.arrow([(526, 218), (570, 218)], PALETTE["blue"], start_head="arrow")

    svg.arrow("M 1054 218 L 1102 218", PALETTE["amber"], "arrAmber", both=True)
    ex.arrow([(1054, 218), (1102, 218)], PALETTE["amber"], start_head="arrow")

    svg.arrow("M 1102 464 L 1102 490 L 106 490 L 106 560", PALETTE["violet"], "arrViolet", dashed=True,
              label="OTLP HTTP :4318 (/v1/traces, /v1/metrics)", lx=600, ly=490)
    ex.arrow([(1102, 464), (1102, 490), (106, 490), (106, 560)], PALETTE["violet"], ss="dashed",
             label="OTLP :4318", lx=600, ly=486)

    svg.arrow("M 164 614 L 224 614", PALETTE["amber"], "arrAmber")
    ex.arrow([(164, 614), (224, 614)], PALETTE["amber"])
    svg.arrow("M 454 624 L 478 624", PALETTE["slate"], "arrSlate", dashed=True)
    svg.arrow("M 706 624 L 730 624", PALETTE["slate"], "arrSlate", dashed=True)
    svg.arrow("M 958 624 L 990 624", PALETTE["emerald"], "arrGreen")
    ex.arrow([(958, 624), (990, 624)], PALETTE["emerald"])

    svg.save(DIAG_DIR / f"{stem}.svg")
    ex.save(DIAG_DIR / f"{stem}.excalidraw")


# =============================================================================
# PART 4: 2x SUPERSAMPLED LANCZOS ANIMATED GIF ENGINE
# =============================================================================
_FONT_CACHE = {}


def load_font(size: int, bold: bool = False, mono: bool = False):
    key = (size, bold, mono)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    if mono:
        candidates = [
            "/System/Library/Fonts/SFNSMono.ttf",
            "/System/Library/Fonts/Menlo.ttc",
            "/System/Library/Fonts/Monaco.ttf",
        ]
    else:
        candidates = [
            "/System/Library/Fonts/SFNS.ttf",
            "/System/Library/Fonts/HelveticaNeue.ttc",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        ]
    for p in candidates:
        if os.path.exists(p):
            try:
                fnt = ImageFont.truetype(p, max(8, int(size)))
                _FONT_CACHE[key] = fnt
                return fnt
            except Exception:
                pass
    fnt = ImageFont.load_default()
    _FONT_CACHE[key] = fnt
    return fnt


class SupersampledFrame:
    """Draws at 2x resolution (1920x880) and downsamples via LANCZOS to 960x440."""

    def __init__(self, w: int = 960, h: int = 440, scale: int = 2):
        self.w = w
        self.h = h
        self.s = scale
        self.img = Image.new("RGB", (w * scale, h * scale), (255, 255, 255))
        self.d = ImageDraw.Draw(self.img)

    def rrect(self, x0, y0, x1, y1, r=10, fill=(255, 255, 255), outline=None, width=1.5):
        self.d.rounded_rectangle(
            [x0 * self.s, y0 * self.s, x1 * self.s, y1 * self.s],
            radius=r * self.s,
            fill=fill,
            outline=outline,
            width=max(1, int(round(width * self.s))) if outline else 0,
        )

    def rect(self, x0, y0, x1, y1, fill=(255, 255, 255), outline=None, width=1):
        self.d.rectangle(
            [x0 * self.s, y0 * self.s, x1 * self.s, y1 * self.s],
            fill=fill,
            outline=outline,
            width=max(1, int(round(width * self.s))) if outline else 0,
        )

    def ellipse(self, x0, y0, x1, y1, fill=None, outline=None, width=1.5):
        self.d.ellipse(
            [x0 * self.s, y0 * self.s, x1 * self.s, y1 * self.s],
            fill=fill,
            outline=outline,
            width=max(1, int(round(width * self.s))) if outline else 0,
        )

    def polygon(self, pts, fill=None, outline=None):
        self.d.polygon([(x * self.s, y * self.s) for x, y in pts], fill=fill, outline=outline)

    def line(self, pts, fill=(148, 163, 184), width=2):
        self.d.line([(x * self.s, y * self.s) for x, y in pts], fill=fill, width=max(1, int(round(width * self.s))))

    def arrow(self, x0, y0, x1, y1, fill=(0, 113, 227), width=2.2):
        self.line([(x0, y0), (x1, y1)], fill=fill, width=width)
        ang = math.atan2(y1 - y0, x1 - x0)
        hl = 8.5
        a1 = ang + math.radians(150)
        a2 = ang - math.radians(150)
        self.polygon([(x1, y1), (x1 + hl * math.cos(a1), y1 + hl * math.sin(a1)),
                      (x1 + hl * math.cos(a2), y1 + hl * math.sin(a2))], fill=fill)

    def text(self, x, y, txt, size=13, fill=(29, 29, 31), bold=False, mono=False, anchor=None):
        fnt = load_font(int(size * self.s), bold=bold, mono=mono)
        kw = {"anchor": anchor} if anchor else {}
        self.d.text((x * self.s, y * self.s), str(txt), fill=fill, font=fnt, **kw)

    def banner(self, title: str, step_badge: str = "", accent=(184, 59, 40)):
        self.rrect(14, 12, self.w - 14, 56, r=10, fill=(251, 251, 253), outline=(229, 231, 235), width=1.2)
        self.rect(14, 12, 20, 56, fill=accent)
        self.text(32, 34, title, size=14.5, fill=accent, bold=True, anchor="lm")
        if step_badge:
            bw = max(len(step_badge) * 7.6 + 24, 96)
            self.rrect(self.w - 24 - bw, 21, self.w - 24, 47, r=12, fill=(241, 245, 249), outline=accent, width=1.2)
            self.text(self.w - 24 - bw / 2, 34, step_badge, size=10.5, fill=accent, bold=True, mono=True, anchor="mm")

    def status_bar(self, txt: str, accent=(21, 128, 61), bg=(240, 253, 244)):
        self.rrect(20, self.h - 44, self.w - 20, self.h - 12, r=11, fill=bg, outline=accent, width=1.4)
        self.text(self.w / 2, self.h - 28, txt, size=12, fill=accent, bold=True, anchor="mm")

    def hex_packet(self, cx, cy, r, fill, outline, txt="", txt_col=(255, 255, 255)):
        pts = [(cx + r * math.cos(math.radians(60 * i - 30)),
                cy + r * math.sin(math.radians(60 * i - 30))) for i in range(6)]
        self.polygon(pts, fill=fill, outline=outline)
        if txt:
            self.text(cx, cy, txt, size=9.5, fill=txt_col, bold=True, mono=True, anchor="mm")

    def draw_server(self, x, y, label="", sub="", fault_slot=None, accent=(42, 52, 68), badge=None):
        self.rrect(x, y, x + 98, y + 86, r=8, fill=(68, 79, 96), outline=accent, width=2.0)
        for i in range(4):
            by = y + 8 + i * 19
            fault = (fault_slot == i or fault_slot == "all")
            self.rrect(x + 8, by, x + 74, by + 13, r=3,
                       fill=(110, 20, 20) if fault else (24, 32, 46),
                       outline=(239, 68, 68) if fault else (100, 116, 139), width=1.2)
            led = (239, 68, 68) if fault else (34, 197, 94)
            self.ellipse(x + 81, by + 2.5, x + 90, by + 11.5, fill=led)
        if label:
            self.text(x + 49, y + 96, label, size=11.5, fill=(29, 29, 31), bold=True, anchor="mt")
        if sub:
            self.text(x + 49, y + 112, sub, size=9.5, fill=(110, 110, 115), mono=True, anchor="mt")
        if badge:
            bw = max(len(badge[0]) * 7.2 + 16, 56)
            self.rrect(x + 49 - bw / 2, y - 22, x + 49 + bw / 2, y - 4, r=9, fill=badge[2], outline=badge[1], width=1.1)
            self.text(x + 49, y - 13, badge[0], size=9.5, fill=badge[1], bold=True, mono=True, anchor="mm")

    def draw_laptop(self, x, y, label="", sub="", accent=(0, 113, 227)):
        self.rrect(x + 10, y, x + 116, y + 66, r=7, fill=(224, 228, 235), outline=(140, 148, 162), width=1.6)
        self.rrect(x + 16, y + 6, x + 110, y + 60, r=4, fill=(24, 30, 44))
        self.rrect(x + 22, y + 13, x + 44, y + 53, r=3, fill=(44, 54, 74))
        self.rrect(x + 50, y + 13, x + 104, y + 32, r=3, fill=accent)
        self.rrect(x + 50, y + 37, x + 104, y + 53, r=3, fill=(38, 46, 66))
        self.polygon([(x + 8, y + 67), (x + 118, y + 67), (x + 130, y + 83), (x - 4, y + 83)],
                     fill=(216, 220, 228), outline=(140, 148, 162))
        if label:
            self.text(x + 63, y + 92, label, size=11.5, fill=(29, 29, 31), bold=True, anchor="mt")
        if sub:
            self.text(x + 63, y + 108, sub, size=9.5, fill=(110, 110, 115), mono=True, anchor="mt")

    def draw_db(self, x, y, label="", sub="", accent=(180, 83, 9), fill_bg=(254, 243, 199)):
        self.rect(x, y + 13, x + 90, y + 62, fill=fill_bg, outline=accent, width=1.8)
        self.ellipse(x, y + 51, x + 90, y + 74, fill=fill_bg, outline=accent, width=1.8)
        self.ellipse(x, y, x + 90, y + 24, fill=(255, 255, 255), outline=accent, width=1.8)
        self.line([(x + 4, y + 33), (x + 86, y + 33)], fill=accent, width=1.2)
        self.line([(x + 4, y + 48), (x + 86, y + 48)], fill=accent, width=1.2)
        if label:
            self.text(x + 45, y + 82, label, size=11.5, fill=(29, 29, 31), bold=True, anchor="mt")
        if sub:
            self.text(x + 45, y + 98, sub, size=9.5, fill=(110, 110, 115), mono=True, anchor="mt")

    def draw_sandbox(self, x, y, w, h, title, state_txt="", state_col=(21, 128, 61), bg=(255, 255, 255), progress=0.0):
        self.rrect(x, y, x + w, y + h, r=9, fill=bg, outline=state_col, width=1.8)
        self.rect(x, y + 8, x + 6, y + h - 8, fill=state_col)
        self.text(x + 16, y + 16, title, size=11.5, fill=(29, 29, 31), bold=True, anchor="lm")
        if state_txt:
            self.text(x + w - 12, y + 16, state_txt, size=9.5, fill=state_col, bold=True, mono=True, anchor="rm")
        # Progress bar
        bx0, bx1, by0, by1 = x + 16, x + w - 14, y + h - 18, y + h - 9
        self.rrect(bx0, by0, bx1, by1, r=4, fill=(226, 232, 240))
        if progress > 0.01:
            pw = max(8, (bx1 - bx0) * clamp(progress))
            self.rrect(bx0, by0, bx0 + pw, by1, r=4, fill=state_col)

    def finish(self) -> Image.Image:
        down = self.img.resize((self.w, self.h), Image.Resampling.LANCZOS)
        return down.quantize(colors=160, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)


def save_gif(frames, path: Path, duration: int = 125):
    path.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(
        path,
        save_all=True,
        append_images=frames[1:],
        duration=duration,
        loop=0,
        optimize=True,
    )


# ── GIF 1: Plan-then-Dispatch DAG Execution & Global Context Uplift ──────────
def gen_gif_01_dag_dispatch():
    frames = []
    N = 32
    for i in range(N):
        f = SupersampledFrame(960, 440)
        # Phases:
        # 0..6: Upload sources to CAS (Global Context Uplift)
        # 7..12: Submit 3 compile + 1 link DAG tasks -> Plan-then-Dispatch fanout
        # 13..20: Parallel compile on 3 worker sandboxes -> ReportObjectCreated
        # 21..27: Dependencies ready -> link_app dispatched to node-2 -> completes
        # 28..31: Final binary fetched to client

        if i <= 6:
            step = "STEP 1/5 · GLOBAL UPLIFT"
            status = "orion_client uploads .c/.h/.cpp sources to CasStore (64 KB streaming chunks)"
            scol, sbg = RGB["amber"], (255, 251, 235)
        elif i <= 12:
            step = "STEP 2/5 · PLAN-THEN-DISPATCH"
            status = "ClusterScheduler drops mu_ and fires 3 parallel ExecuteTask RPCs via std::async"
            scol, sbg = RGB["blue"], (240, 249, 255)
        elif i <= 20:
            step = "STEP 3/5 · SANDBOX COMPILE"
            status = "3 workers compile util_0..2.o in isolated sandboxes & report SHA-256 digests"
            scol, sbg = RGB["emerald"], (240, 253, 244)
        elif i <= 27:
            step = "STEP 4/5 · DEPENDENCY UNLOCK"
            status = "All 3 .o hashes recorded -> link_app dependencies ready -> dispatched to node-2"
            scol, sbg = RGB["violet"], (250, 245, 255)
        else:
            step = "STEP 5/5 · ARTIFACT DELIVERED"
            status = "link_app binary uploaded to CAS & fetched by orion_client (zero header errors)"
            scol, sbg = RGB["emerald"], (240, 253, 244)

        f.banner("Orion · Plan-then-Dispatch DAG Execution", step, accent=RGB["blue"])

        # Static topology
        f.draw_laptop(32, 118, "orion_client", "Makefile DAG", accent=RGB["blue"])
        f.draw_db(324, 92, "CasStore", "./storage/cas", accent=RGB["amber"])

        # ClusterScheduler box
        f.rrect(274, 214, 464, 366, r=11, fill=(248, 250, 252), outline=RGB["crimson"], width=1.8)
        f.rect(274, 214, 464, 220, fill=RGB["crimson"])
        f.text(369, 236, "ClusterScheduler", size=12, fill=RGB["crimson"], bold=True, anchor="mm")
        # Mini DAG nodes inside scheduler
        dag_coords = [(306, 274, "u0"), (369, 274, "u1"), (432, 274, "u2")]
        for dx, dy, dl in dag_coords:
            f.line([(dx, dy + 14), (369, 326)], fill=(148, 163, 184), width=1.6)
            done_u = i >= 19
            run_u = 10 <= i < 19
            col = RGB["emerald"] if done_u else (RGB["blue"] if run_u else (148, 163, 184))
            f.hex_packet(dx, dy, 16, col, col, dl)
        # Link node
        done_l = i >= 27
        run_l = 21 <= i < 27
        lcol = RGB["emerald"] if done_l else (RGB["violet"] if run_l else (148, 163, 184))
        f.hex_packet(369, 334, 18, lcol, lcol, "link")

        # Worker sandboxes on right
        wy = [92, 194, 296]
        for idx, y0 in enumerate(wy):
            if 11 <= i <= 18:
                prog = ease_in_out((i - 11) / 7.0)
                st_txt = f"compile u{idx}.o"
                st_col = RGB["blue"]
                bg = (240, 249, 255)
            elif i >= 19 and not (idx == 1 and 21 <= i <= 26):
                prog = 1.0
                st_txt = "SHA-256 OK"
                st_col = RGB["emerald"]
                bg = (240, 253, 244)
            elif idx == 1 and 21 <= i <= 26:
                prog = ease_in_out((i - 21) / 5.0)
                st_txt = "link_app"
                st_col = RGB["violet"]
                bg = (250, 245, 255)
            else:
                prog = 0.0
                st_txt = "sandbox clean"
                st_col = (100, 116, 139)
                bg = (255, 255, 255)
            f.draw_sandbox(640, y0, 286, 74, f"node-{idx+1} · worker-0", st_txt, st_col, bg, prog)

        # Static connectors
        f.arrow(164, 152, 318, 128, fill=(203, 213, 225), width=1.6)
        f.arrow(164, 184, 268, 274, fill=(203, 213, 225), width=1.6)
        for y0 in wy:
            f.arrow(468, 286, 634, y0 + 37, fill=(203, 213, 225), width=1.6)

        # Animated packets
        if i <= 6:
            t = ease_in_out(i / 6.0)
            px = lerp(168, 318, t)
            py = lerp(152, 128, t)
            f.hex_packet(px, py, 16, RGB["amber"], (146, 64, 14), "64K")
        elif 7 <= i <= 12:
            t = ease_in_out((i - 7) / 5.0)
            for idx, y0 in enumerate(wy):
                px = lerp(472, 634, t)
                py = lerp(286, y0 + 37, t)
                f.hex_packet(px, py, 15, RGB["blue"], (30, 64, 175), f"u{idx}")
        elif 18 <= i <= 20:
            t = ease_in_out((i - 18) / 2.0)
            for idx, y0 in enumerate(wy):
                px = lerp(634, 472, t)
                py = lerp(y0 + 37, 286, t)
                f.hex_packet(px, py, 14, RGB["emerald"], (22, 101, 52), "OK")
        elif 21 <= i <= 23:
            t = ease_in_out((i - 21) / 2.0)
            px = lerp(472, 634, t)
            py = lerp(286, 231, t)
            f.hex_packet(px, py, 16, RGB["violet"], (76, 29, 149), "LNK")
        elif 26 <= i <= 28:
            t = ease_in_out((i - 26) / 2.0)
            px = lerp(634, 420, t)
            py = lerp(231, 130, t)
            f.hex_packet(px, py, 15, RGB["emerald"], (22, 101, 52), "BIN")
        elif i >= 29:
            t = ease_in_out((i - 29) / 2.0)
            px = lerp(318, 168, t)
            py = lerp(128, 152, t)
            f.hex_packet(px, py, 16, RGB["emerald"], (22, 101, 52), "APP")

        f.status_bar(status, scol, sbg)
        frames.append(f.finish())
    save_gif(frames, ANIM_DIR / "01-dag-plan-dispatch.gif", duration=130)


# ── GIF 2: Merkle Action Cache Hit vs Miss & 64 KB CAS Streaming ────────────
def gen_gif_02_merkle_cache():
    frames = []
    N = 32
    for i in range(N):
        f = SupersampledFrame(960, 440)
        is_build2 = i >= 18
        if i <= 4:
            step = "BUILD 1 · HASH ACTION"
            status = "Compute SHA-256('orion/v7' | shell_execute | args | sorted(input_hashes))"
            scol, sbg = RGB["amber"], (255, 251, 235)
        elif i <= 9:
            step = "BUILD 1 · CACHE MISS"
            status = "cas_.lookup_action(a7f3..) -> MISS -> dispatch to sandboxed worker node-1"
            scol, sbg = RGB["crimson"], (254, 242, 242)
        elif i <= 17:
            step = "BUILD 1 · COMPILE & LINK"
            status = "Worker uploads 64 KB output blob -> Head links actions/a7f3 -> blob/9c1e"
            scol, sbg = RGB["blue"], (240, 249, 255)
        elif i <= 23:
            step = "BUILD 2 · SAME INPUTS"
            status = "Rebuild submits identical command + source hashes -> same Merkle key a7f3.."
            scol, sbg = RGB["amber"], (255, 251, 235)
        else:
            step = "BUILD 2 · CACHE HIT!"
            status = "cas_.lookup_action(a7f3..) -> HIT! Refreshes LRU mtime & skips Raft + worker"
            scol, sbg = RGB["emerald"], (240, 253, 244)

        f.banner("Orion · Merkle Action Cache (Miss vs Instant Hit)", step, accent=RGB["amber"])

        # Left: Client
        f.draw_laptop(30, 152, "orion_client", "Build #2" if is_build2 else "Build #1",
                      accent=RGB["emerald"] if i >= 24 else RGB["blue"])

        # Center: ActionCache Fingerprint + CasStore
        ac_col = RGB["emerald"] if i >= 24 else (RGB["crimson"] if 5 <= i <= 9 else RGB["amber"])
        f.rrect(256, 86, 526, 206, r=11, fill=(255, 251, 235) if i < 24 else (240, 253, 244), outline=ac_col, width=2.0)
        f.text(391, 108, "ActionCache (orion/v7)", size=12.5, fill=ac_col, bold=True, anchor="mm")
        f.text(391, 134, "fn: shell_execute | args | deps", size=9.8, fill=(71, 85, 105), mono=True, anchor="mm")
        f.rrect(276, 150, 506, 182, r=7, fill=(255, 255, 255), outline=ac_col, width=1.2)
        h_label = "KEY: a7f39d..  ->  HIT (9c1e)" if i >= 24 else ("KEY: a7f39d..  ->  LINKED" if 15 <= i < 18 else ("KEY: a7f39d..  ->  MISS" if 5 <= i <= 14 else "SHA-256(orion/v7|...)"))
        f.text(391, 166, h_label, size=10.5, fill=ac_col, bold=True, mono=True, anchor="mm")

        # CasStore below
        f.draw_db(346, 258, "CasStore", "actions/ + blob/9c/", accent=RGB["amber"])
        if i >= 15:
            f.rrect(448, 276, 548, 314, r=8, fill=(240, 253, 244), outline=RGB["emerald"], width=1.3)
            f.text(498, 295, "a7f3 -> 9c1e", size=10, fill=RGB["emerald"], bold=True, mono=True, anchor="mm")

        # Right: Worker Sandbox
        if i >= 24:
            f.draw_sandbox(648, 146, 278, 128, "node-1 · Worker Sandbox", "SKIPPED (0ms)", RGB["emerald"], (248, 250, 252), 0.0)
            f.text(787, 214, "No Raft write · No compile", size=10.5, fill=RGB["emerald"], bold=True, anchor="mm")
        elif 9 <= i <= 14:
            prog = ease_in_out((i - 9) / 5.0)
            f.draw_sandbox(648, 146, 278, 128, "node-1 · Worker Sandbox", "clang++ -c", RGB["blue"], (240, 249, 255), prog)
            f.text(787, 214, "Fetch inputs -> Compile -> .o", size=10, fill=(71, 85, 105), mono=True, anchor="mm")
        else:
            f.draw_sandbox(648, 146, 278, 128, "node-1 · Worker Sandbox", "idle", (100, 116, 139), (255, 255, 255), 0.0)

        # Static connectors
        f.arrow(160, 186, 250, 152, fill=(203, 213, 225), width=1.8)
        f.arrow(532, 174, 642, 198, fill=(203, 213, 225), width=1.8)
        f.arrow(391, 210, 391, 252, fill=(203, 213, 225), width=1.8)

        # Animated packets
        if i <= 4:
            t = ease_in_out(i / 4.0)
            f.hex_packet(lerp(164, 252, t), lerp(186, 152, t), 15, RGB["amber"], (146, 64, 14), "REQ")
        elif 6 <= i <= 9:
            t = ease_in_out((i - 6) / 3.0)
            f.hex_packet(lerp(532, 642, t), lerp(174, 198, t), 15, RGB["crimson"], (153, 27, 27), "RUN")
        elif 14 <= i <= 17:
            t = ease_in_out((i - 14) / 3.0)
            f.hex_packet(lerp(644, 444, t), lerp(230, 294, t), 15, RGB["blue"], (30, 64, 175), "9c1e")
        elif 18 <= i <= 23:
            t = ease_in_out((i - 18) / 5.0)
            f.hex_packet(lerp(164, 252, t), lerp(186, 152, t), 15, RGB["amber"], (146, 64, 14), "a7f3")
        elif 24 <= i <= 28:
            t = ease_in_out((i - 24) / 4.0)
            f.hex_packet(lerp(252, 164, t), lerp(174, 210, t), 16, RGB["emerald"], (22, 101, 52), "HIT")

        f.status_bar(status, scol, sbg)
        frames.append(f.finish())
    save_gif(frames, ANIM_DIR / "02-merkle-action-cache.gif", duration=135)


# ── GIF 3: Adaptive Speculation, CancelTask & SHA-256 Integrity Check ───────
def gen_gif_03_speculative_integrity():
    frames = []
    N = 32
    for i in range(N):
        f = SupersampledFrame(960, 440)
        if i <= 7:
            step = "STEP 1/5 · STRAGGLER DETECTED"
            status = "node-1 stalls on task_compile (age > max(2x median_ms, 1000ms) in LatencyTracker)"
            scol, sbg = RGB["amber"], (255, 251, 235)
        elif i <= 14:
            step = "STEP 2/5 · SPECULATIVE CLONE"
            status = "ClusterScheduler spawns clone on distinct healthy node-2 (is_speculative = true)"
            scol, sbg = RGB["blue"], (240, 249, 255)
        elif i <= 20:
            step = "STEP 3/5 · CLONE WINS RACE"
            status = "node-2 finishes first -> locks canonical_hashes_['compile'] = 8f2a.. (first-writer-wins)"
            scol, sbg = RGB["emerald"], (240, 253, 244)
        elif i <= 26:
            step = "STEP 4/5 · CANCEL LOSER"
            status = "cancel_worker (250ms loop) fires CancelTask('speculative-loser') to node-1"
            scol, sbg = RGB["violet"], (250, 245, 255)
        else:
            step = "STEP 5/5 · SHA-256 GUARD"
            status = "Late mismatched digest (dead..) rejected -> canonical 8f2a.. preserved + counter++"
            scol, sbg = RGB["crimson"], (254, 242, 242)

        f.banner("Orion · Adaptive Speculation, CancelTask & Integrity Guard", step, accent=RGB["crimson"])

        # Left: Head Scheduler + LatencyTracker
        f.rrect(28, 92, 316, 360, r=12, fill=(248, 250, 252), outline=RGB["crimson"], width=1.8)
        f.rect(28, 92, 316, 98, fill=RGB["crimson"])
        f.text(172, 116, "ClusterScheduler + LatencyTracker", size=11.5, fill=RGB["crimson"], bold=True, anchor="mm")

        # Latency meter bar
        f.text(44, 142, "node-1 elapsed vs 2x median:", size=10, fill=(71, 85, 105), mono=True)
        f.rrect(44, 160, 298, 178, r=6, fill=(226, 232, 240))
        bar_pct = clamp(0.25 + i * 0.055) if i < 20 else 1.0
        bcol = RGB["red"] if i >= 5 else RGB["amber"]
        f.rrect(44, 160, 44 + 254 * bar_pct, 178, r=6, fill=bcol)
        # Threshold marker at 60%
        f.line([(44 + 254 * 0.58, 155), (44 + 254 * 0.58, 183)], fill=RGB["ink"], width=2)
        f.text(44 + 254 * 0.58, 192, "2x med", size=9, fill=RGB["ink"], mono=True, anchor="mt")

        # Canonical hash box
        f.rrect(44, 224, 298, 286, r=8, fill=(255, 255, 255), outline=RGB["emerald"] if i >= 18 else (203, 213, 225), width=1.4)
        f.text(171, 242, "canonical_hashes_[compile]", size=10, fill=(71, 85, 105), mono=True, anchor="mm")
        ch_txt = "8f2a9c41.. (LOCKED)" if i >= 18 else "(pending first completion)"
        f.text(171, 266, ch_txt, size=11, fill=RGB["emerald"] if i >= 18 else (148, 163, 184), bold=True, mono=True, anchor="mm")

        # Guard status pill inside scheduler
        if i >= 27:
            f.rrect(44, 304, 298, 344, r=8, fill=(254, 242, 242), outline=RGB["red"], width=1.5)
            f.text(171, 324, "MISMATCH dead.. REJECTED!", size=10.5, fill=RGB["red"], bold=True, mono=True, anchor="mm")
        elif i >= 21:
            f.rrect(44, 304, 298, 344, r=8, fill=(250, 245, 255), outline=RGB["violet"], width=1.5)
            f.text(171, 324, "CancelTask -> node-1 queued", size=10.5, fill=RGB["violet"], bold=True, mono=True, anchor="mm")

        # Right top: node-1 (Straggler)
        n1_prog = clamp(0.15 + i * 0.015, 0.15, 0.42)
        if i >= 24:
            n1_txt, n1_col, n1_bg = "CANCELLED", RGB["red"], (254, 242, 242)
        elif i >= 6:
            n1_txt, n1_col, n1_bg = "STRAGGLER", RGB["amber"], (255, 251, 235)
        else:
            n1_txt, n1_col, n1_bg = "running slow", RGB["amber"], (255, 251, 235)
        f.draw_sandbox(586, 102, 340, 104, "node-1 (Original Attempt)", n1_txt, n1_col, n1_bg, n1_prog)
        f.text(602, 162, "task_id: compile_redis.o", size=10, fill=(71, 85, 105), mono=True)

        # Right bottom: node-2 (Speculative Clone)
        if i < 9:
            n2_txt, n2_col, n2_bg, n2_prog = "idle (standby)", (100, 116, 139), (255, 255, 255), 0.0
        elif i < 18:
            n2_prog = ease_in_out((i - 9) / 9.0)
            n2_txt, n2_col, n2_bg = "CLONE FAST", RGB["blue"], (240, 249, 255)
        else:
            n2_prog = 1.0
            n2_txt, n2_col, n2_bg = "WINNER 8f2a..", RGB["emerald"], (240, 253, 244)
        f.draw_sandbox(586, 244, 340, 104, "node-2 (Speculative Clone)", n2_txt, n2_col, n2_bg, n2_prog)
        f.text(602, 304, "Distinct node from NodeRegistry", size=10, fill=(71, 85, 105), mono=True)

        # Static links
        f.arrow(322, 154, 580, 154, fill=(203, 213, 225), width=1.8)
        f.arrow(322, 296, 580, 296, fill=(203, 213, 225), width=1.8)

        # Animated packets
        if 8 <= i <= 12:
            t = ease_in_out((i - 8) / 4.0)
            f.hex_packet(lerp(326, 580, t), 296, 16, RGB["blue"], (30, 64, 175), "CLN")
        elif 17 <= i <= 20:
            t = ease_in_out((i - 17) / 3.0)
            f.hex_packet(lerp(580, 326, t), 296, 16, RGB["emerald"], (22, 101, 52), "8f2a")
        elif 21 <= i <= 25:
            t = ease_in_out((i - 21) / 4.0)
            f.hex_packet(lerp(326, 580, t), 154, 16, RGB["violet"], (76, 29, 149), "X")
        elif 26 <= i <= 30:
            t = ease_in_out((i - 26) / 4.0)
            f.hex_packet(lerp(580, 326, t), 154, 16, RGB["red"], (153, 27, 27), "BAD")

        f.status_bar(status, scol, sbg)
        frames.append(f.finish())
    save_gif(frames, ANIM_DIR / "03-speculative-integrity.gif", duration=135)


# ── GIF 4: Raft Batched Quorum Commit & Dead-Node Eviction Recovery ─────────
def gen_gif_04_raft_failover_reclaim():
    frames = []
    N = 32
    for i in range(N):
        f = SupersampledFrame(960, 440)
        if i <= 8:
            step = "STEP 1/5 · RAFT BATCH QUORUM"
            status = "head-0 flushes LogEntryBatch (<=128 / 10ms) via parallel AppendEntries -> 2/3 commit"
            scol, sbg = RGB["crimson"], (254, 242, 242)
        elif i <= 14:
            step = "STEP 2/5 · WORKER DISPATCH"
            status = "Leader dispatches task T7 to node-1 while workers send Heartbeat RPCs every 2s"
            scol, sbg = RGB["blue"], (240, 249, 255)
        elif i <= 20:
            step = "STEP 3/5 · NODE CRASH & TTL"
            status = "node-1 dies silently -> misses heartbeats > 10s TTL -> NodeRegistry::sweep_expired()"
            scol, sbg = RGB["red"], (254, 242, 242)
        elif i <= 26:
            step = "STEP 4/5 · EVICTION RECLAIM"
            status = "on_node_evicted('node-1') re-queues T7 with jittered exponential backoff -> node-2"
            scol, sbg = RGB["amber"], (255, 251, 235)
        else:
            step = "STEP 5/5 · RECOVERED"
            status = "node-2 executes attempt #2 & commits canonical SHA-256 — zero lost DAG progress"
            scol, sbg = RGB["emerald"], (240, 253, 244)

        f.banner("Orion · Raft Quorum Replication & Dead-Node Reclamation", step, accent=RGB["emerald"])

        # Left Zone: 3-Replica Raft Triad
        f.rrect(24, 80, 412, 376, r=12, fill=(255, 247, 246), outline=RGB["crimson"], width=1.6)
        f.text(40, 96, "3-REPLICA RAFT HEADS", size=10, fill=RGB["crimson"], bold=True)

        f.draw_server(48, 152, "head-0", "Leader T=3", accent=RGB["crimson"],
                      badge=("LEADER", RGB["crimson"], (254, 226, 226)))
        f.draw_server(272, 108, "head-1", "", accent=RGB["blue"],
                      badge=("QUORUM OK" if i >= 6 else "SYNCING", RGB["emerald"] if i >= 6 else RGB["blue"],
                             (220, 252, 231) if i >= 6 else (224, 242, 254)))
        f.draw_server(272, 260, "head-2", "", accent=RGB["blue"],
                      badge=("QUORUM OK" if i >= 6 else "SYNCING", RGB["emerald"] if i >= 6 else RGB["blue"],
                             (220, 252, 231) if i >= 6 else (224, 242, 254)))

        f.arrow(150, 170, 266, 148, fill=(203, 213, 225), width=1.8)
        f.arrow(150, 214, 266, 300, fill=(203, 213, 225), width=1.8)

        # Right Zone: Worker Nodes + Eviction
        f.rrect(510, 80, 936, 376, r=12, fill=(240, 253, 244), outline=RGB["emerald"], width=1.6)
        f.text(526, 96, "WORKER FLEET (TTL=10s · MAX 3 ATTEMPTS)", size=10, fill=RGB["emerald"], bold=True)

        node1_dead = i >= 15
        n1_state = "EVICTED (>10s TTL)" if i >= 19 else ("HEARTBEAT LOST!" if node1_dead else ("T7 attempt #1" if i >= 11 else "alive (HB 2s)"))
        n1_col = RGB["red"] if node1_dead else RGB["blue"]
        n1_bg = (254, 242, 242) if node1_dead else (255, 255, 255)
        n1_prog = 0.0 if i < 11 else (0.35 if node1_dead else ease_in_out((i - 11) / 4.0) * 0.35)
        f.draw_sandbox(536, 128, 376, 96, "node-1 · :6001", n1_state, n1_col, n1_bg, n1_prog)
        if node1_dead:
            f.text(552, 180, "in_flight_['T7'] reclaimed -> requeued", size=9.8, fill=RGB["red"], mono=True)
        else:
            f.text(552, 180, "Heartbeat every 2s -> NodeRegistry", size=9.8, fill=(71, 85, 105), mono=True)

        if i < 23:
            n2_state, n2_col, n2_bg, n2_prog = "healthy (standby)", RGB["emerald"], (255, 255, 255), 0.0
        elif i < 29:
            n2_state, n2_col, n2_bg = "T7 attempt #2", RGB["amber"], (255, 251, 235)
            n2_prog = ease_in_out((i - 23) / 6.0)
        else:
            n2_state, n2_col, n2_bg, n2_prog = "T7 COMPLETE", RGB["emerald"], (240, 253, 244), 1.0
        f.draw_sandbox(536, 252, 376, 96, "node-2 · :6001", n2_state, n2_col, n2_bg, n2_prog)
        f.text(552, 304, "Jittered backoff: 100ms * 2^(a-1) * U(0.5,1.5)", size=9.5, fill=(71, 85, 105), mono=True)

        # Bridge between Head and Workers
        f.arrow(416, 180, 530, 176, fill=(203, 213, 225), width=1.8)
        f.arrow(416, 260, 530, 298, fill=(203, 213, 225), width=1.8)

        # Animated packets
        if i <= 6:
            t = ease_in_out(i / 6.0)
            f.hex_packet(lerp(158, 266, t), lerp(168, 148, t), 14, RGB["crimson"], (153, 27, 27), "LOG")
            f.hex_packet(lerp(158, 266, t), lerp(218, 300, t), 14, RGB["crimson"], (153, 27, 27), "LOG")
        elif 9 <= i <= 13:
            t = ease_in_out((i - 9) / 4.0)
            f.hex_packet(lerp(418, 530, t), lerp(180, 176, t), 15, RGB["blue"], (30, 64, 175), "T7")
        elif 19 <= i <= 24:
            t = ease_in_out((i - 19) / 5.0)
            f.hex_packet(lerp(418, 530, t), lerp(260, 298, t), 15, RGB["amber"], (146, 64, 14), "R#2")
        elif i >= 29:
            t = ease_in_out((i - 29) / 2.0)
            f.hex_packet(lerp(530, 418, t), lerp(298, 260, t), 15, RGB["emerald"], (22, 101, 52), "OK")

        f.status_bar(status, scol, sbg)
        frames.append(f.finish())
    save_gif(frames, ANIM_DIR / "04-raft-failover-reclaim.gif", duration=135)


def main():
    print(f"[Orion] Generating architecture visuals in {DIAG_DIR} ...")
    build_01_system_architecture()
    build_02_layered_core_runtime()
    build_03_merkle_cas_pipeline()
    build_04_raft_ha_control_plane()
    build_05_resilience_speculation_engine()
    build_06_observability_k8s_topology()
    print("[Orion] Generated 6 SVG + 6 Excalidraw v2 diagrams.")

    gen_gif_01_dag_dispatch()
    gen_gif_02_merkle_cache()
    gen_gif_03_speculative_integrity()
    gen_gif_04_raft_failover_reclaim()
    print("[Orion] Generated 4 2x-supersampled LANCZOS animated GIFs.")


if __name__ == "__main__":
    main()
