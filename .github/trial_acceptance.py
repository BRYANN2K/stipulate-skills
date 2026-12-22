"""accept-all.py <dépôt> [-j N] [spec...] : lance les tests d'acceptation de chaque spec (toutes par défaut), N à la fois."""
import re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
args = sys.argv[1:]; repo = Path(args.pop(0)); jobs = 3
shard = None
if "--shard" in args: i = args.index("--shard"); shard = (int(args[i + 1]), int(args[i + 2])); del args[i:i + 3]
if "-j" in args: i = args.index("-j"); jobs = int(args[i + 1]); del args[i:i + 2]
names = args or sorted(p.name for p in (repo / "tests/acceptance").iterdir() if p.is_dir() and any(p.glob("*_test.py")))
if shard: names = names[shard[0]::shard[1]]
out = Path("/tmp/resultats"); out.mkdir(parents=True, exist_ok=True)
def one(n):
    s = time.time()
    r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", f"tests/acceptance/{n}", "-p", "*_test.py"], cwd=repo, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    text = r.stdout + r.stderr; (out / f"{n}.txt").write_text(text)
    ran = re.findall(r"^Ran (\d+) tests?", text, re.M); bad = re.findall(r"^(?:FAIL|ERROR): (\S+)", text, re.M)
    print(f"{'✓' if r.returncode == 0 and ran and ran[-1] != '0' else '✗'} {n:24} {ran[-1] if ran else '?':>3} tests {time.time() - s:5.0f} s {' '.join(bad)}", flush=True)
    if r.returncode: print(text[-3000:], flush=True)
    return r.returncode == 0 and bool(ran) and ran[-1] != "0"
t = time.time()
with ThreadPoolExecutor(jobs) as pool: ok = list(pool.map(one, names))
print(f"{sum(ok)}/{len(ok)} specs vertes en {time.time() - t:.0f} s"); sys.exit(0 if all(ok) else 1)
