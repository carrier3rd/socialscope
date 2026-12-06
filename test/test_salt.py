"""socialscope/salt.py (changed Dec 6 2026): get() must fail loudly when no salt is found instead of silently
making a new one, create() makes one only on purpose and never overwrites it, and SOCIALSCOPE_SALT wins over the
file. Every test works in a temporary folder with made-up salts; no real salt is read or printed."""
import os, sys, tempfile, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from socialscope import salt  # noqa: E402


class SaltTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, ".socialscope_salt")
        env = {k: v for k, v in os.environ.items() if k != salt.ENV}
        self.env = mock.patch.dict(os.environ, env, clear=True)
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_missing_salt_raises_and_creates_nothing(self):
        with self.assertRaises(salt.SaltMissing) as cm:
            salt.get(path=self.path)
        self.assertFalse(os.path.exists(self.path))
        self.assertIn("salt.create()", str(cm.exception))
        self.assertIsInstance(cm.exception, FileNotFoundError)

    def test_default_path_is_cwd_and_still_raises(self):
        old = os.getcwd()
        os.chdir(self.tmp.name)
        try:
            with self.assertRaises(salt.SaltMissing):
                salt.get()
            self.assertFalse(os.path.exists(".socialscope_salt"))
        finally:
            os.chdir(old)

    def test_empty_file_raises(self):
        open(self.path, "w").close()
        with self.assertRaises(salt.SaltMissing):
            salt.get(path=self.path)

    def test_create_is_stable_on_reread(self):
        s1 = salt.create(self.path)
        self.assertTrue(os.path.exists(self.path))
        self.assertEqual(len(s1), 16)
        self.assertEqual(salt.get(path=self.path), s1)
        self.assertEqual(salt.create(self.path), s1)  # never overwritten
        self.assertEqual(salt.get(path=self.path, create=True), s1)

    def test_get_create_opt_in(self):
        s = salt.get(path=self.path, create=True)
        self.assertTrue(os.path.exists(self.path))
        self.assertEqual(salt.get(path=self.path), s)

    def test_env_wins_over_file(self):
        salt.create(self.path)
        with mock.patch.dict(os.environ, {salt.ENV: "env-test-salt"}):
            self.assertEqual(salt.get(path=self.path), "env-test-salt")
            # env also satisfies a call with no file at all
            self.assertEqual(salt.get(path=os.path.join(self.tmp.name, "none")), "env-test-salt")

    def test_argument_wins_over_env(self):
        with mock.patch.dict(os.environ, {salt.ENV: "env-test-salt"}):
            self.assertEqual(salt.get("arg-test-salt", path=self.path), "arg-test-salt")


if __name__ == "__main__":
    unittest.main()
