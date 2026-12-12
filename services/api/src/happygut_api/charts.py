"""Static SVG charts for the evaluation reports and slides (no plotting library needed).

Colours follow the validated reference palette (blue for the app's current Pattern Finder, orange for the
older one); text uses text inks, never series colours; every mark has a <title> tooltip; and the
caveat "simulated" sits on the chart itself, so it travels with the image.
"""

from __future__ import annotations

from html import escape
from pathlib import Path

SURFACE = "#ffffff"
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e6e6e6"
BLUE = "#257de0"  # v0.2, the version the app uses
ORANGE = "#f47230"  # v0.1
FONT = "font-family=\"system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif\""


def _pct(x: float) -> str:
    return f"{round(100 * x)}%"


def _svg(width: int, height: int, title: str, body: list[str]) -> str:
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'{FONT} role="img" aria-label="{escape(title)}">',
        f'<rect width="{width}" height="{height}" fill="{SURFACE}"/>',
        *body,
        "</svg>",
    ])


def _text(x: float, y: float, s: str, size: int = 12, color: str = TEXT, anchor: str = "start",
          weight: int = 400) -> str:
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
            f'font-weight="{weight}">{escape(s)}</text>')


def mistakes_svg(summary: dict, lang: str = "en") -> str:
    """Dot plot: food triggers found after 120 days, one row per diary condition, v0.1 and v0.2."""
    rows = summary["conditions"]
    w, left, right = 640, 268, 56
    top, row_h = 92, 30
    h = top + row_h * len(rows) + 58
    top_v = 0.8 if max(max(r['v0.1']['food_recall'] or 0, r['v0.2']['food_recall'] or 0) for r in rows) <= 0.72 else 1.0
    x = lambda v: left + v / top_v * (w - left - right)  # noqa: E731 (0..top_v → px)
    label_key = "label_bn" if lang == "bn" else "label"
    title = ("ডায়েরির কোন ভুলে খাবারের ট্রিগার সবচেয়ে বেশি হারায়" if lang == "bn"
             else "Food triggers found after 120 days, by diary mistake")
    sub = (f"{summary['patients']}টি সিমুলেটেড রোগী · একবারে একটি ভুল চালু · {summary['food_triggers']}টি লুকানো খাবারের ট্রিগার"
           if lang == "bn" else
           f"{summary['patients']} simulated patients · one mistake switched on at a time · "
           f"{summary['food_triggers']} hidden food triggers")
    body = [_text(16, 28, title, 16, weight=600), _text(16, 48, sub, 12, TEXT_2)]
    # legend
    lx = 16
    for color, name in ((BLUE, "Pattern Finder v0.2 (in the app)" if lang != "bn" else "প্যাটার্ন ফাইন্ডার v0.2 (অ্যাপে)"),
                        (ORANGE, "v0.1 (older)" if lang != "bn" else "v0.1 (পুরোনো)")):
        body += [f'<circle cx="{lx + 5}" cy="68" r="5" fill="{color}"/>', _text(lx + 15, 72, name, 12, TEXT_2)]
        lx += 250
    # grid
    for t in [i / 10 for i in range(0, int(top_v * 10) + 1, 2)]:
        body.append(f'<line x1="{x(t):.1f}" y1="{top - 8}" x2="{x(t):.1f}" y2="{top + row_h * len(rows) - 6}" '
                    f'stroke="{GRID}" stroke-width="1"/>')
        body.append(_text(x(t), top + row_h * len(rows) + 10, _pct(t), 11, TEXT_2, "middle"))
    for n, r in enumerate(rows):
        cy = top + n * row_h + 8
        last = r["key"] == "all"
        if last:
            body.append(f'<line x1="16" y1="{cy - 17}" x2="{w - 16}" y2="{cy - 17}" stroke="{GRID}" stroke-width="1"/>')
        body.append(_text(left - 12, cy + 4, r[label_key], 12, TEXT, "end", 600 if last or r["key"] == "clean" else 400))
        a, b = r["v0.1"]["food_recall"] or 0.0, r["v0.2"]["food_recall"] or 0.0
        body.append(f'<line x1="{x(min(a, b)):.1f}" y1="{cy}" x2="{x(max(a, b)):.1f}" y2="{cy}" stroke="{GRID}" '
                    f'stroke-width="2" stroke-linecap="round"/>')
        for v, color, ver in ((a, ORANGE, "v0.1"), (b, BLUE, "v0.2")):
            d = r[ver]
            tip = f"{r['label']}, {ver}: {d['food_found']} of {d['food_of']} food triggers found ({_pct(v)})"
            body.append(f'<circle cx="{x(v):.1f}" cy="{cy}" r="5.5" fill="{color}" stroke="{SURFACE}" stroke-width="2">'
                        f'<title>{escape(tip)}</title></circle>')
        body.append(_text(x(max(a, b)) + 12, cy + 4, _pct(b), 12, TEXT, "start", 600))
    foot = top + row_h * len(rows) + 34
    note = ("সিমুলেটেড ডেটা, আসল রোগী নয়। ভুলের হারগুলো আমাদের অনুমান।" if lang == "bn"
            else "Simulated data, not real patients. The mistake rates are our assumptions. Label: v0.2 value.")
    body.append(_text(16, foot, note, 11, TEXT_2))
    return _svg(w, h, title, body)


