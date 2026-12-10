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
DARK = dict(page="#0d1117", card="#161b22", border="#30363d", ink="#e6edf3", dim="#9198a1", faint="#7d8590",
            accent="#ffb066", accent_strong="#ffcf94", residency="#b9a3d9", pill_fill="#ffb066", pill_text="#0d1117", glow=".28")
LIGHT = dict(page="#ffffff", card="#f6f8fa", border="#d0d7de", ink="#1f2328", dim="#59636e", faint="#6e7781",
             accent="#bc4c00", accent_strong="#bc4c00", residency="#8250df", pill_fill="#bc4c00", pill_text="#ffffff", glow=".14")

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

PORTFOLIO = "https://lucas-av.github.io"
_P = [
    ("ticketz", "SAAS AUTORAL", "Ticketz", "Sugestões de clientes viram cards do JIRA: widget embutível, triagem com IA, multi-tenant e Stripe.",
     "530+ testes · CI em 4 jobs", "Java 21 · Spring Boot 3 · Angular 18 · PostgreSQL · RabbitMQ", "Demo ao vivo ↗", "https://lucas-av.github.io/ticketz/", True),
    ("confereai", "RESIDÊNCIA EM IA", "ConfereAI", "Investiga notícias com o usuário e devolve uma Matriz de Confiança com evidência por critério.",
     "~975 testes · LLM local", "Python · FastAPI · Ollama · extensão Chrome/Firefox", "Docs ↗", "https://lucas-av.github.io/ConfereAI/", True),
    ("carristas", "PRODUÇÃO COMERCIAL", "Carristas ERP", "ERP automotivo: ordens de serviço, finanças, NF-e e estoque, em uso por clientes reais.",
     "527 endpoints · NF-e", "PHP · Laravel · Vue 3 · MySQL · AWS", "Ver no portfólio ↗", PORTFOLIO, True),
    ("packtrack", "SOLO EM 14 DIAS", "PackTrack", "Rastreamento de encomendas com avisos por WhatsApp, Telegram, Discord e e-mail, em tempo real.",
     "125 endpoints · 14 dias", "Laravel · Vue 3 · WebSockets", "Página ↗", "https://lucas-av.github.io/packtrack/", True),
    ("nova", "AUTORAL · PRIVADO", "Nova Workspace", "Quadro infinito com vários agentes de IA, terminais e notas lado a lado.",
     "486 commits · v0.7", "Electron · TypeScript", None, PORTFOLIO, False),
    ("runic", "AUTORAL · PRIVADO", "Runic", "Criar jogos em Godot com agentes de IA: servidor MCP e skills próprias.",
     "1.200+ commits · 12 skills", "Electron · Godot 4 · MCP", None, PORTFOLIO, False),
    ("syntonia", "RESIDÊNCIA EM IA", "SyntonIA", "Recomendação musical conversacional: LLM entende o pedido, KNN escolhe as faixas.",
     "128.830 faixas · 118 gêneros", "Python · Pandas · scikit-learn", "Docs ↗", "https://lucas-av.github.io/SyntonIA/", False),
    # "Mais projetos" (inside <details>): same small card
    ("autodoc", "AUTOMAÇÃO · IA LOCAL", "Autodocumentação", "Lê o histórico do Git e envia por e-mail o resumo semanal de cada projeto.",
     "Toda terça, automático", "n8n · OpenClaw · IA local", None, PORTFOLIO, False),
    ("klipper", "IOT · IMPRESSÃO 3D", "Unified Klipper Control", "Painel mobile para monitorar e controlar várias impressoras 3D Klipper.",
     "Câmera ao vivo", "Flutter · Python · Raspberry Pi", None, PORTFOLIO, False),
    ("alertarua", "TCC", "AlertaRua", "Monitoramento e alerta antecipado de alagamentos urbanos.",
     "Equipe de 6", "React Native · TypeScript · GitLab CI/CD", None, PORTFOLIO, False),
    ("lifekeeper", "APP PUBLICADO", "LifeKeeper", "Utilitário para partidas de board games, com até 6 jogadores.",
     "Google Play Store", "Flutter · Firebase", None, PORTFOLIO, False),
    ("hackatrack", "HACKATRUCK · ELDORADO", "HackaTrack", "App iOS nativo para check-in de equipamentos por aproximação.",
     "NFC + Arduino", "Swift · SwiftUI · Arduino · NFC", None, PORTFOLIO, False),
    ("mymusic", "INTEGRAÇÃO DE APIS", "MyMusic", "App que integra as APIs oficiais do Spotify e do YouTube.",
     "Spotify + YouTube", "Flutter · Spotify API · YouTube API", None, PORTFOLIO, False),
]
CONTENT["projects"] = [
    dict(zip(("key", "kicker", "name", "desc", "metric", "stack", "cta", "link", "large"), r), file=f"project-{r[0]}") for r in _P
]
CONTENT["timeline"] = [
    {"role": "Residente em IA", "org": "Instituto Eldorado · LabLivre UnB", "date": "ago 2026 – atual",
     "desc": "ConfereAI e SyntonIA, em equipe, com entregas avaliadas."},
    {"role": "Desenvolvedor Full Stack", "org": "Carristas", "date": "ago 2025 – atual",
     "desc": "ERP em produção: 434 tasks, NF-e e regras fiscais, 253 correções em legado."},
    {"role": "Dev APEX & PL/SQL (estágio)", "org": "ANTAQ", "date": "jul 2024 – ago 2025",
     "desc": "Monitoramento do tráfego aquaviário federal com dashboards em tempo real."},
]
CONTENT["stack"] = [
    ("Backend", "PHP · Laravel · Java · Spring Boot · Node.js · Python · FastAPI"),
    ("Frontend", "Vue 3 · Angular · React · TypeScript · Tailwind · Three.js"),
    ("Dados", "PostgreSQL · MySQL · Oracle PL/SQL · Redis · RabbitMQ"),
    ("IA", "Claude API · Ollama · MCP · agentes e subagentes · RAG"),
    ("Infra", "Docker · AWS · GitHub Actions · GitLab CI · Pest · Vitest"),
    ("Mobile & jogos", "Flutter · React Native · Swift · Godot 4"),
]
CONTENT["about"] = ("Construo sistemas web do banco de dados à interface e uso agentes de IA todos os dias "
                    "(Claude Code, Codex, Antigravity), com skills e servidores MCP próprios. Inglês avançado (C1).")
