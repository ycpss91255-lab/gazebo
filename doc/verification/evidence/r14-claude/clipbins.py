import subprocess, sys, re, json
v = sys.argv[1]; binw = 0.5
pr = json.loads(subprocess.run(['ffprobe','-v','error','-select_streams','v','-show_entries','stream=avg_frame_rate,nb_frames,width,height:format=duration','-of','json',v],capture_output=True,text=True).stdout)
fm = [l.split(',') for l in subprocess.run(['ffmpeg','-v','error','-i',v,'-f','framemd5','-'],capture_output=True,text=True).stdout.splitlines() if l and not l.startswith('#')]
tb = 1/60
hs = [x[-1].strip() for x in fm]
st = subprocess.run(['ffmpeg','-i',v,'-vf','tblend=all_mode=difference,signalstats,metadata=print:key=lavfi.signalstats.YAVG','-f','null','-'],capture_output=True,text=True).stderr
yavg = [float(x) for x in re.findall(r'YAVG=([0-9.]+)', st)]
mp = [float(x) for x in re.findall(r'pts_time:([0-9.]+)', subprocess.run(['ffmpeg','-i',v,'-vf','mpdecimate,showinfo','-f','null','-'],capture_output=True,text=True).stderr)]
n = len(hs); dur = n/60
bins = []
for b in range(int(dur/binw+0.999)):
    a, e = b*binw, (b+1)*binw
    idx = [i for i in range(1,n) if a <= i/60 < e]
    ch = sum(1 for i in idx if hs[i] != hs[i-1])
    yv = [yavg[i-1] for i in idx if i-1 < len(yavg)]
    bins.append(dict(t=a, exact_changes_per_s=round(ch/binw,1), mpdecimate_per_s=round(sum(1 for t in mp if a<=t<e)/binw,1), mean_diff_yavg=round(sum(yv)/len(yv),3) if yv else 0))
moving = [x for x in bins if x['exact_changes_per_s'] >= 10]
tot = sum(1 for i in range(1,n) if hs[i]!=hs[i-1])
out = dict(video=v.split('/')[-1], ffprobe=pr, frames=n, exact_changes_total=tot, exact_changes_per_s=round(tot/dur,1), mpdecimate_total=len(mp), mpdecimate_per_s=round(len(mp)/dur,1),
  moving_bins_s=len(moving)*binw, exact_changes_per_s_in_moving_bins=round(sum(x['exact_changes_per_s'] for x in moving)/len(moving),1) if moving else 0,
  mpdecimate_per_s_in_moving_bins=round(sum(x['mpdecimate_per_s'] for x in moving)/len(moving),1) if moving else 0, bins=bins)
print(json.dumps(out))
