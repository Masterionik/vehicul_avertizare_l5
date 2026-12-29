"""Nonblocking AVS process leases. Keep lock files in place to avoid inode races."""
import fcntl
import hashlib
import os


def acquire(path):
    key = hashlib.sha256(os.fsencode(os.path.realpath(path))).hexdigest()
    fd = os.open("/tmp/avs-" + key + ".lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    lease = os.fdopen(fd, "r+b")
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lease.close()
        raise OSError("AVS resource busy") from None
    return lease
