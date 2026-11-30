"""Draws every slide of the deck to PNG with Pillow, at rest (all animated items visible).

A stand-in for a LibreOffice render on machines where LibreOffice cannot run. Wider fonts are used on purpose
(Nimbus Sans for Calibri, C059 for Cambria), so text that fits here also fits in PowerPoint.
It also reports text that overflows its shape.

    python preview.py DocuTrust_AI_Prototype.pptx out_dir
"""
import io
import sys
from pathlib import Path

from lxml import etree
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.util import Emu

PX = 100  # pixels per inch
NS = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main", "p": "http://schemas.openxmlformats.org/presentationml/2006/main"}
FONT_DIR = "/usr/share/fonts"
FACES = {
    ("Calibri", False): "opentype/urw-base35/NimbusSans-Regular.otf",
    ("Calibri", True): "opentype/urw-base35/NimbusSans-Bold.otf",
    ("Cambria", False): "opentype/urw-base35/C059-Roman.otf",
    ("Cambria", True): "opentype/urw-base35/C059-Bold.otf",
    ("Courier New", False): "truetype/liberation/LiberationMono-Regular.ttf",
    ("Courier New", True): "truetype/liberation/LiberationMono-Bold.ttf",
}
_cache = {}


def font(name, bold, size_pt):
    key = (name if (name, bold) in FACES else "Calibri", bold)
    path = f"{FONT_DIR}/{FACES[key]}"
    px = max(1, round(size_pt / 72 * PX))
    if (path, px) not in _cache:
        _cache[(path, px)] = ImageFont.truetype(path, px)
    return _cache[(path, px)]


def color(hexv, default=(0, 0, 0)):
    if not hexv:
        return default
    return tuple(int(hexv[i : i + 2], 16) for i in (0, 2, 4))


def srgb(node, path):
    el = node.find(path, NS)
    return el.get("val") if el is not None else None


def run_props(r, defaults):
    rpr = r.find("a:rPr", NS)
    size = float(rpr.get("sz")) / 100 if rpr is not None and rpr.get("sz") else defaults["size"]
    bold = (rpr.get("b") == "1") if rpr is not None and rpr.get("b") is not None else defaults["bold"]
    face = defaults["face"]
    col = defaults["color"]
    hl = None
    if rpr is not None:
        lat = rpr.find("a:latin", NS)
        if lat is not None:
            face = lat.get("typeface")
        c = srgb(rpr, "a:solidFill/a:srgbClr")
        if c:
            col = c
        hl = srgb(rpr, "a:highlight/a:srgbClr")
    return size, bold, face, col, hl


def draw_text(draw, sp_el, x, y, w, h, name, problems):
    body = sp_el.find("p:txBody", NS)
    if body is None:
        return
    paras = body.findall("a:p", NS)
    if not any("".join(t.text or "" for t in p.iter("{%s}t" % NS["a"])).strip() for p in paras):
        return
    bp = body.find("a:bodyPr", NS)
    li = int(bp.get("lIns", 91440)) / 914400 * PX
    ri = int(bp.get("rIns", 91440)) / 914400 * PX
    ti = int(bp.get("tIns", 45720)) / 914400 * PX
    bi = int(bp.get("bIns", 45720)) / 914400 * PX
    anchor = bp.get("anchor", "t")
    avail = w - li - ri
    lines = []  # (list of (text, font, color, hl), height, align, indent)
    for p in paras:
        ppr = p.find("a:pPr", NS)
        align = ppr.get("algn", "l") if ppr is not None else "l"
        bullet = ppr is not None and ppr.find("a:buChar", NS) is not None
        after = int(ppr.find("a:spcAft/a:spcPts", NS).get("val")) / 100 / 72 * PX if ppr is not None and ppr.find("a:spcAft/a:spcPts", NS) is not None else 0
        defaults = {"size": 18, "bold": False, "face": "Calibri", "color": "000000"}
        words = []  # (word, font, color, hl, size)
        for r in p.findall("a:r", NS):
            size, bold, face, col, hl = run_props(r, defaults)
            f = font(face, bold, size)
            txt = "".join(t.text or "" for t in r.findall("a:t", NS))
            for i, part in enumerate(txt.split(" ")):
                words.append((part, f, col, hl, size))
        if not words:
            er = p.find("a:endParaRPr", NS)
            lines.append(([], (float(er.get("sz")) / 100 if er is not None and er.get("sz") else 18) / 72 * PX * 1.2, align, 0, 0))
            continue
        indent = 22 if bullet else 0
        cur, curw, pending = [], 0, []
        sizes = [wd[4] for wd in words]
        lh = max(sizes) / 72 * PX * 1.2
        rows = []
        for wd in words:
            ww = wd[1].getlength(wd[0] + " ")
            if cur and curw + wd[1].getlength(wd[0]) > avail - indent:
                rows.append(cur)
                cur, curw = [], 0
            cur.append(wd)
            curw += ww
        rows.append(cur)
        for ri_, row in enumerate(rows):
            lines.append((row, lh, align, indent, after if ri_ == len(rows) - 1 else 0, bullet and ri_ == 0))
    total = sum(l[1] + (l[4] if len(l) > 4 else 0) for l in lines)
    if anchor == "ctr":
        cy = y + (h - total) / 2
    elif anchor == "b":
        cy = y + h - bi - total
    else:
        cy = y + ti
    if total > h - ti - bi + 2:
        problems.append(f"overflow {name!r}: text {total/PX:.2f}in tall in {h/PX:.2f}in box")
    for l in lines:
        row, lh, align, indent = l[0], l[1], l[2], l[3]
        bullet_first = len(l) > 5 and l[5]
        rw = sum(wd[1].getlength(wd[0] + " ") for wd in row) - (row[-1][1].getlength(" ") if row else 0)
        if rw > avail - indent + 2:
            problems.append(f"too wide {name!r}: {rw/PX:.2f}in line in {avail/PX:.2f}in")
        if align == "ctr":
            cx = x + li + indent + (avail - indent - rw) / 2
        elif align == "r":
            cx = x + w - ri - rw
        else:
            cx = x + li + indent
        if bullet_first:
            draw.text((cx - 18, cy + lh * 0.1), "•", font=row[0][1], fill=color(row[0][2]))
        for word, f, col, hl, size in row:
            ww = f.getlength(word)
            if hl:
                draw.rectangle([cx, cy, cx + ww, cy + lh], fill=color(hl))
            draw.text((cx, cy + (lh - size / 72 * PX) * 0.35), word, font=f, fill=color(col))
            cx += f.getlength(word + " ")
        cy += lh + (l[4] if len(l) > 4 else 0)


