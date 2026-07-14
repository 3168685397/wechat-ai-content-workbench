from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / "docs" / "assets"


def svg_box(x, y, w, h, title, subtitle, fill="#F8FBF8", stroke="#2F6B57"):
    return f"""
    <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{fill}" stroke="{stroke}" stroke-width="2"/>
    <text x="{x + 18}" y="{y + 30}" class="title">{title}</text>
    <text x="{x + 18}" y="{y + 56}" class="sub">{subtitle}</text>
    """


def arrow(x1, y1, x2, y2):
    return f'<path d="M{x1} {y1} C {(x1+x2)//2} {y1}, {(x1+x2)//2} {y2}, {x2} {y2}" class="arrow"/>'


def wrap_svg(width, height, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <defs>
    <style>
      .bg {{ fill: #FBFCFA; }}
      .title {{ font: 700 17px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #243832; }}
      .sub {{ font: 14px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #68756F; }}
      .small {{ font: 13px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #68756F; }}
      .hero {{ font: 800 28px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #243832; }}
      .accent {{ fill: #8E4A5B; }}
      .arrow {{ fill: none; stroke: #8AA99A; stroke-width: 2.4; marker-end: url(#arrowhead); }}
    </style>
    <marker id="arrowhead" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto">
      <path d="M0,0 L0,6 L9,3 z" fill="#8AA99A"/>
    </marker>
  </defs>
  <rect width="100%" height="100%" class="bg"/>
  {body}
</svg>
"""


def write_workflow():
    body = """
    <text x="40" y="52" class="hero">WeChat AI Content Workbench</text>
    <text x="42" y="82" class="small">From data to strategy, draft, visual plan, layout, and review.</text>
    """
    boxes = [
        (40, 130, "Data", "Own posts + competitors"),
        (285, 130, "Strategy", "Weekly task card"),
        (530, 130, "Production", "Title + outline + draft"),
        (40, 285, "Visual Plan", "1 cover + 7 teaching images"),
        (285, 285, "Layout", "WeChat-ready HTML"),
        (530, 285, "Review Loop", "Manual QA + metrics"),
    ]
    for x, y, title, sub in boxes:
        body += svg_box(x, y, 205, 96, title, sub)
    body += arrow(245, 178, 285, 178)
    body += arrow(490, 178, 530, 178)
    body += arrow(635, 226, 635, 285)
    body += arrow(530, 333, 490, 333)
    body += arrow(285, 333, 245, 333)
    body += arrow(142, 285, 142, 226)
    (ASSET_DIR / "workflow.svg").write_text(wrap_svg(780, 430, body), encoding="utf-8")


def write_demo_preview():
    body = """
    <text x="40" y="52" class="hero">Demo Article Preview</text>
    <rect x="40" y="90" width="520" height="650" rx="22" fill="#FFFFFF" stroke="#DCE8E0" stroke-width="2"/>
    <text x="76" y="145" class="title">50+穿半身裙，少碰这3种显老款</text>
    <rect x="76" y="172" width="420" height="56" rx="10" fill="#FAFBF8" stroke="#DCE8E0"/>
    <text x="96" y="204" class="sub">开头共鸣：不是不适合，而是细节选错了</text>
    <rect x="76" y="255" width="430" height="64" rx="8" fill="#F1F7F3"/>
    <text x="96" y="292" class="title">先看结论：半身裙想显贵，记住4句话</text>
    <rect x="76" y="350" width="430" height="92" rx="10" fill="#FAFBF8" stroke="#DCE8E0"/>
    <text x="96" y="384" class="title">配图位置</text>
    <text x="96" y="414" class="sub">前后对比图：左边显拖沓，右边更利落</text>
    <rect x="76" y="480" width="430" height="64" rx="8" fill="#F1F7F3"/>
    <text x="96" y="518" class="title">01 裙长：别刚好卡在小腿最粗处</text>
    <text x="76" y="590" class="sub">容易出错的地方 / 为什么错 / 更适合的改法</text>
    <text x="76" y="632" class="sub">每个段落后接一张教学型配图</text>
    <circle cx="650" cy="200" r="72" fill="#F1F7F3" stroke="#2F6B57" stroke-width="3"/>
    <text x="604" y="194" class="title">1+7</text>
    <text x="590" y="224" class="sub">teaching images</text>
    <circle cx="650" cy="390" r="72" fill="#FFF7F8" stroke="#8E4A5B" stroke-width="3"/>
    <text x="604" y="384" class="title">QA</text>
    <text x="590" y="414" class="sub">before publish</text>
    """
    (ASSET_DIR / "demo-preview.svg").write_text(wrap_svg(780, 780, body), encoding="utf-8")


def write_quality_loop():
    body = """
    <text x="40" y="52" class="hero">Closed-loop Content Operations</text>
    """
    boxes = [
        (60, 125, "Metrics", "views / likes / shares / saves"),
        (310, 125, "Diagnosis", "title, cover, structure gaps"),
        (560, 125, "Decision", "replicate, rewrite, pause"),
        (560, 305, "Next Topic", "weekly content task card"),
        (310, 305, "New Draft", "title + outline + article"),
        (60, 305, "Publish QA", "human review gate"),
    ]
    for x, y, title, sub in boxes:
        body += svg_box(x, y, 190, 92, title, sub)
    body += arrow(250, 171, 310, 171)
    body += arrow(500, 171, 560, 171)
    body += arrow(655, 217, 655, 305)
    body += arrow(560, 351, 500, 351)
    body += arrow(310, 351, 250, 351)
    body += arrow(155, 305, 155, 217)
    (ASSET_DIR / "quality-loop.svg").write_text(wrap_svg(800, 460, body), encoding="utf-8")


def main():
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    write_workflow()
    write_demo_preview()
    write_quality_loop()
    print(f"Generated assets in {ASSET_DIR}")


if __name__ == "__main__":
    main()
