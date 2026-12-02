"""Generate the self-contained SVG assets for the GitHub profile README (variant A)."""
import base64, io, sys
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "tools" / "fonts"

DESC_WRAP = 40  # brief said 44, but 44 chars of Inter 11.5px overflow the 280px card
PAPER, CARD, BORDER, INK = "#0e0d0b", "#14110e", "#2f241b", "#f4f0e6"
DIM, FAINT, EMBER_LIGHT, RESIDENCY = "#a8a29a", "#8a847c", "#ffcf94", "#b9a3d9"

CONTENT = {
    "pills": [
        {"file": "pill-portfolio", "label": "Portfólio ↗", "primary": True, "url": "https://lucas-av.github.io"},
        {"file": "pill-cv", "label": "Currículo PDF", "primary": False, "url": "https://lucas-av.github.io/curriculo-lucas-vilela.pdf"},
        {"file": "pill-linkedin", "label": "LinkedIn", "primary": False, "url": "https://www.linkedin.com/in/lucasvilela-dev/"},
        {"file": "pill-email", "label": "E-mail", "primary": False, "url": "mailto:lucasvilela2014@gmail.com"},
    ],
    "kpis": [
        {"file": "kpi-carristas-tasks", "source": "CARRISTAS", "value": "434 tasks", "label": "ERP em produção",
         "desc": "oficinas e lojas reais · fiscal (NF-e), finanças e estoque", "residency": False},
        {"file": "kpi-confereai", "source": "RESIDÊNCIA IA", "value": "45/48", "label": "alta precisão",
         "desc": "casos de avaliação na faixa esperada · ConfereAI com LLM local", "residency": True},
        {"file": "kpi-carristas-api", "source": "CARRISTAS", "value": "527 endpoints", "label": "API REST do ERP",
         "desc": "e 253 correções em código legado em produção", "residency": False},
    ],
}


@lru_cache(maxsize=None)
def _instance(name, **axes):
    return instancer.instantiateVariableFont(TTFont(FONTS / f"{name}.ttf"), axes)


def _woff_b64(font, text):
    opts = subset.Options(flavor="woff", layout_features=["kern", "liga"], notdef_outline=True)
    sub = subset.Subsetter(opts)
    sub.populate(text=text + " ")
    f = TTFont(io.BytesIO(_save(font)))  # copy: subsetting mutates
    sub.subset(f)
    f.flavor = "woff"
    buf = io.BytesIO()
    f.save(buf)
    return base64.b64encode(buf.getvalue()).decode()


def _save(font):
    buf = io.BytesIO()
    font.save(buf)
    return buf.getvalue()


def font_css(text: str, families=("Fraunces", "Inter")) -> str:
    faces = [
        ("Fraunces", 400, _instance("Fraunces", wght=400, opsz=72, SOFT=0, WONK=0)),
        ("Inter", 400, _instance("Inter", wght=400, opsz=14)),
        ("Inter", 500, _instance("Inter", wght=500, opsz=14)),
    ]
    return "".join(
        f"@font-face{{font-family:'{fam}';font-weight:{w};src:url(data:font/woff;base64,{_woff_b64(f, text)}) format('woff');}}"
        for fam, w, f in faces
        if fam in families
    )


def wrap(text: str, max_chars: int) -> list:
    lines, cur = [], ""
    for word in text.split():
        if cur and len(cur) + 1 + len(word) > max_chars:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    return lines + [cur] if cur else lines


def card_svg(width: int, height: int, body: str, text: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
        f"<style>{font_css(text)}</style>"
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="12" fill="{CARD}" stroke="{BORDER}"/>'
        f"{body}</svg>"
    )


def pill_svg(label: str, primary: bool) -> str:
    # ponytail: width estimated from char count (~7.4px/char at 13px Inter 500); measure glyph advances if it clips
    w, h = round(len(label) * 7.4 + 36), 36
    fill, stroke, color = (INK, INK, PAPER) if primary else (CARD, BORDER, INK)
    body = (
        f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{h // 2}" fill="{fill}" stroke="{stroke}"/>'
        f'<text x="{w / 2}" y="22.5" text-anchor="middle" font-family="Inter" font-weight="500" font-size="13" fill="{color}">{escape(label)}</text>'
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
        f"<style>{font_css(label, ['Inter'])}</style>{body}</svg>"
    )


def kpi_svg(source: str, value: str, label: str, desc: str, residency: bool) -> str:
    lines = wrap(desc, DESC_WRAP)
    desc_svg = "".join(
        f'<text x="16" y="{104 + 15 * i}" font-family="Inter" font-weight="400" font-size="11.5" fill="{DIM}">{escape(l)}</text>'
        for i, l in enumerate(lines)
    )
    body = (
        f'<text x="16" y="26" font-family="Inter" font-weight="500" font-size="9.5" letter-spacing="0.16em" '
        f'fill="{RESIDENCY if residency else FAINT}">{escape(source)}</text>'
        f'<text x="16" y="64" font-family="Fraunces" font-weight="400" font-size="30" fill="{EMBER_LIGHT}">{escape(value)}</text>'
        f'<text x="16" y="84" font-family="Inter" font-weight="500" font-size="12" fill="{INK}">{escape(label)}</text>'
        f"{desc_svg}"
    )
    return card_svg(280, 128, body, source + value + label + desc)


def build(out_dir: Path) -> list:
    out_dir.mkdir(parents=True, exist_ok=True)
    jobs = [(p["file"], pill_svg(p["label"], p["primary"])) for p in CONTENT["pills"]]
    jobs += [(k["file"], kpi_svg(k["source"], k["value"], k["label"], k["desc"], k["residency"])) for k in CONTENT["kpis"]]
    paths = []
    for name, svg in jobs:
        p = out_dir / f"{name}.svg"
        p.write_text(svg, encoding="utf-8")
        paths.append(p)
    return paths


if __name__ == "__main__":
    for p in build(ROOT / "assets" / "a"):
        print(p.relative_to(ROOT))