def render(pptx, out):
    prs = Presentation(pptx)
    Path(out).mkdir(parents=True, exist_ok=True)
    W, H = round(prs.slide_width / 914400 * PX), round(prs.slide_height / 914400 * PX)
    for n, slide in enumerate(prs.slides, 1):
        img = Image.new("RGBA", (W, H), (255, 255, 255, 255))
        draw = ImageDraw.Draw(img, "RGBA")
        bg = slide._element.find(".//p:bg//a:srgbClr", NS)
        if bg is not None:
            draw.rectangle([0, 0, W, H], fill=color(bg.get("val")) + (255,))
        problems = []
        for sh in slide.shapes:
            x, y, w, h = [Emu(v).inches * PX for v in (sh.left, sh.top, sh.width, sh.height)]
            el = sh._element
            if sh.shape_type == 13:  # picture
                im = Image.open(io.BytesIO(sh.image.blob)).convert("RGBA").resize((max(1, round(w)), max(1, round(h))))
                img.alpha_composite(im, (round(x), round(y)))
                continue
            geom = el.find(".//a:prstGeom", NS)
            prst = geom.get("prst") if geom is not None else "rect"
            fill = el.find("p:spPr/a:solidFill/a:srgbClr", NS)
            alpha = el.find("p:spPr/a:solidFill/a:srgbClr/a:alpha", NS)
            fa = int(alpha.get("val")) / 100000 if alpha is not None else 1
            ln = el.find("p:spPr/a:ln", NS)
            lcol = srgb(ln, "a:solidFill/a:srgbClr") if ln is not None else None
            lw = int(ln.get("w", 0)) / 12700 / 72 * PX if ln is not None else 0
            box = [x, y, x + w, y + h]
            if prst == "line":
                if lcol:
                    draw.line([x, y, x + w, y + h], fill=color(lcol), width=max(1, round(lw)))
                    if ln.find("a:tailEnd", NS) is not None:
                        draw.polygon([(x + w, y + h), (x + w - 12, y + h - 6), (x + w - 12, y + h + 6)], fill=color(lcol))
                continue
            fillc = color(fill.get("val")) + (round(255 * fa),) if fill is not None and fa > 0 else None
            linec = color(lcol) + (255,) if lcol and lw > 0 else None
            if prst == "roundRect":
                adj = el.find(".//a:gd", NS)
                r = (int(adj.get("fmla").split()[1]) / 100000 * min(w, h)) if adj is not None else 10
                draw.rounded_rectangle(box, radius=r, fill=fillc, outline=linec, width=max(1, round(lw)))
            elif prst == "ellipse":
                draw.ellipse(box, fill=fillc, outline=linec, width=max(1, round(lw)))
            elif prst == "triangle":
                flip = el.find("p:spPr/a:xfrm", NS).get("flipV") == "1"
                pts = [(x, y), (x + w, y), (x + w / 2, y + h)] if flip else [(x, y + h), (x + w, y + h), (x + w / 2, y)]
                draw.polygon(pts, fill=fillc)
            else:
                draw.rectangle(box, fill=fillc, outline=linec, width=max(1, round(lw)))
            draw_text(draw, el, x, y, w, h, sh.name, problems)
        # content leaving the slide
        for sh in slide.shapes:
            if sh.left < 0 or sh.top < 0 or sh.left + sh.width > prs.slide_width + 1000 or sh.top + sh.height > prs.slide_height + 1000:
                problems.append(f"off slide: {sh.name!r}")
        img.convert("RGB").save(Path(out) / f"slide-{n:02d}.png")
        print(f"slide {n}: " + ("ok" if not problems else ""))
        for p in problems:
            print("   ", p)


if __name__ == "__main__":
    render(sys.argv[1], sys.argv[2])
