"""Shared local-only Strata startup for CLI and the workshop."""

import json
from pathlib import Path


def command(local):
    directory = Path.home()/".local/share/strata"
    profile = directory/"install/strata-qwen4-35b-a3b-compact.json"
    config = json.loads(profile.read_text())
    if not Path(config["cwd"]).is_dir():
        config["cwd"] = str(directory/"components/control")
    local.write_text(json.dumps(config))
    return ["strata","serve","--profile",str(local),"--offline","--host","127.0.0.1","--port","8788"]
