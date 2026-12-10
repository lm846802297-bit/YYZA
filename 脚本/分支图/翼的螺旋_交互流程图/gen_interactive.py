# -*- coding: utf-8 -*-
"""
从 winged_darkness_quest_graph.json 生成**单文件可交互流程图 HTML**。
零外部依赖（不连 CDN、不引 mermaid/graphviz），双击即开。

交互能力：
  1. 自实现分层布局（TB / LR 可切换，含动画过渡）
  2. pan / zoom（滚轮 + 拖拽）
  3. 点击节点 → 高亮「全部祖先 + 全部后代」，淡化其余（收敛点分析的核心视图）
  4. 筛选：全部 / 选择点 / 收敛点 / 决定结局的关键链
  5. 变量模拟器：勾选变量 → 实时判定 N5_GATE → 高亮走向的结局
  6. 真值表：8 行可点击，一键应用到模拟器
  7. Play：沿当前状态走一遍，逐步高亮
"""
import json, re, html

SRC = 'winged_darkness_quest_graph.json'
OUT = '翼的螺旋_交互流程图.html'
d = json.load(open(SRC))

# ---------------- 1. 抽图 ----------------
nodes, qof = {}, {}
for q in d['quests']:
    for n in q['nodes']:
        nodes[n['node_id']] = n
        qof[n['node_id']] = q['quest_id']

edges = []
for q in d['quests']:
    for n in q['nodes']:
        for c in n.get('choices', []):
            edges.append(dict(f=n['node_id'], t=c['next'], kind='choice',
                              label=c['text'], eff=c.get('effects', []), cond=None))
        for b in n.get('branches', []):
            edges.append(dict(f=n['node_id'], t=b['next'], kind='gate',
                              label=None, eff=[], cond=b['condition']))

for e in d['endings']:
    nodes[e['ending_id']] = dict(node_id=e['ending_id'], type='ending',
                                 title=e['title'], summary=e['summary'],
                                 condition=e['condition'], quest_id='__END__')
    qof[e['ending_id']] = '__END__'

succ, pred = {}, {}
for nid in nodes: succ[nid], pred[nid] = [], []
for e in edges:
    succ[e['f']].append(e); pred[e['t']].append(e)

outd = {n: len([e for e in edges if e['f'] == n]) for n in nodes}
indeg = {n: len([e for e in edges if e['t'] == n]) for n in nodes}   # 按边计，不去重

def uniq_succ(n): return len({e['t'] for e in edges if e['f'] == n})
def role(n):
    return dict(choice=outd[n] > 1,
                fake=outd[n] > 1 and uniq_succ(n) == 1,
                real=outd[n] > 1 and uniq_succ(n) > 1,
                conv=indeg[n] > 1, out=outd[n], uniq=uniq_succ(n))

# ---------------- 2. 自实现分层布局 ----------------
def layering():
    """longest-path layering（Kahn 拓扑序）"""
    indeg0 = {n: len(pred[n]) for n in nodes}
    layer, q = {}, [n for n in nodes if indeg0[n] == 0]
    for n in q: layer[n] = 0
    while q:
        n = q.pop(0)
        for e in succ[n]:
            indeg0[e['t']] -= 1
            layer[e['t']] = max(layer.get(e['t'], 0), layer[n] + 1)
            if indeg0[e['t']] == 0:
                q.append(e['t'])
    for n in nodes: layer.setdefault(n, 0)
    return layer

LAYER = layering()

def order_within():
    """barycenter 迭代 3 轮，减少边交叉"""
    by = {}
    for n in nodes: by.setdefault(LAYER[n], []).append(n)
    for k in by: by[k].sort()
    for _ in range(3):
        for k in sorted(by):
            for n in by[k]:
                ps = [by[LAYER[p['f']]].index(p['f']) for p in pred[n] if p['f'] in by.get(LAYER[p['f']], [])]
                n.__class__  # noop
            by[k].sort(key=lambda n: (sum([by[LAYER[p['f']]].index(p['f'])
                                           for p in pred[n] if LAYER[p['f']] in by
                                           and p['f'] in by[LAYER[p['f']]]] or [0])
                                      / max(1, len([p for p in pred[n] if LAYER[p['f']] in by]))))
    return by

BY_LAYER = order_within()

def layout(mode='TB'):
    pos = {}
    for k, ns in BY_LAYER.items():
        cnt = len(ns)
        for i, n in enumerate(ns):
            off = (i - (cnt - 1) / 2)
            if mode == 'TB':
                pos[n] = dict(x=520 + off * 250, y=80 + k * 118)
            else:
                pos[n] = dict(x=100 + k * 232, y=330 + off * 132)
    return pos

POS = {'TB': layout('TB'), 'LR': layout('LR')}

