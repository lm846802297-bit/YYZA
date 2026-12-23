"""
审计 solution_cards.rpy 中 49 条「未审计」卡的实际覆盖情况。
检查每张卡的关键内容是否已出现在游戏剧本中（L 层陈词段）。
用法：python tools/audit_unaudited_cards.py [--write]
"""
import re, os, sys

GAME_DIR = os.path.join(os.path.dirname(__file__), '..', 'YYZA', 'game')
CARDS_FILE = os.path.join(GAME_DIR, 'data', 'solution_cards.rpy')
SCRIPT_DIR = os.path.join(GAME_DIR, 'script')
SYSTEMS_DIR = os.path.join(GAME_DIR, 'systems')

def read_cards():
    """Read all cards and return list of (sid, dict_fields_text)."""
    with open(CARDS_FILE, 'r', encoding='utf-8') as f:
        content = f.read()
    
    lines = content.split('\n')
    cards = []
    i = 0
    while i < len(lines):
        line = lines[i]
        # QA216：卡号统一全键捕获（含 U1-P-01／AP-*／P-P*／全角括号变体）
        m = re.match(r'\s*"([^"]+)":\s*dict\(', line)
        if m:
            sid = m.group(1)
            # Collect full dict content (may span multiple lines)
            depth = 0
            block_lines = []
            for j in range(i, min(i + 20, len(lines))):
                l = lines[j]
                block_lines.append(l)
                depth += l.count('(') - l.count(')')
                depth += l.count('{') - l.count('}')
                if depth <= 0 and j > i:
                    break
                if 'status' in l and depth <= 1:
                    break
            block_text = '\n'.join(block_lines)
            cards.append((sid, block_text))
            i += len(block_lines)
        else:
            i += 1
    return cards

def extract_keywords(block_text):
    """Extract title and summary keywords for search."""
    title_m = re.search(r'title="([^"]+)"', block_text)
    summary_m = re.search(r'summary="([^"]+)"', block_text)
    title = title_m.group(1) if title_m else ''
    summary = summary_m.group(1) if summary_m else ''
    
    # Extract meaningful keywords (>=3 chars, no punctuation)
    keywords = set()
    for text in [title, summary]:
        # Chinese characters (2+ consecutive)
        cn_words = re.findall(r'[\u4e00-\u9fff]{2,}', text)
        keywords.update(cn_words)
    return title, summary, keywords

def read_script_files():
    """Read all script and systems files."""
    files = []
    for d in [SCRIPT_DIR, SYSTEMS_DIR]:
        if not os.path.isdir(d):
            continue
        for fname in os.listdir(d):
            if fname.endswith('.rpy'):
                fpath = os.path.join(d, fname)
                with open(fpath, 'r', encoding='utf-8') as f:
                    content = f.read()
                files.append((fname, content))
    return files

def audit_card(sid, block_text, script_files):
    """Check if card content appears in scripts. Returns (matched, evidence)."""
    title, summary, keywords = extract_keywords(block_text)
    
    # Search for title in scripts
    matched_files = []
    for fname, content in script_files:
        if title and title in content:
            matched_files.append((fname, 'title'))
        # Search for significant keywords (>=4 chars for higher precision)
        for kw in keywords:
            if len(kw) >= 4 and kw in content:
                matched_files.append((fname, kw))
                break
    
    return len(matched_files) > 0, matched_files[:3]

def main():
    cards = read_cards()
    print(f"Total cards loaded: {len(cards)}")
    
    # Filter unaudited cards
    unaudited = []
    for sid, block_text in cards:
        status_m = re.search(r'status="([^"]+)"', block_text)
        status = status_m.group(1) if status_m else ''
        if '未审计' in status:
            unaudited.append((sid, block_text, status))
    
    print(f"Unaudited cards: {len(unaudited)}")
    
    # Read scripts
    print("Reading script files...")
    script_files = read_script_files()
    print(f"Script files loaded: {len(script_files)}")
    
    # Audit each card
    results = []
    for sid, block_text, status in unaudited:
        matched, evidence = audit_card(sid, block_text, script_files)
        title_m = re.search(r'title="([^"]+)"', block_text)
        title = title_m.group(1) if title_m else ''
        results.append((sid, title, matched, evidence))
        
        icon = '✅' if matched else '❌'
        evidence_str = f' → {evidence[0][0]}:{evidence[0][1]}' if evidence else ''
        print(f"  {icon} {sid}: {title[:30]}{evidence_str}")
    
    # Summary
    matched_count = sum(1 for _, _, matched, _ in results if matched)
    print(f"\n=== Summary ===")
    print(f"Total unaudited: {len(results)}")
    pct = (100 * matched_count / len(results)) if results else 0
    print(f"Matched in scripts: {matched_count} ({pct:.0f}%)")
    print(f"Unmatched: {len(results) - matched_count}")
    
    # Breakdown by U-series
    for u in ['U1','U2','U3','U4','U5','U6','U7']:
        u_results = [(sid, title, matched, ev) for sid, title, matched, ev in results if sid.startswith(u)]
        if u_results:
            m = sum(1 for _, _, matched, _ in u_results if matched)
            print(f"  {u}: {m}/{len(u_results)} matched")

if __name__ == '__main__':
    main()