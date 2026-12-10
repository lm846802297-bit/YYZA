from pathlib import Path
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tri_shapes import bundle  # 三套生成器共用的画法（见 tri_shapes.py 顶部约束）

ROOT = Path('YYZA/game/images')
DIAGRAMS = ROOT / 'diagrams'
CG = ROOT / 'cg'
DIAGRAMS.mkdir(parents=True, exist_ok=True)
CG.mkdir(parents=True, exist_ok=True)

BASE = '''<defs><style>
.bg{fill:#0B0E14}.panel{fill:#111923;stroke:#F5E6C8;stroke-width:3}.title{fill:#F3E2BC;font:bold 30px 'Noto Sans SC',sans-serif}.label{fill:#F8FAFC;font:25px 'Noto Sans SC',sans-serif}.small{fill:#A8C0D0;font:20px 'Noto Sans SC',sans-serif}.gold{fill:#C4A878}.cream{stroke:#F5E6C8;fill:none;stroke-width:4}.red{fill:#8B2635}.shadow{fill:#050303}.arrow{stroke:#C4A878;stroke-width:5;fill:none;marker-end:url(#arr)}
</style><marker id="arr" markerWidth="12" markerHeight="12" refX="10" refY="4" orient="auto"><path d="M0,0 L12,4 L0,8 z" fill="#C4A878"/></marker></defs>'''

def write(name, body, w, h, folder=DIAGRAMS):
    (folder/name).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{BASE}{body}</svg>', encoding='utf-8')

def tri(title, states, name, kind):
    out=['<rect class="bg" width="1600" height="480"/>']
    for i,(head,desc) in enumerate(states):
        x=25+i*525
        out += [f'<rect class="panel" x="{x}" y="30" width="500" height="365"/>',f'<text class="title" x="{x+250}" y="73" text-anchor="middle">{head}</text>']
        if kind=='wig':
            # 柜/台框
            out += [f'<rect x="{x+105}" y="180" width="290" height="95" fill="#2A211A" stroke="#C4A878" stroke-width="4"/>']
            # ⚠️ 用横向覆布包裹（三套共用 tri_shapes.bundle）——
            #    原来画的是 circle+rect（头+身体），会被 img2img 读成人。
            # ⚠️ 中段**只画一个箭头**（原为两条交叉线，违反「仅可有单个箭头」）。
            if i==0:
                out += [bundle(x+178, 232, 112, 66, "#A8C0D0", "#2A211A", "#F5E6C8", tie=True),
                        bundle(x+328, 240, 118, 58, "#A8C0D0", "#2A211A", "#F5E6C8", tie=False)]
            elif i==1:
                out += [bundle(x+180, 242, 108, 62, "#A8C0D0", "#2A211A", "#F5E6C8", tie=True),
                        bundle(x+322, 218, 108, 62, "#A8C0D0", "#2A211A", "#F5E6C8", tie=True),
                        f'<path class="arrow" d="M{x+205} 250 L{x+300} 226"/>']
            else:
                out += [bundle(x+250, 240, 226, 68, "#A8C0D0", "#2A211A", "#F5E6C8", tie=False)]
        else:
            out += [f'<rect x="{x+105}" y="145" width="290" height="175" fill="#2A211A" stroke="#C4A878" stroke-width="4"/>',f'<text class="label" x="{x+250}" y="185" text-anchor="middle">保险柜</text>']
            if i==0: out += [f'<circle cx="{x+250}" cy="250" r="44" fill="#3A3A3A" opacity=".85"/>',f'<text class="small" x="{x+250}" y="257" text-anchor="middle">均匀覆灰</text>']
            elif i==1: out += [f'<path d="M{x+185} 270 Q{x+250} 160 {x+315} 270" class="cream"/>',f'<circle cx="{x+250}" cy="250" r="22" fill="#C4A878"/>',f'<path d="M{x+250} 272 L{x+250} 325" class="cream"/>']
            else: out += [f'<circle cx="{x+250}" cy="250" r="44" fill="#3A3A3A" opacity=".85"/>',f'<path d="M{x+205} 235 Q{x+250} 210 {x+295} 235" stroke="#A8C0D0" stroke-width="3" fill="none"/>']
        out += [f'<text class="small" x="{x+250}" y="365" text-anchor="middle">{desc}</text>']
    out += ['<path class="arrow" d="M510 210 L535 210"/><path class="arrow" d="M1035 210 L1060 210"/>']
    write(name, ''.join(out),1600,480)

tri('B-3 假发换头',[('初态 · 分离','头颅与身体分开'),('中段 · 换置','位置发生交换'),('终态 · 复位','外观恢复原状')],'b3_wig_head_swap_tri.svg','wig')
tri('B-4 覆灰撒放',[('初态 · 均匀','柜面灰尘均匀'),('中段 · 扰动','灰面被拨开'),('终态 · 复原','灰面重新覆盖')],'b4_ash_restore_tri.svg','ash')