# ---------------- 3. 关键链（决定结局的 4 个变量） ----------------
def norm(k): return k.split('.')[1] if '.' in k else k
KEY = ['f_kazuki_knows', 'f_kazuki_no_look_back', 'f_word_is_god', 'f_curtain']
crit = set()
for n, nd in nodes.items():
    for c in nd.get('choices', []):
        for e in c.get('effects', []):
            for op, kv in e.items():
                if any(norm(x) in KEY for x in kv): crit.add(n)
    for b in nd.get('branches', []):
        if any(norm(x) in KEY for x in re.findall(r'([\w.]+)\s*==', b['condition'])):
            crit.add(n)
for n in nodes:
    if any(norm(k) in KEY for k in re.findall(r'([\w.]+)\s*(?:==|>=|<=)', nodes[n].get('condition', '') or '')):
        crit.add(n)
crit |= {'N5_GATE', 'N5_03'}
crit |= {e['ending_id'] for e in d['endings']}

# ---------------- 4. 数据打包给前端 ----------------
payload = dict(
    title=d['title'], subtitle=d['subtitle'],
    nodes={n: dict(id=n, quest=qof[n], type=nd.get('type'),
                   scene=nd.get('scene'), dialogue_ref=nd.get('dialogue_ref'),
                   entry=nd.get('entry_condition'), exit=nd.get('exit_condition'),
                   claims=nd.get('claims'), title=nd.get('title'),
                   summary=nd.get('summary'), condition=nd.get('condition'),
                   proposer=next((q.get('proposer') for q in d['quests'] if q['quest_id'] == qof[n]), None),
                   effects=nd.get('on_enter_effects', []),
                   indeg=indeg[n], outdeg=outd[n], **role(n))
           for n, nd in nodes.items()},
    edges=[dict(**e) for e in edges],
    pos=POS, crit=sorted(crit), key=KEY,
    quests=[dict(id=q['quest_id'], title=q['title'], proposer=q.get('proposer')) for q in d['quests']],
    endings=[dict(id=e['ending_id'], title=e['title'], summary=e['summary'],
                  condition=e['condition'], caveat=e.get('caveat')) for e in d['endings']],
    dialogues=d['dialogues'],
    variables=dict(flags={norm(k): v['desc'] for k, v in d['variables']['flags'].items()},
                   counters={norm(k): v['desc'] for k, v in d['variables']['counters'].items()}),
)

DATA_JSON = json.dumps(payload, ensure_ascii=False).replace('</', '<\\/')

