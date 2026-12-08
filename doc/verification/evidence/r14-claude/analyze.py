import json, sys, subprocess, collections
raw, video, grab_start_ms, label = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
windows = json.loads(sys.argv[5]) if len(sys.argv) > 5 else None
d = json.load(open(raw))
t0perf, t0epoch = d['t0perf'], d['t0epoch']
def ep(tperf): return (tperf - t0perf) / 1000.0
S = d['samples']; W = d['ws']; R = d['raf']
end = max(ep(s['w']) for s in S)
if not windows: windows = [["all", 0, end]]
fm = subprocess.run(['ffmpeg', '-v', 'error', '-i', video, '-f', 'framemd5', '-'], capture_output=True, text=True).stdout.splitlines()
vh = [l.split(',')[-1].strip() for l in fm if l and not l.startswith('#')]
off = (grab_start_ms - t0epoch) / 1000.0
vt = [off + i / 60.0 for i in range(len(vh))]
mp = subprocess.run(['ffmpeg', '-i', video, '-vf', 'mpdecimate,showinfo', '-f', 'null', '-'], capture_output=True, text=True).stderr
import re
mpt = [off + float(x) for x in re.findall(r'pts_time:([0-9.]+)', mp)]
pr = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries', 'stream=avg_frame_rate,r_frame_rate,nb_frames:format=duration', '-of', 'json', video], capture_output=True, text=True).stdout
topics = collections.Counter(w['topic'] for w in W)
rows = []
for name, a, b in windows:
    span = b - a
    ss = [s for s in S if a <= ep(s['w']) < b]
    dist = sum(1 for i, s in enumerate(ss) if i == 0 or s['h'] != ss[i - 1]['h'])
    mads = [s['mad'] for s in ss if s['mad'] > 0]
    ws = [w for w in W if a <= ep(w['t']) < b]
    by = collections.defaultdict(list)
    for w in ws: by[w['topic']].append(w)
    pose_topic = max(by, key=lambda k: len(by[k]) if 'pose' in k else -1) if by else ''
    pw = by.get(pose_topic, [])
    pchg = sum(1 for i, w in enumerate(pw) if i > 0 and w['h'] != pw[i - 1]['h'])
    rf = [r for r in R if a <= ep(r) < b]
    gaps = [(rf[i + 1] - rf[i]) for i in range(len(rf) - 1)]
    vv = [(t, h) for t, h in zip(vt, vh) if a <= t < b]
    vd = sum(1 for i, x in enumerate(vv) if i > 0 and x[1] != vv[i - 1][1])
    md = sum(1 for t in mpt if a <= t < b)
    rows.append(dict(window=name, span_s=round(span, 2), raf_fps=round(len(rf) / span, 1), raf_gap_ms_max=round(max(gaps), 1) if gaps else None,
        raf_gaps_over_25ms=sum(1 for g in gaps if g > 25), ws_msgs_per_s=round(len(ws) / span, 1), pose_topic=pose_topic,
        pose_msgs_per_s=round(len(pw) / span, 1), pose_payload_changes_per_s=round(pchg / span, 1),
        canvas_samples_per_s=round(len(ss) / span, 1), canvas_distinct_per_s=round(dist / span, 1),
        canvas_mean_abs_diff_of_changed_frames=round(sum(mads) / len(mads), 4) if mads else 0,
        video_frames=len(vv), video_exact_distinct_per_s=round(vd / span, 1), mpdecimate_kept_per_s=round(md / span, 1)))
out = dict(label=label, renderer=d['renderer'], plain_raf_fps=round(d['plain_raf_fps'], 1), ffprobe=json.loads(pr), topics=dict(topics), windows=rows)
print(json.dumps(out, indent=1))
