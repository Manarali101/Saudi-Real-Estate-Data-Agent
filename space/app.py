"""Starts the app from its GitHub repository, so the Space and the published code are always the same."""
import importlib.util, io, sys, tarfile, urllib.request
from pathlib import Path

REPO, BRANCH = "Manarali101/Saudi-Real-Estate-Data-Agent", "main"
raw = urllib.request.urlopen(f"https://codeload.github.com/{REPO}/tar.gz/refs/heads/{BRANCH}", timeout=120).read()
tarfile.open(fileobj=io.BytesIO(raw)).extractall("code", filter="data")
main = next(Path("code").glob("*/app/app.py")).resolve()
spec = importlib.util.spec_from_file_location("agent_site", main)
site = importlib.util.module_from_spec(spec); sys.modules["agent_site"] = site
spec.loader.exec_module(site)
site.app.launch(show_error=False)
