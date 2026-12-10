# -*- coding: utf-8 -*-
"""从 quest_graph.json 生成分支图（graphviz + mermaid）。
原则：图由数据派生，不手写。改 JSON 即改图。"""
import json, textwrap

d = json.load(open('winged_darkness_quest_graph.json'))
FONT = "WenQuanYi Micro Hei"

SHAPE = {
    "investigate": ("box",     "#E8EEF7"),
    "choice":      ("diamond", "#FFF4D6"),
    "deduction":   ("hexagon", "#E4F5E4"),
    "dialogue":    ("note",    "#F7E6F2"),
    "gate":        ("diamond", "#FFD9D9"),
}

def esc(s): return str(s).replace('"', '\\"')
def wrap(s, n=14):
    s = str(s)
    return "\\n".join(textwrap.wrap(s, n)) or s

# ---------- graphviz ----------
L = ['digraph G {']
L.append('  rankdir=TB;')
L.append('  fontname="%s";' % FONT)
L.append('  labelloc="t"; label="%s — 分支图（由 quest_graph.json 自动生成）"; fontsize=18;' % esc(d['title']))
L.append('  node [fontname="%s", fontsize=10, style="filled,rounded"];' % FONT)
L.append('  edge [fontname="%s", fontsize=9];' % FONT)

for qi, q in enumerate(d['quests']):
    L.append('  subgraph cluster_%s {' % q['quest_id'])
    L.append('    label="%s\\n%s";' % (esc(q['quest_id']), esc(q['title'])))
    L.append('    style=filled; color="#CCCCCC"; fillcolor="#FAFAFA"; fontname="%s"; fontsize=11;' % FONT)
    for n in q['nodes']:
        shape, color = SHAPE.get(n['type'], ("box", "#EEEEEE"))
        label = "%s\\n[%s]" % (wrap(n.get('scene', n['node_id']), 16), n['type'])
        L.append('    %s [label="%s", shape=%s, fillcolor="%s"];' % (n['node_id'], esc(label), shape, color))
    L.append('  }')

for q in d['quests']:
    for n in q['nodes']:
        for c in n.get('choices', []):
            lbl = wrap(c['text'], 12)
            L.append('  %s -> %s [label="%s"];' % (n['node_id'], c['next'], esc(lbl)))
        for b in n.get('branches', []):
            cond = b['condition']
            short = "开启" if "f_kazuki_knows == true" in cond and "true ==" not in cond[:12] else "默认"
            L.append('  %s -> %s [label="%s", style=dashed];' % (n['node_id'], b['next'], short))
        if n.get('dialogue_ref'):
            L.append('  %s [shape=note];' % n['node_id'])

for e in d['endings']:
    L.append('  %s [label="%s", shape=doubleoctagon, fillcolor="#D9EAD3", fontsize=11];'
             % (e['ending_id'], esc(e['title'])))
L.append('}')
open('quest_graph.dot', 'w').write("\n".join(L))

# ---------- mermaid ----------
M = ['```mermaid', 'flowchart TB']
for q in d['quests']:
    M.append('  subgraph %s["%s · %s"]' % (q['quest_id'], q['quest_id'], q['title']))
    for n in q['nodes']:
        shape = {"investigate": "rect", "choice": "rhombus", "deduction": "hexagon",
                 "dialogue": "parallelogram", "gate": "rhombus"}.get(n['type'], "rect")
        txt = str(n.get('scene', n['node_id'])).replace('"', "'")[:26]
        if shape == "rhombus":   M.append('    %s{"%s"}' % (n['node_id'], txt))
        elif shape == "hexagon": M.append('    %s{{"%s"}}' % (n['node_id'], txt))
        else:                    M.append('    %s["%s"]' % (n['node_id'], txt))
    M.append('  end')
for q in d['quests']:
    for n in q['nodes']:
        for c in n.get('choices', []):
            M.append('  %s -->|"%s"| %s' % (n['node_id'], str(c['text']).replace('"', "'")[:20], c['next']))
        for b in n.get('branches', []):
            tag = "第五层开启" if "f_kazuki_knows == true" in b['condition'] and b['condition'] != "true" else "默认"
            M.append('  %s -.->|%s| %s' % (n['node_id'], tag, b['next']))
for e in d['endings']:
    M.append('  %s(["%s"])' % (e['ending_id'], e['title']))
M.append('```')
open('quest_graph.mmd.md', 'w').write("\n".join(M) + "\n")
print("dot + mermaid generated")
