#!/usr/bin/env bash
# Build dist/<skill>.skill (a zip whose root folder is the skill) from skills/<skill>/.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
name="${1:-doc-explainer}"
mkdir -p "$root/dist"
python3 - "$root/skills" "$name" "$root/dist/$name.skill" <<'PY'
import os, sys, zipfile
base, name, out = sys.argv[1:]
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for d, dirs, files in os.walk(os.path.join(base, name)):
        dirs[:] = sorted(x for x in dirs if x != "__pycache__")
        for f in sorted(files):
            if not f.endswith(".pyc"):
                p = os.path.join(d, f)
                z.write(p, os.path.relpath(p, base))
PY
echo "built dist/$name.skill"
