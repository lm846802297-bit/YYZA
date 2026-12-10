from pathlib import Path
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tri_shapes import bundle  # 三套生成器共用的画法（见 tri_shapes.py 顶部约束）

ROOT = Path("YYZA/game/images")
DIAGRAMS = ROOT / "diagrams"
CG = ROOT / "cg"
DIAGRAMS.mkdir(parents=True, exist_ok=True)
CG.mkdir(parents=True, exist_ok=True)

STYLE = """
<defs>
<style>
.bg{fill:#0B0E14}.panel{fill:#111923;stroke:#F5E6C8;stroke-width:3}.muted{fill:#A8C0D0;font:24px 'Noto Sans SC',sans-serif}.title{fill:#F3E2BC;font:bold 30px 'Noto Sans SC',sans-serif}.label{fill:#F8FAFC;font:26px 'Noto Sans SC',sans-serif}.small{fill:#A8C0D0;font:20px 'Noto Sans SC',sans-serif}.red{fill:#8B2635}.gold{fill:#C4A878}.line{stroke:#F5E6C8;stroke-width:4;fill:none}.arrow{stroke:#C4A878;stroke-width:5;fill:none;marker-end:url(#arrow)}
</style><marker id="arrow" markerWidth="12" markerHeight="12" refX="10" refY="4" orient="auto"><path d="M0,0 L12,4 L0,8 z" fill="#C4A878"/></marker>
</defs>
"""

def panel_svg(title, states, filename):
    w,h=1600,480
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',STYLE,'<rect class="bg" width="1600" height="480"/>']
    for i,(heading,kind,detail) in enumerate(states):
        x=25+i*525
        parts += [f'<rect class="panel" x="{x}" y="35" width="500" height="350"/>',f'<text class="title" x="{x+250}" y="78" text-anchor="middle">{heading}</text>']
        if kind=='guillotine':
            parts += [f'<rect x="{x+115}" y="{150}" width="270" height="150" fill="#2A211A" stroke="#C4A878" stroke-width="4"/>',f'<line x1="{x+150}" y1="145" x2="{x+350}" y2="145" stroke="#F5E6C8" stroke-width="8"/>',f'<line x1="{x+250}" y1="145" x2="{x+250}" y2="205" stroke="#F5E6C8" stroke-width="6"/>']
            if i==0: parts += [f'<circle cx="{x+250}" cy="220" r="32" fill="#A8C0D0"/>',f'<rect x="{x+225}" y="250" width="50" height="55" fill="#A8C0D0"/>']
            elif i==1: parts += [f'<circle cx="{x+250}" cy="220" r="28" fill="#A8C0D0"/>',f'<rect x="{x+225}" y="250" width="50" height="55" fill="#A8C0D0"/>',f'<path d="M{x+150} 130 L{x+350} 300" stroke="#8B2635" stroke-width="9"/>']
            else:
                # 终态·分离：两件**覆布形体**（台上横卧 + 台侧较小）。
                # ⚠️ 原为 circle + 梯形（头+躯体），img2img 会读成「头+身体」
                #    并把终态画成玩偶 → 改用共用的横向覆布包裹。
                parts += [bundle(x+272, 272, 154, 58, "#A8C0D0", "#2A211A", "#F5E6C8", tie=False),
                          bundle(x+185, 336, 96, 54, "#A8C0D0", "#2A211A", "#F5E6C8", tie=True),
                          f'<path d="M{x+240} 220 L{x+340} 300" stroke="#8B2635" stroke-width="7"/>']
        else:
            parts += [f'<rect x="{x+120}" y="145" width="260" height="150" fill="#2A211A" stroke="#C4A878" stroke-width="4"/>',f'<text class="label" x="{x+250}" y="190" text-anchor="middle">保险柜</text>']
            if i==0: parts += [f'<circle cx="{x+250}" cy="250" r="36" fill="#3A3A3A" opacity=".8"/>',f'<text class="small" x="{x+250}" y="255" text-anchor="middle">覆灰</text>']
            elif i==1: parts += [f'<path d="M{x+210} 245 Q{x+250} 185 {x+290} 245" class="line"/>',f'<circle cx="{x+250}" cy="245" r="22" fill="#C4A878"/>',f'<path d="M{x+250} 267 L{x+250} 310" class="line"/>']
            else: parts += [f'<circle cx="{x+250}" cy="250" r="36" fill="#3A3A3A" opacity=".8"/>',f'<text class="small" x="{x+250}" y="255" text-anchor="middle">覆灰复原</text>']
        parts += [f'<text class="small" x="{x+250}" y="355" text-anchor="middle">{detail}</text>']
    parts += ['<path class="arrow" d="M510 210 L535 210"/><path class="arrow" d="M1035 210 L1060 210"/>','</svg>']
    (DIAGRAMS/filename).write_text(''.join(parts),encoding='utf-8')

panel_svg('B-1 断头台活体斩首',[('初态 · 就位','guillotine','人仍在断头台上'),('中段 · 落刃','guillotine','刃落下，动作进行中'),('终态 · 分离','guillotine','头颅与躯体分离')],'b1_guillotine_tri.svg')
panel_svg('B-2 备用钥匙使用',[('初态 · 覆灰','key','钥匙藏在灰下'),('中段 · 取钥','key','灰被拨开，钥匙显形'),('终态 · 复原','key','钥匙归位，灰面恢复')],'b2_spare_key_tri.svg')

# D1 assets: single-object compositions used by theater_d1_demo.
def d1_svg(title, kind, filename):
    common=[f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="700" viewBox="0 0 900 700">',STYLE,'<rect class="bg" width="900" height="700"/>',f'<text class="title" x="450" y="70" text-anchor="middle">{title}</text>']
    if kind=='book':
        common += ['<path d="M220 180 Q450 130 680 180 L650 560 Q450 510 250 560 Z" fill="#7B5030" stroke="#C4A878" stroke-width="5"/>','<path d="M450 160 L450 530" stroke="#F5E6C8" stroke-width="4"/>','<text class="label" x="450" y="350" text-anchor="middle">2点</text>','<text class="small" x="450" y="410" text-anchor="middle">秘密</text>']
    else:
        common += ['<rect x="230" y="220" width="440" height="300" rx="12" fill="#2A211A" stroke="#C4A878" stroke-width="5"/>','<circle cx="450" cy="370" r="90" fill="#C4A878"/><circle cx="450" cy="370" r="55" fill="#0B0E14"/>','<path d="M450 280 L450 220" stroke="#F5E6C8" stroke-width="8"/>','<text class="label" x="450" y="590" text-anchor="middle">备用钥匙 · 灰下</text>']
    common += ['</svg>']
    (CG/filename).write_text(''.join(common),encoding='utf-8')

d1_svg('锦书 · 翻页','book','d1_brocade_book.svg')
d1_svg('备用钥匙 · 从灰下取出','key','d1_spare_key.svg')

print('generated B1/B2 diagrams and D1 assets')
