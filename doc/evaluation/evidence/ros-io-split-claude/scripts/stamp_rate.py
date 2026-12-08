"""Read `ros2 topic echo --field header.stamp` YAML documents from stdin and
print the message rate in simulation time (count-1 over stamp span) plus any
gaps larger than 1.5x the median period."""

import statistics
import sys

import yaml

stamps = []
for doc in sys.stdin.read().split('---'):
    doc = doc.strip()
    if not doc:
        continue
    try:
        m = yaml.safe_load(doc)
        stamps.append(int(m['sec']) + int(m['nanosec']) / 1e9)
    except Exception:
        pass
stamps = sorted(set(stamps))
if len(stamps) < 3:
    sys.exit(f'only {len(stamps)} stamps')
periods = [b - a for a, b in zip(stamps, stamps[1:])]
median = statistics.median(periods)
gaps = sum(p > 1.5 * median for p in periods)
print(f'{len(stamps)} msgs over {stamps[-1] - stamps[0]:.3f} s sim time: '
      f'{(len(stamps) - 1) / (stamps[-1] - stamps[0]):.2f} Hz, median period {median * 1000:.2f} ms, gaps>1.5x median: {gaps}')