# ---------------- 5. HTML ----------------
CSS = """
*{box-sizing:border-box;margin:0;padding:0}
:root{--bg:#0f1420;--panel:#161d2e;--line:#2a3550;--fg:#e8edf7;--dim:#8fa0c0;
--choice:#ffd166;--real:#ff6b6b;--conv:#4dabf7;--ok:#51cf66;--accent:#7c9cff}
html,body{height:100%}
body{font:14px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei","WenQuanYi Micro Hei",sans-serif;
background:var(--bg);color:var(--fg);overflow:hidden}
#app{display:flex;flex-direction:column;height:100vh}
#bar{display:flex;align-items:center;gap:8px;padding:10px 14px;background:var(--panel);
border-bottom:1px solid var(--line);flex-wrap:wrap;flex:0 0 auto}
#bar h1{font-size:15px;font-weight:600;margin-right:6px;white-space:nowrap}
#bar h1 small{font-weight:400;color:var(--dim);font-size:12px;margin-left:6px}
.sep{width:1px;height:22px;background:var(--line);margin:0 4px}
button,.chip{background:#1f2942;color:var(--fg);border:1px solid var(--line);
padding:5px 11px;border-radius:7px;cursor:pointer;font-size:13px;transition:.15s;white-space:nowrap}
button:hover,.chip:hover{background:#2a3558;border-color:#3d4c73}
.chip.on{background:var(--accent);border-color:var(--accent);color:#0b1020;font-weight:600}
.spacer{flex:1}
#main{display:flex;flex:1;min-height:0}
#stage{flex:1;position:relative;overflow:hidden;background:
radial-gradient(circle at 30% 20%,#151d30 0%,#0f1420 70%)}
svg{width:100%;height:100%;display:block;cursor:grab}
svg.drag{cursor:grabbing}
#side{width:390px;flex:0 0 390px;background:var(--panel);border-left:1px solid var(--line);
display:flex;flex-direction:column;min-height:0}
#tabs{display:flex;border-bottom:1px solid var(--line);flex:0 0 auto}
#tabs div{flex:1;padding:10px 4px;text-align:center;cursor:pointer;font-size:13px;color:var(--dim);
border-bottom:2px solid transparent}
#tabs div.on{color:var(--fg);border-bottom-color:var(--accent);font-weight:600}
#pane{flex:1;overflow:auto;padding:14px}
#pane::-webkit-scrollbar{width:8px}#pane::-webkit-scrollbar-thumb{background:#2a3550;border-radius:4px}
.nd{cursor:pointer}
.nd rect,.nd polygon,.nd path{transition:.25s}
.nd .lbl{font:600 12px sans-serif;fill:#0b1020;pointer-events:none;text-anchor:middle}
.nd .sub{font:10px sans-serif;fill:#0b1020;opacity:.72;pointer-events:none;text-anchor:middle}
.nd.dim{opacity:.16}
.nd.sel rect,.nd.sel polygon,.nd.sel path{stroke:#fff;stroke-width:3}
.edge{fill:none;stroke:#46557d;stroke-width:1.8;transition:.25s}
.edge.dashed{stroke-dasharray:6 4}
.edge.gate{stroke:#c0392b;stroke-width:3}
.edge.dim{opacity:.08}
.edge.hot{stroke:var(--accent);stroke-width:3.2;opacity:1}
.elbl{font:10px sans-serif;fill:var(--dim);pointer-events:none}
.cluster{fill:#ffffff05;stroke:#2a3550;stroke-dasharray:5 5}
.ctitle{font:600 11px sans-serif;fill:#7c8db3}
.badge{font:9px sans-serif;fill:#fff}
h3{font-size:13px;margin:14px 0 7px;color:var(--accent);font-weight:600}
h3:first-child{margin-top:0}
table{width:100%;border-collapse:collapse;font-size:12px;margin-bottom:10px}
td,th{border:1px solid var(--line);padding:5px 7px;text-align:left;vertical-align:top}
th{background:#1c2439;color:var(--dim);font-weight:600}
code{background:#0c1120;padding:1px 5px;border-radius:4px;font-size:11.5px;color:#a9c0ff}
.mut{color:var(--dim);font-size:12px}
.empty{color:var(--dim);text-align:center;padding:34px 10px;font-size:13px}
.pill{display:inline-block;padding:1px 7px;border-radius:9px;font-size:11px;margin:1px 3px 1px 0}
.p-real{background:#5c1f1f;color:#ffb3b3}.p-fake{background:#5c4a1f;color:#ffe0a3}
.p-conv{background:#1f3a5c;color:#a9d4ff}.p-ok{background:#1f5c2e;color:#a9ffc0}
.sim{display:flex;align-items:flex-start;gap:8px;padding:6px 4px;border-bottom:1px solid #202942}
.sim input{margin-top:3px;accent-color:var(--accent);cursor:pointer}
.sim label{cursor:pointer;font-size:12.5px;flex:1}
.sim .d{color:var(--dim);font-size:11px;display:block}
#verdict{margin-top:12px;padding:11px;border-radius:8px;font-size:13px;line-height:1.7}
.v-ok{background:#12351d;border:1px solid #2d6b3f}
.v-no{background:#3a1414;border:1px solid #7a2b2b}
tt{font:11px ui-monospace,Menlo,Consolas,monospace;color:#ffd9a0}
#tip{position:fixed;pointer-events:none;background:#0a0e18ee;border:1px solid var(--line);
border-radius:7px;padding:7px 10px;font-size:12px;max-width:290px;display:none;z-index:99;line-height:1.55}
.legend{display:flex;gap:12px;align-items:center;flex-wrap:wrap;font-size:11.5px;color:var(--dim)}
.legend i{display:inline-block;width:11px;height:11px;border-radius:2px;margin-right:4px;vertical-align:-1px}
.playing{animation:pulse 1s infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.35}}
"""

