import re, json, sys, os
# usage: episode_subs_tools.py split <srt> <outdir> <cues_per_chunk>   -> chunk_NN.json  [{"i":n,"t":"text"}...]
#        episode_subs_tools.py merge <srt> <chunkdir> <out.srt> <out.vtt> -> rebuilds with original timings, Hebrew text, RTL marks
#        episode_subs_tools.py polish <our.he.srt> <out.srt> <out.vtt>   -> sentence-aware line breaks, tails re-flowed, RLM both ends
RLM = '\u200f'
SENT_END = re.compile(r'[\.\!\?\u2026]["\u201d\u05f4]?\s+')
def parse(path):
    t = open(path, 'rb').read().decode('utf-8-sig', errors='replace').replace('\r\n', '\n')
    cues = []
    for b in re.split(r'\n\s*\n', t.strip()):
        lines = b.strip().split('\n')
        if len(lines) < 2: continue
        m = re.match(r'(\d\d:\d\d:\d\d,\d\d\d) --> (\d\d:\d\d:\d\d,\d\d\d)', lines[1])
        if not m: continue
        cues.append({'i': len(cues) + 1, 'a': m.group(1), 'b': m.group(2), 't': ' '.join(x.strip() for x in lines[2:]).strip()})
    return cues
def split(srt, outdir, n):
    cues = parse(srt); os.makedirs(outdir, exist_ok=True)
    for k in range(0, len(cues), n):
        part = [{'i': c['i'], 't': c['t']} for c in cues[k:k + n]]
        json.dump(part, open(os.path.join(outdir, 'chunk_%02d.json' % (k // n + 1)), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('cues', len(cues), 'chunks', (len(cues) + n - 1) // n)
def _best_split(s, width, pattern):
    best = None
    for m in pattern.finditer(s):
        a, b = s[:m.end()].rstrip(), s[m.end():].strip()
        if a and b and len(a) <= width and len(b) <= width:
            d = abs(len(a) - len(b))
            if best is None or d < best[0]: best = (d, [a, b])
    return best[1] if best else None
def wrap(s, width=42):
    s = ' '.join(s.split())
    if len(s) <= width: return [s]
    # 1) break after a sentence end, 2) after a comma, 3) balanced word break
    for pat in (SENT_END, re.compile(r'[,;:]\s+')):
        r = _best_split(s, width, pat)
        if r: return r
    words = s.split(); best = None
    for k in range(1, len(words)):
        a, b = ' '.join(words[:k]), ' '.join(words[k:])
        if len(a) <= width and len(b) <= width:
            d = abs(len(a) - len(b))
            if best is None or d < best[0]: best = (d, [a, b])
    if best: return best[1]
    half = len(words) // 2  # too long for two lines of width: two balanced long lines
    return [' '.join(words[:half]), ' '.join(words[half:])]
def _secs(t):
    h, m, r = t.replace(',', '.').split(':'); return int(h) * 3600 + int(m) * 60 + float(r)
def reflow(cues, max_gap=1.5, max_len=84, max_words=4):
    """A cue that ends mid-sentence right after a finished sentence hands its short tail to the next cue."""
    moved = 0
    for i in range(len(cues) - 1):
        txt = cues[i]['t']; nxt = cues[i + 1]
        if not txt or not nxt['t'] or re.search(r'[\.\!\?\u2026]["\u201d\u05f4]?$', txt): continue
        ends = list(SENT_END.finditer(txt))
        if not ends: continue
        tail = txt[ends[-1].end():].strip()
        if not tail or len(tail.split()) > max_words: continue
        if _secs(nxt['a']) - _secs(cues[i]['b']) > max_gap: continue
        if len(tail) + 1 + len(nxt['t']) > max_len: continue
        cues[i]['t'] = txt[:ends[-1].end()].rstrip(); nxt['t'] = tail + ' ' + nxt['t']; moved += 1
    return moved
def emit(cues, out_srt, out_vtt):
    srt_out = []; vtt_out = ['WEBVTT', '']
    for c in cues:
        txt = c['t'].strip()
        if not txt: continue
        lines = [RLM + l + RLM for l in wrap(txt)]
        srt_out += [str(c['i']), f"{c['a']} --> {c['b']}", *lines, '']
        vtt_out += [f"{c['a'].replace(',', '.')} --> {c['b'].replace(',', '.')}", *lines, '']
    open(out_srt, 'w', encoding='utf-8', newline='\n').write('\n'.join(srt_out))
    open(out_vtt, 'w', encoding='utf-8', newline='\n').write('\n'.join(vtt_out))
def merge(srt, chunkdir, out_srt, out_vtt):
    cues = parse(srt); he = {}
    for f in sorted(os.listdir(chunkdir)):
        if f.startswith('he_') and f.endswith('.json'):
            for c in json.load(open(os.path.join(chunkdir, f), encoding='utf-8')): he[int(c['i'])] = c['t']
    missing = [c['i'] for c in cues if c['i'] not in he]
    for c in cues: c['t'] = he.get(c['i'], '').strip()
    moved = reflow(cues); emit(cues, out_srt, out_vtt)
    print('cues', len(cues), 'translated', len(cues) - len(missing), 'missing', missing[:20], 'tails moved', moved)
def polish(in_srt, out_srt, out_vtt):
    """Re-flow and re-wrap an already translated Hebrew .srt of ours."""
    cues = parse(in_srt)
    for c in cues: c['t'] = c['t'].replace(RLM, '').strip()
    moved = reflow(cues); emit(cues, out_srt, out_vtt)
    print('cues', len(cues), 'tails moved to the next cue', moved)
if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'split': split(sys.argv[2], sys.argv[3], int(sys.argv[4]))
    elif cmd == 'merge': merge(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
    elif cmd == 'polish': polish(sys.argv[2], sys.argv[3], sys.argv[4])
