"""Added for the forward-test recovery (Nov 28, 2026): the v7.1 history scores for each chunk feats.py wrote,
called the way score_fwd.py calls them. The original ran this step by hand between feats.py and score.py. It is a
separate script because feats.py only flushes its groups_k.csv files when it exits. Run with cwd = the work folder."""
import glob, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
d = os.getcwd().replace(chr(92), '/')
for k in range(len(glob.glob('cut_*.jsonl'))):
    subprocess.run([sys.executable, '-c', f"from socialscope import history; history.score(['{d}/cut_{k}.jsonl'], groups='{d}/groups_{k}.csv', out_dir='{d}/scores_{k}', oldest='{d}/oldest_all.json')"], cwd=C.REPO, check=True, capture_output=True)
    print('chunk', k, 'scored', flush=True)
