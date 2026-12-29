"""Container healthcheck: healthy as soon as Django answers (any HTTP status counts)."""
import sys
import urllib.error
import urllib.request

try:
    urllib.request.urlopen("http://127.0.0.1:8000/", timeout=4)
except urllib.error.HTTPError:
    pass  # e.g. 400 DisallowedHost: the server is up
except Exception:
    sys.exit(1)
