"""One hashing salt per project, so the same account keeps the same hash across runs and tools.

Order: an explicit salt argument, then the SOCIALSCOPE_SALT environment variable, then the file
.socialscope_salt in the working directory. Keep that file private: with it, hashed names can be matched back
to usernames by anyone holding the username list.

First-time setup (once per project, from the project folder):

    python -I -c "from socialscope import salt; salt.create()"

Changed Dec 6 2026: get() used to create a new random salt silently when it found none. Run from another folder,
that made a second salt there, and every hash it wrote stopped matching earlier outputs without any warning. get()
now raises SaltMissing instead; a salt is only made by create() or get(create=True), on purpose."""
import os

DEFAULT_PATH = ".socialscope_salt"
ENV = "SOCIALSCOPE_SALT"


class SaltMissing(FileNotFoundError):
    """No salt was given, SOCIALSCOPE_SALT is unset, and the salt file is missing or empty."""


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read().strip()


def create(path=DEFAULT_PATH):
    """Make the project salt file at path if it does not exist yet, and return the salt in it.
    An existing salt file is never overwritten, so calling this twice gives the same salt. Never prints the salt."""
    return _make(path)


def _make(path):
    if os.path.exists(path):
        s = _read(path)
        if not s:
            raise SaltMissing(f"salt file {os.path.abspath(path)} exists but is empty; delete it and run "
                              f"create() again only if no earlier output was hashed with it")
        return s
    s = os.urandom(8).hex()
    # O_EXCL: fail rather than overwrite if another process made the file in the meantime
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(s)
    return s


def get(salt=None, path=DEFAULT_PATH, create=False):
    """The salt to hash with. Raises SaltMissing when none is found, unless create=True (first-time setup only)."""
    if salt:
        return salt
    if os.environ.get(ENV):
        return os.environ[ENV]
    if os.path.exists(path):
        s = _read(path)
        if s:
            return s
    if create:
        return _make(path)
    raise SaltMissing(
        f"no hashing salt found: no salt argument, {ENV} is not set, and {os.path.abspath(path)} is "
        f"missing or empty. Run from the project folder that holds {DEFAULT_PATH}, or set {ENV}. "
        f"First-time setup only (a new salt makes new hashes that match no earlier output): "
        f'python -I -c "from socialscope import salt; salt.create()"')