JS = r"""
const D = __DATA__;
let mode='TB', sel=null, filter='all', vars={}, playTimer=null;

/* ---------- 工具 ---------- */
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const norm=k=>k.includes('.')?k.split('.')[1]:k;
function effList(eff){
  if(!eff||!eff.length) return '<span class="mut">—</span>';
  return eff.map(e=>Object.entries(e).flatMap(([op,kv])=>
    Object.entries(kv).map(([k,v])=>op==='set'
      ? `<code>${norm(k)}</code>=${v===true?'true':v}`
      : `<code>${norm(k)}</code> ${v>0?'+':''}${v}`))).flat().join('；');
}
function condTxt(c){ if(!c||c==='true') return '<span class="mut">true</span>';
  return `<tt>${c.replace(/flags\./g,'').replace(/\s*==\s*true/g,'').replace(/&&/g,' 且 ').replace(/\|\|/g,' 或 ')}</tt>`; }

/* ---------- 祖先 / 后代 ---------- */
function ancestors(n){const s=new Set(),st=[n];while(st.length){const c=st.pop();
  for(const e of D.edges) if(e.t===c && !s.has(e.f)){s.add(e.f);st.push(e.f);}} return s;}
function descendants(n){const s=new Set(),st=[n];while(st.length){const c=st.pop();
  for(const e of D.edges) if(e.f===c && !s.has(e.t)){s.add(e.t);st.push(e.t);}} return s;}

/* ---------- 渲染 ---------- */
function render(){
  const P=D.pos[mode], N=D.nodes;
  let xs=[],ys=[];
  for(const n in N){xs.push(P[n].x);ys.push(P[n].y);}
  const pad=110, w=Math.max(...xs)-Math.min(...xs)+pad*2, h=Math.max(...ys)-Math.min(...ys)+pad*2;
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
  svg.setAttribute('viewBox',`${Math.min(...xs)-pad} ${Math.min(...ys)-pad} ${w} ${h}`);
  svg.id='svg';

  // 边
  const eg=document.createElementNS('http://www.w3.org/2000/svg','g');
  for(const e of D.edges){
    const a=P[e.f],b=P[e.t];
    const p=document.createElementNS('http://www.w3.org/2000/svg','path');
    let dstr;
    if(mode==='TB'){const my=(a.y+b.y)/2;dstr=`M${a.x},${a.y} C${a.x},${my} ${b.x},${my} ${b.x},${b.y}`;}
    else{const mx=(a.x+b.x)/2;dstr=`M${a.x},${a.y} C${mx},${a.y} ${mx},${b.y} ${b.x},${b.y}`;}
    p.setAttribute('d',dstr);
    p.setAttribute('class','edge'+(e.kind==='gate'?' edge gate':'')+(N[e.f].fake||N[e.f].real?' dashed':''));
    p.dataset.f=e.f;p.dataset.t=e.t; eg.appendChild(p);
  }
  svg.appendChild(eg);

  // 节点
  const ng=document.createElementNS('http://www.w3.org/2000/svg','g');
  for(const id in N){
    const n=N[id], p=P[id];
    const g=document.createElementNS('http://www.w3.org/2000/svg','g');
    g.setAttribute('class','nd'); g.dataset.id=id; g.setAttribute('transform',`translate(${p.x},${p.y})`);
    const W=168,H=56, fill = n.type==='ending'?'#51cf66'
      : n.real?'#ff6b6b' : n.choice?'#ffd166'
      : n.type==='deduction'?'#7bd88f' : n.type==='dialogue'?'#e5a3d0'
      : n.type==='gate'?'#ff9b9b' : '#8fa8e8';
    let shp;
    if(n.type==='ending'){
      shp=document.createElementNS('http://www.w3.org/2000/svg','rect');
      shp.setAttribute('x',-W/2-8);shp.setAttribute('y',-H/2-4);
      shp.setAttribute('width',W+16);shp.setAttribute('height',H+8);
      shp.setAttribute('rx',18);
    } else if(n.choice||n.type==='gate'){
      shp=document.createElementNS('http://www.w3.org/2000/svg','polygon');
      shp.setAttribute('points',`0,${-H/2-7} ${W/2+16},0 0,${H/2+7} ${-W/2-16},0`);
    } else {
      shp=document.createElementNS('http://www.w3.org/2000/svg','rect');
      shp.setAttribute('x',-W/2);shp.setAttribute('y',-H/2);
      shp.setAttribute('width',W);shp.setAttribute('height',H);shp.setAttribute('rx',9);
    }
    shp.setAttribute('fill',fill);
    if(n.conv) {shp.setAttribute('stroke','#4dabf7');shp.setAttribute('stroke-width','4');}
    g.appendChild(shp);

    const t1=document.createElementNS('http://www.w3.org/2000/svg','text');
    t1.setAttribute('class','lbl'); t1.setAttribute('y',-2);
    t1.textContent = n.type==='ending' ? (n.title||id).slice(0,14) : id;
    g.appendChild(t1);
    const t2=document.createElementNS('http://www.w3.org/2000/svg','text');
    t2.setAttribute('class','sub'); t2.setAttribute('y',13);
    const tags=[]; if(n.real)tags.push('★真分叉'); else if(n.choice)tags.push('伪选择');
    if(n.conv)tags.push('▼收敛');
    t2.textContent = tags.join(' ') || (n.quest||'');
    g.appendChild(t2);

    ng.appendChild(g);
  }
  svg.appendChild(ng);
  $('#stage').innerHTML=''; $('#stage').appendChild(svg);
  bind(); applyFilter(); if(sel) select(sel,true);
}

/* ---------- 交互绑定 ---------- */
function getVB(){const s=$('#svg');return s?s.getAttribute('viewBox').split(' ').map(Number):[0,0,900,800];}
function setVB(v){const s=$('#svg');if(s)s.setAttribute('viewBox',v.join(' '));}
/* 视图自适应：按当前**可见**节点算 bbox，缩放 clamp 到 [0.35,1.2] */
function fitView(ids){
  const svg=$('#svg'); if(!svg) return;
  const N=D.nodes,P=D.pos[mode];
  let list = ids || Object.keys(N).filter(n=>{
    const g=$$('.nd').find(x=>x.dataset.id===n); return g && g.style.display!=='none';});
  if(!list||!list.length) list=Object.keys(N);
  const xs=list.map(n=>P[n].x), ys=list.map(n=>P[n].y);
  const mode2=mode;
  const padX = mode2==='TB'?200:150, padY = mode2==='TB'?95:130;
  const x0=Math.min(...xs)-padX, x1=Math.max(...xs)+padX;
  const y0=Math.min(...ys)-padY, y1=Math.max(...ys)+padY;
  const cw=$('#stage').clientWidth||900, ch=$('#stage').clientHeight||800;
  let s=Math.min(cw/Math.max(1,x1-x0), ch/Math.max(1,y1-y0));
  s=Math.max(0.35, Math.min(1.2, s));
  const vw=cw/s, vh=ch/s, cx=(x0+x1)/2, cy=(y0+y1)/2;
  setVB([cx-vw/2, cy-vh/2, vw, vh]);
}
function zoomBy(f){
  const vb=getVB(), cw=$('#stage').clientWidth||900, ch=$('#stage').clientHeight||800;
  const cx=vb[0]+vb[2]/2, cy=vb[1]+vb[3]/2;
  const w=Math.min(6000,Math.max(320,vb[2]*f)), h=w*ch/cw;
  setVB([cx-w/2, cy-h/2, w, h]);
}
function bind(){
  const svg=$('#svg');
  let drag=false,sx,sy,ox,oy;
  svg.addEventListener('mousedown',e=>{drag=true;sx=e.clientX;sy=e.clientY;
    const vb=getVB();ox=vb[0];oy=vb[1];svg.classList.add('drag');});
  window.addEventListener('mouseup',()=>{drag=false;const s=$('#svg');s&&s.classList.remove('drag');});
  window.addEventListener('mousemove',e=>{ if(!drag)return;
    const r=svg.getBoundingClientRect(), k=getVB()[2]/r.width;
    setVB([ox-(e.clientX-sx)*k, oy-(e.clientY-sy)*k, getVB()[2], getVB()[3]]); });
  svg.addEventListener('wheel',e=>{e.preventDefault();
    const r=svg.getBoundingClientRect(), vb=getVB(), k=vb[2]/r.width;
    const f=e.deltaY>0?1.12:0.89, mx=vb[0]+(e.clientX-r.left)*k, my=vb[1]+(e.clientY-r.top)*k;
    setVB([mx-(mx-vb[0])*f, my-(my-vb[1])*f, vb[2]*f, vb[3]*f]);},{passive:false});

  $$('.nd').forEach(g=>{
    g.addEventListener('click',e=>{e.stopPropagation();select(g.dataset.id);});
    g.addEventListener('dblclick',e=>{e.stopPropagation();
      const id=g.dataset.id; fitView([id,...ancestors(id),...descendants(id)]);});
    g.addEventListener('mouseenter',e=>{
      const n=D.nodes[g.dataset.id]; const tp=$('#tip');
      tp.innerHTML=`<b>${g.dataset.id}</b>${n.type==='ending'?'':'<br>'+(n.scene||'')}`
        + (n.proposer?`<br><span style="color:#8fa0c0">提出者：${n.proposer}</span>`:'')
        + `<br><span style="color:#8fa0c0">入边 ${n.indeg} / 出边 ${n.outdeg}</span>`;
      tp.style.display='block';
    });
    g.addEventListener('mousemove',e=>{
      const tp=$('#tip');
      tp.style.left=Math.min(e.clientX+14,innerWidth-305)+'px';
      tp.style.top=(e.clientY+14)+'px';});
    g.addEventListener('mouseleave',()=>$('#tip').style.display='none');
  });
  svg.addEventListener('click',()=>select(null));
}

/* ---------- 选中 & 高亮 ---------- */
function select(id,keep){
  sel=id;
  $$('.nd').forEach(g=>g.classList.remove('sel','dim'));
  $$('.edge').forEach(p=>p.classList.remove('dim','hot'));
  if(!id){ $('#pane').innerHTML= paneEmpty(); return; }
  const A=ancestors(id), B=descendants(id);
  $$('.nd').forEach(g=>{const i=g.dataset.id;
    if(i!==id && !A.has(i) && !B.has(i)) g.classList.add('dim'); else g.classList.add('sel');});
  $$('.edge').forEach(p=>{
    const onPath = (p.dataset.t===id&&(A.has(p.dataset.f)||p.dataset.f===id))
                || (p.dataset.f===id&&B.has(p.dataset.t))
                || (A.has(p.dataset.f)&&A.has(p.dataset.t))
                || (B.has(p.dataset.f)&&B.has(p.dataset.t))
                || (A.has(p.dataset.f)&&p.dataset.t===id);
    if(onPath) p.classList.add('hot'); else p.classList.add('dim');});
  if(!keep) showDetail(id);
}

/* ---------- 筛选 ---------- */
function applyFilter(){
  const crit=new Set(D.crit);
  $$('.nd').forEach(g=>{const n=D.nodes[g.dataset.id];
    let show=true;
    if(filter==='choice') show=n.choice;
    if(filter==='conv') show=n.conv;
    if(filter==='crit') show=crit.has(g.dataset.id);
    g.style.display=show?'':'none';});
  $$('.edge').forEach(p=>{
    let show=true;
    if(filter==='choice') show=D.nodes[p.dataset.f].choice;
    if(filter==='conv') show=D.nodes[p.dataset.t].conv;
    if(filter==='crit') show=crit.has(p.dataset.f)&&crit.has(p.dataset.t);
    p.style.display=show?'':'none';});
  fitView();
}

/* ---------- 侧栏 ---------- */
function paneEmpty(){
  return `<div class="empty">点击任意节点查看详情<br><br>
  <span style="font-size:12px">· 点节点 → 高亮全部祖先与后代（看收敛最直观）<br>
  · 双击节点 = 聚焦到它的上下游<br>
  · 滚轮缩放 / 拖拽平移<br>
  · 顶部切换布局与筛选</span></div>`;
}
function showDetail(id){
  const n=D.nodes[id];
  let h=`<h3>${id}</h3>`;
  h+=`<div style="margin-bottom:9px">`;
  if(n.real)h+=`<span class="pill p-real">★真分叉</span>`;
  else if(n.choice)h+=`<span class="pill p-fake">伪选择</span>`;
  if(n.conv)h+=`<span class="pill p-conv">▼收敛点（${n.indeg} 条汇入）</span>`;
  if(n.quest&&n.quest!=='__END__')h+=`<span class="pill" style="background:#26314d">${n.quest}</span>`;
  h+=`</div>`;
  h+=`<table><tr><th>类型</th><td>${n.type}</td></tr>`;
  if(n.proposer)h+=`<tr><th>提出者</th><td>${n.proposer}</td></tr>`;
  h+=`<tr><th>入边 / 出边</th><td>${n.indeg} / ${n.outdeg}（唯一后继 ${n.uniq}）</td></tr>
  <tr><th>entry</th><td>${condTxt(n.entry)}</td></tr>
  <tr><th>exit</th><td>${condTxt(n.exit)}</td></tr></table>`;
  if(n.scene)h+=`<div class="mut" style="margin:8px 0">${n.scene}</div>`;
  if(n.effects&&n.effects.length)h+=`<h3>进入时写入</h3><div>${effList(n.effects)}</div>`;
  if(n.claims)h+=`<h3>主张</h3><ul style="padding-left:17px;font-size:12.5px">${n.claims.map(c=>`<li>${c}</li>`).join('')}</ul>`;
  if(n.summary)h+=`<h3>结局</h3><div>${n.summary}</div>`;
  const out=D.edges.filter(e=>e.f===id), inn=D.edges.filter(e=>e.t===id);
  if(inn.length){h+=`<h3>入边（谁汇入）</h3><table><tr><th>来自</th><th>写入</th></tr>`;
    inn.forEach(e=>h+=`<tr><td><code>${e.f}</code></td><td>${effList(e.eff)}</td></tr>`);h+=`</table>`;}
  if(out.length){h+=`<h3>出边（可去哪）</h3>`;
    out.forEach(e=>{h+=`<table><tr><th>${e.kind==='gate'?'条件':'选项'}</th>
      <td>${e.kind==='gate'?condTxt(e.cond):e.label}</td></tr>
      <tr><th>→</th><td><code>${e.t}</code></td></tr>
      <tr><th>写入</th><td>${effList(e.eff)}</td></tr></table>`;});}
  const dlg = n.dialogue_ref ? D.dialogues.find(x=>x.dialogue_id===n.dialogue_ref) : null;
  if(dlg){h+=`<h3>对白</h3><div style="background:#0c1120;padding:9px;border-radius:7px;font-size:12.5px">
    <b>${dlg.speaker}</b>　<span class="mut">${dlg.mood}｜${dlg.delivery}</span><br>
    <div style="margin-top:5px">「${dlg.text}」</div></div>`;}
  $('#pane').innerHTML=h; setTab(0);
}

/* ---------- 模拟器 ---------- */
function buildSim(){
  let h=`<div class="mut" style="margin-bottom:9px">勾选变量，实时看 <code>N5_GATE</code> 把你判向哪个结局。<br>
  真正决定结局的只有这 4 个（其余 34 个只做进度反馈）。</div>`;
  h+=`<h3>决定结局的 4 个变量</h3>`;
  D.key.forEach(k=>{h+=`<div class="sim"><input type="checkbox" id="v_${k}" ${vars[k]?'checked':''}>
    <label for="v_${k}"><code>${k}</code><span class="d">${D.variables.flags[k]||''}</span></label></div>`;});
  h+=`<h3>隐藏变量</h3>`;
  h+=`<div class="sim"><span style="font-size:12.5px"><code>trust_kazuki</code>
    <span class="d">${D.variables.counters.trust_kazuki}</span></span></div>`;
  h+=`<div id="verdict"></div>`;
  h+=`<h3>真值表（点击应用）</h3><table><tr><th>V1</th><th>V2</th><th>V3</th><th>去向</th></tr>`;
  for(let i=0;i<8;i++){
    const v1=(i>>2)&1,v2=(i>>1)&1,v3=i&1, ok=v1&&v2&&v3;
    h+=`<tr style="cursor:pointer" onclick="applyTT(${v1},${v2},${v3})">
      <td>${v1?'✓':'·'}</td><td>${v2?'✓':'·'}</td><td>${v3?'✓':'·'}</td>
      <td style="color:${ok?'#7ee08a':'#ff9b9b'}">${ok?'E2 第五层':'E1 第四层'}</td></tr>`;
  }
  h+=`</table><div class="mut">V1=知情不报　V2=没有回头　V3=言就是神 或 闭幕</div>`;
  $('#pane').innerHTML=h; setTab(1);
  $('#pane').querySelectorAll('input[type=checkbox]').forEach(cb=>{
    cb.onchange=()=>{vars[cb.id.slice(2)]=cb.checked; verdict();};});
  verdict();
}
function applyTT(v1,v2,v3){
  vars.f_kazuki_knows=!!v1; vars.f_kazuki_no_look_back=!!v2;
  vars.f_word_is_god=!!v3; vars.f_curtain=!!v3; buildSim();
}
function verdict(){
  const ok = vars.f_kazuki_knows && vars.f_kazuki_no_look_back
          && (vars.f_word_is_god || vars.f_curtain);
  const el=$('#verdict');
  if(!el) return;
  el.className = ok?'v-ok':'v-no';
  el.innerHTML= ok
    ? `<b style="color:#7ee08a">→ E2 抵达第五层</b><br><span style="font-size:12px">三处叙述者自我拆台全部命中。<br>第四层不是真相，是香月写成的结案陈词。</span>`
    : `<b style="color:#ff9b9b">→ E1 停在第四层</b><br><span style="font-size:12px">缺：${[
        !vars.f_kazuki_knows&&'知情不报',!vars.f_kazuki_no_look_back&&'没有回头',
        !(vars.f_word_is_god||vars.f_curtain)&&'言就是神／闭幕'].filter(Boolean).join('、')||'—'}</span>`;
  $$('.nd').forEach(g=>{g.classList.toggle('playing',
    (ok&&g.dataset.id==='E2_LAYER5')||(!ok&&g.dataset.id==='E1_LAYER4'));});
}

/* ---------- Play ---------- */
/* 纯函数：按当前变量状态算出走一遍的路径（可独立测试） */
function computePath(v, start){
  start = start || 'N0_01_arrival';
  let cur=start, path=[start], guard=0;
  while(cur && D.nodes[cur].type!=='ending' && guard++ < 60){
    const outs=D.edges.filter(e=>e.f===cur);
    if(!outs.length) break;
    let nx;
    if(D.nodes[cur].type==='gate'){
      const gs=D.edges.filter(e=>e.f===cur&&e.kind==='gate');
      const ok = v.f_kazuki_knows && v.f_kazuki_no_look_back && (v.f_word_is_god||v.f_curtain);
      nx = ok ? gs[0].t : gs[1].t;
    } else nx = outs[0].t;
    path.push(nx); cur=nx;
  }
  return path;
}
function play(){
  if(playTimer){clearTimeout(playTimer);playTimer=null;}
  const path=computePath(vars);
  let i=0;
  const step=()=>{
    $$('.nd').forEach(g=>g.classList.remove('playing'));
    if(i>=path.length){playTimer=null;return;}
    const g=$$('.nd').find(x=>x.dataset.id===path[i]);
    if(g){g.classList.add('playing'); select(path[i],true);}
    i++; playTimer=setTimeout(step,700);
  };
  step();
}

/* ---------- Tab / 初始化 ---------- */
function setTab(i){$$('#tabs div').forEach((t,k)=>t.classList.toggle('on',k===i));}
function showStat(){
  const N=D.nodes, all=Object.values(N);
  const ch=all.filter(n=>n.choice).length;
  const fk=all.filter(n=>n.fake).length;
  const rl=all.filter(n=>n.real).length;
  const cv=all.filter(n=>n.conv);
  const cvNoEnd=cv.filter(n=>n.type!=='ending').length;
  let h=`<h3>拓扑统计</h3><table>
   <tr><th>节点 / 边</th><td>${all.length} / ${D.edges.length}</td></tr>
   <tr><th>选择点</th><td>${ch}（伪选择 ${fk}、真分叉 ${rl}）</td></tr>
   <tr><th>收敛点</th><td>${cv.length}　<span class="mut">不含结局则 ${cvNoEnd}</span></td></tr>
   <tr><th>结局</th><td>${D.endings.length}</td></tr></table>
   <div class="mut">入度按<b>边数</b>计（不去重）——伪选择的本质正是两条不同的边汇入同一点，去重会把它抹掉。<br>
   结局也计入图，因此 <code>E2</code> 入度 2，同样是收敛点（见下）。</div>
   <h3>E2 也是收敛点（一个反讽）</h3>
   <div style="background:#0c1120;padding:9px;border-radius:7px;font-size:12.5px">
   <code>N5_03</code> 的两个选项——<b>写下第五层</b> 与 <b>不写死</b>——<b>殊途同归，都汇入 E2</b>。<br>
   <span class="mut">两条哲学上相反的路通向同一个结局：无论写不写死，它都只是一尊临时神。
   这正是作者自述「上层也是临时神」在图上的形状。</span></div>
   <h3>纺锤形结构</h3>
   <pre style="font:11px monospace;background:#0c1120;padding:9px;border-radius:7px;overflow:auto">
◆─┬─►▼───◆─┬─►▼───◆─┬─►▼───◆─┬─►▼───◆─┬─►▼───◆─┬─►▼
  └─►     └─►     └─►     └─►     └─►     └─►        │
                                                    ▼
                                              ★N5_GATE
                                              ├─► E2 第五层
                                              └─► E1 第四层</pre>
   <div class="mut">6 个伪选择<b>分叉即合并</b>；直到末端才出现唯一一次真分叉。
   这与原著同构：读者读到第几层是被文本决定的，能动性只存在于末端的判断题。</div>
   <h3>quest 列表</h3><table><tr><th>id</th><th>标题</th><th>提出者</th></tr>`;
  D.quests.forEach(q=>h+=`<tr><td><code>${q.id}</code></td><td>${q.title}</td><td>${q.proposer||'—'}</td></tr>`);
  h+=`</table>`;
  $('#pane').innerHTML=h; setTab(2);
}

$$('#tabs div')[0].onclick=()=>{ if(sel)showDetail(sel); else $('#pane').innerHTML=paneEmpty(),setTab(0); };
$$('#tabs div')[1].onclick=buildSim;
$$('#tabs div')[2].onclick=showStat;
$$('#bar .chip[data-f]').forEach(c=>c.onclick=()=>{
  $$('#bar .chip[data-f]').forEach(x=>x.classList.remove('on'));
  c.classList.add('on'); filter=c.dataset.f; applyFilter();});
$$('#bar .chip[data-m]').forEach(c=>c.onclick=()=>{
  $$('#bar .chip[data-m]').forEach(x=>x.classList.remove('on'));
  c.classList.add('on'); mode=c.dataset.m; sel=null; render();});
$('#bPlay').onclick=()=>{buildSim();play();};
$('#bFit').onclick=()=>fitView();
$('#bIn').onclick=()=>zoomBy(0.82);
$('#bOut').onclick=()=>zoomBy(1.22);
$('#bReset').onclick=()=>{sel=null;vars={};filter='all';
  $$('#bar .chip[data-f]').forEach(x=>x.classList.toggle('on',x.dataset.f==='all'));
  render(); fitView(); buildSim();};
window.addEventListener('resize',()=>fitView());

render(); fitView(); buildSim(); setTab(1);
"""