def curve_svg(summary: dict, lang: str = "en") -> str:
    """Line chart: share of hidden contributors found by weeks of diary, with 95% bands."""
    pts = summary["curve"]
    w, h = 640, 380
    left, right, top, bottom = 52, 150, 76, 70
    weeks_max = pts[-1]["weeks"]
    x = lambda wk: left + (wk / weeks_max) * (w - left - right)  # noqa: E731
    y = lambda v: top + (1 - v) * (h - top - bottom)  # noqa: E731
    title = ("ডায়েরি যত লম্বা, তত বেশি প্যাটার্ন ধরা পড়ে" if lang == "bn"
             else "Hidden contributors found, by weeks of diary")
    sub = (f"{summary['patients']}টি সিমুলেটেড রোগী, বাস্তবসম্মত ভুলসহ ডায়েরি · প্যাটার্ন ফাইন্ডার v0.2 · ছায়া = ৯৫% ব্যবধান"
           if lang == "bn" else
           f"{summary['patients']} simulated patients with realistic diary mistakes · Pattern Finder v0.2 · "
           "band = 95% interval")
    body = [_text(16, 28, title, 16, weight=600), _text(16, 48, sub, 12, TEXT_2)]
    for t in (0, 0.2, 0.4, 0.6, 0.8, 1.0):
        body.append(f'<line x1="{left}" y1="{y(t):.1f}" x2="{w - right}" y2="{y(t):.1f}" stroke="{GRID}" stroke-width="1"/>')
        body.append(_text(left - 8, y(t) + 4, _pct(t), 11, TEXT_2, "end"))
    for p in pts:
        body.append(_text(x(p["weeks"]), h - bottom + 18, str(p["weeks"]), 11, TEXT_2, "middle"))
    body.append(_text((left + w - right) / 2, h - bottom + 38, "ডায়েরির সপ্তাহ" if lang == "bn" else "Weeks of diary", 12, TEXT_2,
                      "middle"))
    series = (
        ("all", BLUE, "খাবার ও অভ্যাস মিলিয়ে" if lang == "bn" else "Food and habits",
         "all_recall", "all_recall_interval", "all_found", "all_of"),
        ("food", ORANGE, "খাবারের ট্রিগার" if lang == "bn" else "Food triggers",
         "food_recall", "food_recall_interval", "food_found", "food_of"),
    )
    for _key, color, name, k, ki, kf, ko in series:
        band = [(x(p["weeks"]), y(p[ki][1])) for p in pts] + [(x(p["weeks"]), y(p[ki][0])) for p in reversed(pts)]
        body.append(f'<polygon points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in band)}" fill="{color}" '
                    f'fill-opacity="0.12"/>')
        line = " ".join(f"{x(p['weeks']):.1f},{y(p[k]):.1f}" for p in pts)
        body.append(f'<polyline points="{line}" fill="none" stroke="{color}" stroke-width="2" '
                    f'stroke-linejoin="round" stroke-linecap="round"/>')
        for p in pts:
            lo, hi = p[ki]
            tip = (f"{name}, week {p['weeks']}: {p[kf]} of {p[ko]} found ({_pct(p[k])}; 95% interval "
                   f"{_pct(lo)}-{_pct(hi)})")
            body.append(f'<circle cx="{x(p["weeks"]):.1f}" cy="{y(p[k]):.1f}" r="4.5" fill="{color}" '
                        f'stroke="{SURFACE}" stroke-width="2"><title>{escape(tip)}</title></circle>')
        end = pts[-1]
        ex, ey = x(end["weeks"]), y(end[k])
        body.append(_text(ex + 10, ey - 2, _pct(end[k]), 13, TEXT, "start", 600))
        body.append(_text(ex + 10, ey + 13, name, 11, TEXT_2))
    note = ("সিমুলেটেড ডেটা, আসল রোগী নয়।" if lang == "bn"
            else "Simulated data, not real patients. Found = called a likely contributor.")
    body.append(_text(16, h - 12, note, 11, TEXT_2))
    return _svg(w, h, title, body)


def write_charts(summary: dict, folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, make in (("mistakes", mistakes_svg), ("learning_curve", curve_svg)):
        for lang in ("en", "bn"):
            p = folder / (f"{name}.svg" if lang == "en" else f"{name}.bn.svg")
            p.write_text(make(summary, lang) + "\n", encoding="utf-8")
            paths.append(p)
    return paths