CONTENT["cta"] = {"title": "Vamos conversar?", "sub": "Aberto a vagas em engenharia de software e IA."}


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


def font_css(text: str, families=("Fraunces", "Inter"), weights=(400, 500)) -> str:
    faces = [
        ("Fraunces", 400, _instance("Fraunces", wght=400, opsz=72, SOFT=0, WONK=0)),
        ("Inter", 400, _instance("Inter", wght=400, opsz=14)),
        ("Inter", 500, _instance("Inter", wght=500, opsz=14)),
    ]
    return "".join(
        f"@font-face{{font-family:'{fam}';font-weight:{w};src:url(data:font/woff;base64,{_woff_b64(f, text)}) format('woff');}}"
        for fam, w, f in faces
        if fam in families and w in weights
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


def card_svg(width: int, height: int, body: str, text: str, pal: dict) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
        f"<style>{font_css(text)}</style>"
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="12" fill="{pal["card"]}" stroke="{pal["border"]}"/>'
        f"{body}</svg>"
    )


def pill_svg(label: str, primary: bool, pal: dict) -> str:
    # ponytail: width estimated from char count (~7.4px/char at 13px Inter 500); measure glyph advances if it clips
    w, h = round(len(label) * 7.4 + 36), 36
    fill, stroke, color = (pal["pill_fill"], pal["pill_fill"], pal["pill_text"]) if primary else (pal["card"], pal["border"], pal["ink"])
    body = (
        f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{h // 2}" fill="{fill}" stroke="{stroke}"/>'
        f'<text x="{w / 2}" y="22.5" text-anchor="middle" font-family="Inter" font-weight="500" font-size="13" fill="{color}">{escape(label)}</text>'
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
        f"<style>{font_css(label, ['Inter'], (500,))}</style>{body}</svg>"
    )


def kpi_svg(source: str, value: str, label: str, desc: str, residency: bool, pal: dict) -> str:
    lines = wrap(desc, DESC_WRAP)
    desc_svg = "".join(
        f'<text x="16" y="{104 + 15 * i}" font-family="Inter" font-weight="400" font-size="11.5" fill="{pal["dim"]}">{escape(l)}</text>'
        for i, l in enumerate(lines)
    )
    src_color = pal["residency" if residency else "faint"]
    body = (
        f'<text x="16" y="26" font-family="Inter" font-weight="500" font-size="9.5" letter-spacing="0.16em" '
        f'fill="{src_color}">{escape(source)}</text>'
        f'<text x="16" y="64" font-family="Fraunces" font-weight="400" font-size="30" fill="{pal["accent_strong"]}">{escape(value)}</text>'
        f'<text x="16" y="84" font-family="Inter" font-weight="500" font-size="12" fill="{pal["ink"]}">{escape(label)}</text>'
        f"{desc_svg}"
    )
    return card_svg(280, 128, body, source + value + label + desc, pal)


def _t(x, y, txt, fam, size, fill, weight=400, extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{fam}" font-weight="{weight}" font-size="{size}" fill="{fill}"{extra}>'
            f"{escape(txt)}</text>")


def project_svg(kicker, name, desc, metric, stack, cta, large, pal):
    w, h = (420, 200) if large else (280, 200)
    lines = wrap(desc, 52 if large else 34)
    y0 = 90 if large else 84
    body = _t(16, 26, kicker, "Inter", 9.5, pal["residency"] if kicker.startswith("RESIDÊNCIA") else pal["faint"], 500, ' letter-spacing="0.16em"')
    body += _t(16, 62 if large else 58, name, "Fraunces", 24 if large else 22, pal["ink"])
    body += "".join(_t(16, y0 + 18 * i, l, "Inter", 12, pal["dim"]) for i, l in enumerate(lines))
    body += _t(16, h - 50, metric, "Inter", 12, pal["accent"], 500)
    body += _t(16, h - 24, stack, "Inter", 10.5, pal["faint"])
    if cta:
        pw = round(len(cta) * 6.4 + 24)  # ponytail: char-count width estimate, same as pill_svg
        body += (f'<rect x="{w - 16 - pw}.5" y="12.5" width="{pw}" height="24" rx="12" fill="none" stroke="{pal["accent"]}" stroke-opacity=".5"/>'
                 + _t(w - 16 - pw / 2, 28.5, cta, "Inter", 11, pal["accent"], 500, ' text-anchor="middle"'))
    return card_svg(w, h, body, kicker + name + desc + metric + stack + (cta or ""), pal)


def timeline_svg(items, pal):
    rh, h = 84, 28 + 84 * len(items)
    body = f'<line x1="32" y1="32" x2="32" y2="{32 + rh * (len(items) - 1)}" stroke="{pal["border"]}" stroke-width="2"/>'
    txt = ""
    for i, it in enumerate(items):
        y = 38 + rh * i
        body += (f'<circle cx="32" cy="{y - 6}" r="10" fill="{pal["accent"]}" fill-opacity=".16"/>'
                 f'<circle cx="32" cy="{y - 6}" r="5" fill="{pal["accent"]}"/>')
        body += _t(60, y, it["role"], "Fraunces", 19, pal["ink"])
        body += _t(60, y + 20, it["org"], "Inter", 12, pal["accent"], 500)
        body += _t(60, y + 40, it["desc"], "Inter", 12.5, pal["dim"])
        body += _t(816, y, it["date"], "Inter", 11.5, pal["faint"], 400, ' text-anchor="end"')
        txt += "".join(it.values())
    return card_svg(840, h, body, txt, pal)


def stack_svg(rows, pal):
    body = "".join(
        _t(28, 38 + 34 * i, k.upper(), "Inter", 10, pal["faint"], 500, ' letter-spacing="0.16em"') + _t(190, 38 + 34 * i, v, "Inter", 13.5, pal["ink"])
        for i, (k, v) in enumerate(rows)
    )
    return card_svg(840, 32 + 34 * len(rows), body, "".join(k.upper() + v for k, v in rows), pal)


def cta_svg(pal):
    c = CONTENT["cta"]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="840" height="150" viewBox="0 0 840 150">'
        f"<style>{font_css(c['title'] + c['sub'])}</style>"
        f'<defs><radialGradient id="g" cx="50%" cy="0%" r="70%"><stop offset="0" stop-color="{pal["accent"]}" stop-opacity="{pal["glow"]}"/>'
        f'<stop offset="1" stop-color="{pal["accent"]}" stop-opacity="0"/></radialGradient></defs>'
        f'<rect width="840" height="150" rx="12" fill="{pal["card"]}" stroke="{pal["border"]}"/><rect width="840" height="150" rx="12" fill="url(#g)"/>'
        + _t(420, 74, c["title"], "Fraunces", 34, pal["ink"], 400, ' text-anchor="middle"')
        + _t(420, 106, c["sub"], "Inter", 14.5, pal["dim"], 400, ' text-anchor="middle"')
        + "</svg>"
    )