HTML_TPL = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__ · 可交互分支图</title>
<style>__CSS__</style></head>
<body>
<div id="app">
  <div id="bar">
    <h1>__TITLE__<small>可交互分支图 · 点击节点看收敛，勾选变量看结局</small></h1>
    <div class="sep"></div>
    <span class="chip on" data-m="TB">纵向</span><span class="chip" data-m="LR">横向</span>
    <div class="sep"></div>
    <span class="chip on" data-f="all">全部</span>
    <span class="chip" data-f="choice">选择点</span>
    <span class="chip" data-f="conv">收敛点</span>
    <span class="chip" data-f="crit">决定结局的关键链</span>
    <div class="sep"></div>
    <button id="bPlay">▶ 走一遍</button>
    <button id="bFit">适应画布</button>
    <button id="bIn">＋</button><button id="bOut">－</button>
    <button id="bReset">重置</button>
    <div class="spacer"></div>
    <div class="legend">
      <span><i style="background:#ffd166"></i>伪选择</span>
      <span><i style="background:#ff6b6b"></i>真分叉</span>
      <span><i style="background:#4dabf7"></i>收敛点（蓝框）</span>
      <span><i style="background:#51cf66"></i>结局</span>
      <span><i style="background:#c0392b"></i>gate 条件边</span>
    </div>
  </div>
  <div id="main">
    <div id="stage"></div>
    <div id="side">
      <div id="tabs"><div>节点详情</div><div>变量模拟器</div><div>统计</div></div>
      <div id="pane"></div>
    </div>
  </div>
</div>
<div id="tip"></div>
<script>
__JS__
</script>
</body></html>"""

out = (HTML_TPL.replace('__TITLE__', html.escape(d['title']))
               .replace('__CSS__', CSS)
               .replace('__JS__', JS.replace('__DATA__', DATA_JSON)))
open(OUT, 'w', encoding='utf-8').write(out)
print('生成：', OUT)
print('节点 %d｜边 %d｜关键链 %d 个' % (len(nodes), len(edges), len(crit)))
