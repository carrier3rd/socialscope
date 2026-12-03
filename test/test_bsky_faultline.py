"""Fault Line on Bluesky v1 (bluesky/faultline/fl_run.py): pure steps on synthetic data only."""
import os, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "bluesky", "faultline"))
import fl_run as F  # noqa: E402
import fl_constants as C  # noqa: E402

H, D = 3600, 86400


class Steps(unittest.TestCase):
    def test_constants_pin(self):
        self.assertEqual(len(F.check_constants()), 64)

    def test_arrivals_first_reply_in_window_target_excluded(self):
        posts = {"p": ("T", 1000)}
        reps = [("a", "p", 1000 + 10), ("a", "p", 1000 + 5), ("T", "p", 1100), ("b", "p", 1000 + 48 * H),
                ("c", "p", 999), ("d", "q", 2000)]
        self.assertEqual(sorted(F.arrivals(reps, posts)), [("p", "a", 1005)])

    def test_outsider_needs_no_reply_to_that_target_in_28_days(self):
        t = 100 * D
        hist = {("a", "T"): [t - 27 * D], ("b", "T"): [t - 29 * D], ("c", "U"): [t - D], ("e", "T"): [t]}
        arr = [("p", x, t) for x in "abcde"]
        self.assertEqual(F.outsider_flags(arr, hist, {"p": "T"}), [False, True, True, True, True])

    def test_nb_ppf(self):
        self.assertEqual(F.nb_ppf(0, 0, 0.999), 0)
        self.assertEqual(F.nb_ppf(2.0, 2.0, 0.5), 2)            # Poisson(2): P(<=1)=0.406, P(<=2)=0.677
        self.assertGreater(F.nb_ppf(2.0, 20.0, 0.999), F.nb_ppf(2.0, 2.0, 0.999))   # overdispersion widens it

    def test_waves_only_where_a_post_stands_out(self):
        base = [3] + [0] * (C.FOLLOW_H - 1)              # every post: a small first-hour rush, nothing later
        counts = {f"p{i}": list(base) for i in range(30)}
        counts["big"] = [3] * 5 + [40] + [0] * (C.FOLLOW_H - 6)   # a second wave at hour 5
        counts["rush"] = [15] + [0] * (C.FOLLOW_H - 1)   # a far bigger first-hour rush (9 would still be ordinary)
        acct = {u: "T" for u in counts}
        w = F.find_waves(counts, acct)
        self.assertEqual(w["big"], 5)                    # hours 1-4 have 3 outsiders: under the minimum of 5
        self.assertIn("rush", w)
        self.assertNotIn("p0", w)

    def test_few_landfalls_no_expectation(self):
        counts = {"a": [50] + [0] * (C.FOLLOW_H - 1), "b": [0] * C.FOLLOW_H}
        self.assertEqual(F.find_waves(counts, {"a": "T", "b": "T"}), {})

    def test_label(self):
        self.assertEqual(F.label(10000, [10000 - 7000]), "quote-traced")
        self.assertEqual(F.label(10000, [10000 - 7300, 10001]), "untraced")
        self.assertEqual(F.label(10000, []), "untraced")


    def test_path_flags(self):
        t = 100 * H
        quotes = [("q1", "Q", t - 3 * H), ("q2", "Z", t + 60)]            # q2 is made after the arrivals
        qrep = {"q1": [("a", t - 2 * H), ("b", t - 13 * H), ("c", t + 10)], "q2": [("d", t - 10)]}
        arr = [("a", t), ("b", t), ("c", t), ("d", t), ("Q", t), ("e", t)]
        # a replied to q1 2 h before: yes; b's reply is older than 12 h and older than q1: no; c replied after
        # arriving: no; d replied to a quote that did not exist yet: no; Q made the quote itself: yes; e: no
        self.assertEqual(F.path_flags(arr, quotes, qrep), [True, False, False, False, True, False])

    def test_label_v2(self):
        self.assertEqual(F.label_v2(1, 10, False), "quote-path-traced")      # 10% exactly
        self.assertEqual(F.label_v2(0, 10, True), "quote-nearby")
        self.assertEqual(F.label_v2(0, 0, False), "untraced")


    def test_path_kinds_and_likes_count_as_a_path(self):
        t = 100 * H
        quotes = [("q1", "Q", t - 3 * H)]
        reps = {"q1": [("a", t - H)]}
        likes = {"q1": [("b", t - 2 * H), ("c", t - 4 * H), ("d", t + 5)]}   # c liked before the quote existed?
        touched = {"q1": reps["q1"] + likes["q1"]}
        arr = [("a", t), ("b", t), ("c", t), ("d", t), ("Q", t)]
        # c's like is dated before the quote was made (client-claimed time): not a path
        self.assertEqual(F.path_flags(arr, quotes, touched), [True, True, False, False, True])
        self.assertEqual(F.path_kinds("b", t, quotes, reps, likes), {"liked"})
        self.assertEqual(F.path_kinds("Q", t, quotes, reps, likes), {"made the quote"})


if __name__ == "__main__":
    unittest.main()