def heading_svg(text, pal):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="840" height="44" viewBox="0 0 840 44">'
        f"<style>{font_css(text, ['Fraunces'])}</style>"
        f'<rect width="840" height="44" rx="12" fill="{pal["page"]}"/>'
        + _t(16, 27, text, "Fraunces", 22, pal["ink"])
        + f'<rect x="16" y="36" width="36" height="2" rx="1" fill="{pal["accent"]}"/></svg>'
    )


def about_svg(text, pal):
    lines = wrap(text, 100)
    h = 40 + 24 * len(lines)
    body = "".join(_t(420, 34 + 24 * i, l, "Inter", 14, pal["ink"], 400, ' text-anchor="middle"') for i, l in enumerate(lines))
    return card_svg(840, h, body, text, pal)


def build(out_dir: Path) -> list:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for suffix, pal in (("", DARK), ("-light", LIGHT)):
        jobs = [(p["file"], pill_svg(p["label"], p["primary"], pal)) for p in CONTENT["pills"]]
        jobs += [(k["file"], kpi_svg(k["source"], k["value"], k["label"], k["desc"], k["residency"], pal)) for k in CONTENT["kpis"]]
        jobs += [(k["file"], project_svg(*(k[f] for f in ("kicker", "name", "desc", "metric", "stack", "cta", "large")), pal)) for k in CONTENT["projects"]]
        jobs += [("timeline", timeline_svg(CONTENT["timeline"], pal)), ("stack", stack_svg(CONTENT["stack"], pal)),
                 ("about", about_svg(CONTENT["about"], pal)), ("cta", cta_svg(pal))]
        jobs += [(f"heading-{n}", heading_svg(t, pal)) for n, t in (("projetos", "Projetos"), ("trajetoria", "Trajetória"), ("stack", "Stack"))]
        for name, svg in jobs:
            p = out_dir / f"{name}{suffix}.svg"
            p.write_text(svg, encoding="utf-8")
            paths.append(p)
    return paths


if __name__ == "__main__":
    for p in build(ROOT / "assets" / "a"):
        print(p.relative_to(ROOT))
