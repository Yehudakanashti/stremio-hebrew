import re, json, sys, os
# usage: srt_tools.py split <srt> <outdir> <cues_per_chunk>   -> chunk_NN.json  [{"i":n,"t":"text"}...]
#        srt_tools.py merge <srt> <chunkdir> <out.srt> <out.vtt> -> rebuilds with original timings, Hebrew text, RTL marks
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
def wrap(s, width=42):
    words = s.split(); lines = []; cur = ''
    for w in words:
        if cur and len(cur) + 1 + len(w) > width: lines.append(cur); cur = w
        else: cur = (cur + ' ' + w).strip()
    if cur: lines.append(cur)
    if len(lines) > 2:  # at most two lines: rebalance
        half = len(words) // 2
        lines = [' '.join(words[:half]), ' '.join(words[half:])]
    return lines
def merge(srt, chunkdir, out_srt, out_vtt):
    cues = parse(srt); he = {}
    for f in sorted(os.listdir(chunkdir)):
        if f.startswith('he_') and f.endswith('.json'):
            for c in json.load(open(os.path.join(chunkdir, f), encoding='utf-8')): he[int(c['i'])] = c['t']
    missing = [c['i'] for c in cues if c['i'] not in he]
    RLM = '\u200f'
    srt_out = []; vtt_out = ['WEBVTT', '']
    for c in cues:
        txt = he.get(c['i'], '').strip()
        if not txt: continue
        lines = [RLM + l for l in wrap(txt)]
        srt_out += [str(c['i']), f"{c['a']} --> {c['b']}", *lines, '']
        vtt_out += [f"{c['a'].replace(',', '.')} --> {c['b'].replace(',', '.')}", *lines, '']
    open(out_srt, 'w', encoding='utf-8', newline='\n').write('\n'.join(srt_out))
    open(out_vtt, 'w', encoding='utf-8', newline='\n').write('\n'.join(vtt_out))
    print('cues', len(cues), 'translated', len(cues) - len(missing), 'missing', missing[:20])
if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'split': split(sys.argv[2], sys.argv[3], int(sys.argv[4]))
    elif cmd == 'merge': merge(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