# A-3 schematic vertical map with a detached legend, explicitly spatial-only.
body=['<rect class="bg" width="900" height="1500"/>','<text class="title" x="450" y="55" text-anchor="middle">密室庄 · 4F 空间图</text>','<text class="small" x="450" y="88" text-anchor="middle">仅显示空间关系，不表示推理结论</text>']
for y,label in [(145,'楼梯平台'),(350,'走廊'),(560,'理科准备室'),(790,'教室'),(1020,'储藏间'),(1250,'外廊')]:
    body += [f'<rect class="panel" x="90" y="{y}" width="470" height="145"/>',f'<text class="label" x="325" y="{y+82}" text-anchor="middle">{label}</text>']
body += ['<path d="M325 290 L325 350 M325 495 L325 560 M325 705 L325 790 M325 935 L325 1020 M325 1165 L325 1250" class="cream"/>','<rect x="610" y="145" width="245" height="600" fill="#111923" stroke="#C4A878" stroke-width="3"/>','<text class="title" x="732" y="190" text-anchor="middle">图例</text>','<rect x="635" y="225" width="28" height="28" fill="none" stroke="#F5E6C8" stroke-width="4"/><text class="small" x="680" y="248">S1 可通行门</text>','<rect x="635" y="295" width="28" height="28" fill="#C4A878"/><circle cx="649" cy="309" r="5" fill="#0B0E14"/><text class="small" x="680" y="318">S2 外侧上锁</text>','<rect x="635" y="365" width="28" height="28" fill="#8B2635"/><path d="M640 379 H658 M649 370 V388" stroke="#F5E6C8" stroke-width="3"/><text class="small" x="680" y="388">S3 内侧反锁</text>','<path d="M635 470 Q650 430 665 470" stroke="#3A3A3A" stroke-width="5" fill="none" stroke-dasharray="8 6"/><text class="small" x="680" y="478">S6 隐蔽通道</text>']
write('mephisto_4f_legend.svg',''.join(body),900,1500)

# C-2 neutral physical seating, no identity swap or hidden culprit.
body=['<rect class="bg" width="1920" height="1080"/>','<text class="title" x="960" y="70" text-anchor="middle">告别会 · 灵堂坐席图</text>','<text class="small" x="960" y="105" text-anchor="middle">仅记录当场物理位置；不显示缺席者替代人物</text>','<rect x="570" y="180" width="780" height="250" rx="18" fill="#151A22" stroke="#C4A878" stroke-width="5"/>','<text class="label" x="960" y="315" text-anchor="middle">祭坛／灵柩</text>']
seats=[(470,240,'家族席'),(470,530,'家族席'),(760,520,'家族席'),(1160,520,'家族席'),(1450,240,'家族席'),(1450,530,'家族席'),(760,760,'访客席'),(1160,760,'访客席')]
for x,y,l in seats: body += [f'<circle cx="{x}" cy="{y}" r="58" fill="#1E293B" stroke="#F5E6C8" stroke-width="4"/>',f'<text class="small" x="{x}" y="{y+8}" text-anchor="middle">{l}</text>']
body += ['<rect x="1540" y="760" width="280" height="190" fill="#111923" stroke="#C4A878" stroke-width="3"/>','<text class="small" x="1680" y="815" text-anchor="middle">座席图例</text>','<circle cx="1590" cy="865" r="16" fill="#1E293B" stroke="#F5E6C8" stroke-width="3"/><text class="small" x="1625" y="872">在场席位</text>','<circle cx="1590" cy="915" r="16" fill="none" stroke="#3A3A3A" stroke-width="3" stroke-dasharray="5 4"/><text class="small" x="1625" y="922">空位</text>']
write('seat_c2_funeral.svg',''.join(body),1920,1080)

# D3 vector shadows: no faces or identifying features.
for name, caption, extra in [('d3_corridor_shadow.svg','走廊黑影','<path d="M450 360 L520 430" stroke="#111923" stroke-width="18"/>'),('d3_underground_shadow.svg','地下黑影','<path d="M440 430 Q480 350 520 430" stroke="#111923" stroke-width="20" fill="none"/>')]:
    body=['<rect class="bg" width="720" height="720"/>','<path d="M120 580 H600" stroke="#C4A878" stroke-width="3"/>','<circle cx="360" cy="220" r="72" class="shadow"/>','<path d="M270 310 Q360 270 450 310 L475 555 Q360 590 245 555 Z" class="shadow"/>',extra,f'<text class="small" x="360" y="650" text-anchor="middle">{caption}</text>']
    write(name,''.join(body),720,720,CG)

print('generated P2 C2/A3/B3/B4/D3 SVG assets')
