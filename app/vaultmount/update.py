"""Optional update check against GitHub Releases. One GET, no identifying data, never auto-installs."""
import json
import re
import urllib.request

from . import APP_NAME, APP_VERSION


def _ver(s):
    return tuple(int(x) for x in re.findall(r"\d+", s)[:3]) or (0,)


def check_latest(repo, timeout=6):
    """Returns (version, url) of the latest release, or None if unavailable."""
    if not repo:
        return None
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest",
                                 headers={"User-Agent": APP_NAME, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.load(r)
    tag = data.get("tag_name") or ""
    return tag.lstrip("vV"), data.get("html_url") or f"https://github.com/{repo}/releases"


def is_newer(latest, current=APP_VERSION):
    return _ver(latest) > _ver(current)
