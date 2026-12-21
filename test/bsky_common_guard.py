"""Dec 21 2026: two modules are named `common`: bluesky/detect/common.py (imported by the Bluesky scorers) and
scripts/repull_run/common.py (imported by the weekly-botcheck and botfinds code). In one test process whichever is
imported first owns the name, and the scorers then fail with "module 'common' has no attribute 'bc'".

    with own_common():
        import score_window as sw      # binds the Bluesky common

sets a foreign `common` aside while the scorers import theirs, then puts it back, so each side keeps its own.
"""
import contextlib
import os
import sys

_BSKY = os.path.normcase(os.path.join("bluesky", "detect", "common.py"))


@contextlib.contextmanager
def own_common():
    foreign = sys.modules.get("common")
    if foreign is not None and os.path.normcase(getattr(foreign, "__file__", "") or "").endswith(_BSKY):
        foreign = None
    if foreign is not None:
        del sys.modules["common"]
    try:
        yield
    finally:
        if foreign is not None:
            sys.modules["common"] = foreign
