"""Dec 21 2026: scripts default to the checkout they live in, not ~/socialscope (an old PC clone at that path was
deleted Dec 21; on the server ~/socialscope IS the checkout, so both machines keep working)."""
import os, re, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class RepoDefault(unittest.TestCase):
    def test_common_repo_is_this_checkout_without_env(self):
        env = {k: v for k, v in os.environ.items() if k != "SOCIALSCOPE_REPO"}
        env["HOME"] = env["USERPROFILE"] = os.path.join(ROOT, "no_such_home")    # ~ must not matter
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import common; "
                "print(common.REPO); print(sys.argv[2] in sys.path)")
        r = subprocess.run([sys.executable, "-I", "-c", code, os.path.join(ROOT, "scripts", "repull_run"), ROOT],
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        repo, on_path = r.stdout.split()
        self.assertEqual(os.path.normcase(os.path.abspath(repo)), os.path.normcase(ROOT))
        self.assertEqual(on_path, "True")

    def test_no_code_default_points_at_home_socialscope(self):
        rx = re.compile(r"""expanduser\(\s*r?["']~[/\\]socialscope(["'/\\])|["']C:\\+Users\\+carri\\+socialscope["'\\]""")
        hits = []
        for d, _, fs in os.walk(os.path.join(ROOT, "scripts")):
            for f in fs:
                if f.endswith(".py"):
                    p = os.path.join(d, f)
                    for i, line in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
                        if rx.search(line):
                            hits.append(f"{os.path.relpath(p, ROOT)}:{i}")
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
