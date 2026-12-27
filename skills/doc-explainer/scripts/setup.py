#!/usr/bin/env python3
"""One-time setup for doc-explainer (shares its asset cache with sketch-explainer). Safe to re-run (skips what is already installed and working).

Installs into $SKETCH_ASSETS (default ~/.cache/sketch-explainer):
  node/     Open Peeps (CC0), Tabler icons (MIT), react, esbuild -> peeps.cjs bundle   (npm)
  fonts/    13 handwriting fonts (SIL OFL)                                            (google/fonts on GitHub)
  voices/   offline TTS voices for sherpa-onnx; each install is smoke-tested          (see sources.json)
Python deps: numpy opencv-python-headless pillow cairocffi cairosvg soundfile "sherpa-onnx<2" pymupdf python-pptx
Optional: LibreOffice (soffice) for exact PPTX/DOCX -> PDF conversion in ingest.py.
System deps: ffmpeg, node + npm, curl (recommended).

Downloads try sources in the priority order of sources.json, using curl first and Python urllib
as a fallback (some sandboxes block one or the other). A host that refuses a connection is skipped
for the rest of the run. Set SKETCH_MIRROR (URL or local folder) to make your own mirror the first
choice; create one with --make-mirror on a machine where downloads work.

Usage:
  python3 setup.py [--lang en,ko] [--all-voices]     install (default: Supertonic 3 voice for en+ko)
  python3 setup.py --check                            verify everything + synthesize a test phrase per voice
  python3 setup.py --make-mirror DIR                  export installed assets as a mirror (push it to your own
                                                      GitHub repo, or copy the folder to an offline machine)
"""
import os, sys, json, shutil, subprocess, tarfile, argparse, re, hashlib, tempfile, urllib.request
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.expanduser(os.environ.get("SKETCH_ASSETS", "~/.cache/sketch-explainer"))
MIRROR = os.environ.get("SKETCH_MIRROR", "").rstrip("/")
SOURCES = json.load(open(os.path.join(HERE, "sources.json")))
FONTS = {
    "PatrickHand-Regular.ttf": "patrickhand/PatrickHand-Regular.ttf",
    "Caveat-Variable.ttf": "caveat/Caveat%5Bwght%5D.ttf",
    "Kalam-Bold.ttf": "kalam/Kalam-Bold.ttf",
    "Kalam-Regular.ttf": "kalam/Kalam-Regular.ttf",
    "ArchitectsDaughter-Regular.ttf": "architectsdaughter/ArchitectsDaughter-Regular.ttf",
    "GochiHand-Regular.ttf": "gochihand/GochiHand-Regular.ttf",
    "IndieFlower-Regular.ttf": "indieflower/IndieFlower-Regular.ttf",
    "Gaegu-Bold.ttf": "gaegu/Gaegu-Bold.ttf",
    "NanumPenScript-Regular.ttf": "nanumpenscript/NanumPenScript-Regular.ttf",
    "HiMelody-Regular.ttf": "himelody/HiMelody-Regular.ttf",
    "GamjaFlower-Regular.ttf": "gamjaflower/GamjaFlower-Regular.ttf",
    "PoorStory-Regular.ttf": "poorstory/PoorStory-Regular.ttf",
    "YeonSung-Regular.ttf": "yeonsung/YeonSung-Regular.ttf",
}
PRIMARY_VOICE = "supertonic-3"                       # best offline voice, en + ko (+29 more languages)
FALLBACK_VOICE = {"en": "vits-piper-en_US-amy-medium", "ko": "vits-mimic3-ko_KO-kss_low"}
NODE_DEPS = ["@opeepsfun/open-peeps@1.0.6", "@tabler/icons@3.62.0", "react@18.3.1", "react-dom@18.3.1",
             "esbuild@0.25.12"]   # exact versions: icon names in references/catalog.md must not drift
SPLIT = 45 * 1024 * 1024                              # GitHub warns above 50 MB, refuses above 100 MB
_bad_hosts, _report = set(), []


def log(*a): print("[setup]", *a, flush=True)


# ================================================================ downloading
def _sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _get_one(url, dst):
    """Fetch a single URL or local path to dst. curl first, urllib fallback. Returns True on success."""
    if not re.match(r"^https?://", url):                                    # local mirror folder
        p = url[7:] if url.startswith("file://") else url
        if os.path.isfile(p):
            shutil.copy(p, dst); return True
        return False
    host = urlparse(url).netloc
    if host in _bad_hosts:
        return False
    tmp = dst + ".part"
    if shutil.which("curl"):
        r = subprocess.run(["curl", "-fsSL", "--connect-timeout", "12", "--retry", "2", "--max-time", "900",
                            "-o", tmp, url], capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 0:
            os.replace(tmp, dst); return True
        if r.returncode in (6, 7, 35, 56) or "403" in r.stderr or "Permission denied" in r.stderr:
            _bad_hosts.add(host)          # DNS / connect refused / proxy-blocked: don't keep retrying this host
    try:                                                                       # urllib fallback
        with urllib.request.urlopen(url, timeout=60) as resp, open(tmp, "wb") as f:
            shutil.copyfileobj(resp, f)
        if os.path.getsize(tmp) > 0:
            os.replace(tmp, dst); return True
    except Exception as ex:
        if isinstance(ex, (PermissionError, OSError)) and "404" not in str(ex):
            _bad_hosts.add(host)
    if os.path.exists(tmp):
        os.remove(tmp)
    return False


def fetch(url, dst, sha256=None, min_bytes=1):
    """Fetch url (or url.part00, .part01, ... from a mirror) into dst and verify it."""
    ok = _get_one(url, dst)
    if not ok:                                                                 # split file in a mirror?
        parts, k = [], 0
        while True:
            pp = f"{dst}.p{k:02d}"
            if not _get_one(f"{url}.part{k:02d}", pp):
                break
            parts.append(pp); k += 1
        if parts:
            with open(dst, "wb") as out:
                for pp in parts:
                    with open(pp, "rb") as f:
                        shutil.copyfileobj(f, out)
                    os.remove(pp)
            ok = True
    if not ok:
        _report.append(("FAIL", url)); return False
    if os.path.getsize(dst) < min_bytes or (sha256 and _sha256(dst) != sha256):
        _report.append(("BAD CHECKSUM/SIZE", url)); os.remove(dst); return False
    _report.append(("ok", url))
    return True


_mirror_sums = None


def mirror_sha256(url):
    """sha256 for a file in the mirror, from the SHA256SUMS that --make-mirror writes (None if unlisted)."""
    global _mirror_sums
    if not MIRROR or not url.startswith(MIRROR + "/"):
        return None
    if _mirror_sums is None:
        _mirror_sums = {}
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "SHA256SUMS")
            if _get_one(MIRROR + "/SHA256SUMS", p):
                for line in open(p, encoding="utf-8"):
                    parts = line.split()
                    if len(parts) == 2:
                        _mirror_sums[parts[1]] = parts[0]
    return _mirror_sums.get(url[len(MIRROR) + 1:])


def safe_extract(tb, dest, top):
    """Extract a voice tarball, refusing any member outside dest/<top>/ and links or devices."""
    with tarfile.open(tb) as t:
        members = t.getmembers()
        for m in members:
            name = os.path.normpath(m.name)
            if os.path.isabs(name) or name.split(os.sep)[0] != top or ".." in name.split(os.sep):
                raise ValueError(f"unexpected path in archive: {m.name}")
            if not (m.isfile() or m.isdir()):
                raise ValueError(f"link or special file in archive: {m.name}")
        if hasattr(tarfile, "data_filter"):
            t.extractall(dest, members=members, filter="data")
        else:
            t.extractall(dest, members=members)


def _expand(url):
    if "${MIRROR}" in url:
        return url.replace("${MIRROR}", MIRROR) if MIRROR else None
    return url


# ================================================================ python / node deps
def pip_install(*pkgs):
    cmd = [sys.executable, "-m", "pip", "install", "-q", *pkgs]
    if subprocess.run(cmd).returncode != 0:
        subprocess.run(cmd + ["--break-system-packages"], check=True)


def py_deps(install=True):
    """Missing Python packages: pip-installed, or with install=False only reported (returns False)."""
    missing = []
    for mod, pkg in [("numpy", "numpy"), ("cv2", "opencv-python-headless"), ("PIL", "pillow"),
                     ("cairocffi", "cairocffi"), ("cairosvg", "cairosvg"), ("soundfile", "soundfile"),
                     ("sherpa_onnx", "sherpa-onnx<2"), ("pymupdf", "pymupdf"), ("pptx", "python-pptx")]:
        try:
            m = __import__(mod)
            if mod == "sherpa_onnx" and m.__version__.startswith("2."):
                missing.append(pkg)   # 2.x removed the espeak-ng frontend that Piper/Mimic3 voices need
        except Exception:
            missing.append(pkg)
    if missing and not install:
        log("PROBLEM: missing Python packages (--no-pip):", *missing)
        return False
    if missing:
        log("pip install", *missing)
        pip_install(*missing)
    return True


def node_deps():
    nd = os.path.join(ASSETS, "node")
    os.makedirs(nd, exist_ok=True)
    if not os.path.exists(os.path.join(nd, "package.json")):
        json.dump({"name": "sketch-explainer-assets", "private": True}, open(os.path.join(nd, "package.json"), "w"))
    if not os.path.isdir(os.path.join(nd, "node_modules", "@opeepsfun", "open-peeps")):
        log("npm install (Open Peeps, Tabler icons, react, esbuild)")
        subprocess.run(["npm", "install", "--silent", "--no-audit", "--no-fund", *NODE_DEPS], cwd=nd, check=True)
    build_peeps_bundle(nd)


def build_peeps_bundle(nd):
    """Generate a static-import Effigy (the npm one uses dynamic require) and bundle it with esbuild."""
    out = os.path.join(nd, "peeps.cjs")
    if os.path.exists(out):
        return
    B = os.path.join(nd, "node_modules", "@opeepsfun", "open-peeps", "build")
    lines = []
    for d, var in [("head", "HEAD"), ("face", "FACE"), ("body/effigy", "BODY"), ("beard", "BEARD"), ("accessory", "ACC")]:
        lines.append(f"export const {var} = {{}};")
        for f in sorted(os.listdir(os.path.join(B, d))):
            if not f.endswith(".js") or f == "index.js":
                continue
            n = f[:-3]
            lines.append(f'import {var}_{n} from "@opeepsfun/open-peeps/build/{d}/{n}.js"; {var}.{n} = {var}_{n};')
    open(os.path.join(nd, "parts.js"), "w").write("\n".join(lines))
    src = open(os.path.join(B, "Effigy.js")).read()
    for part, var, key in [("head", "HEAD", "head"), ("face", "FACE", "face"), ("body/effigy", "BODY", "body"),
                           ("beard", "BEARD", "beard"), ("accessory", "ACC", "accessory")]:
        src = src.replace(f'require("./{part}/".concat({key}.type))', f"{{default: {var}[{key}.type]}}")
    assert "require(" not in src, "Effigy.js changed upstream; update setup.py"
    src = re.sub(r"viewBox: '[^']*'", "viewBox: '84 40 1140 1301'", src)
    src = re.sub(r"width: '[^']*', height: '[^']*'", "width: '1140px', height: '1301px'", src)
    src = src.replace("React.createElement(\"g\", { id: 'Body',", "_a.only === 'head' ? null : React.createElement(\"g\", { id: 'Body',")
    src = src.replace("createHead(body, React.createElement(", "_a.only === 'body' ? null : createHead(body, React.createElement(")
    src = 'import {HEAD,FACE,BODY,BEARD,ACC} from "./parts.js";\n' + src
    open(os.path.join(nd, "effigy.js"), "w").write(src)
    shutil.copy(os.path.join(HERE, "peeps_render.jsx"), os.path.join(nd, "peeps_render.jsx"))
    log("bundling peeps.cjs")
    subprocess.run([os.path.join(nd, "node_modules", ".bin", "esbuild"), "peeps_render.jsx", "--bundle",
                    "--platform=node", "--outfile=peeps.cjs", "--log-level=error"], cwd=nd, check=True)


# ================================================================ fonts
def fonts():
    fd = os.path.join(ASSETS, "fonts")
    os.makedirs(fd, exist_ok=True)
    for name, path in FONTS.items():
        dst = os.path.join(fd, name)
        if os.path.exists(dst):
            continue
        for tpl in SOURCES["fonts"]:
            url = _expand(tpl.replace("{name}", name).replace("{path}", path))
            if url and fetch(url, dst, min_bytes=10000):
                log("font", name); break
        else:
            log("WARNING: could not download font", name)


# ================================================================ voices
def repack_piper(onnx_path, json_path, outdir, lang="en", espeak_voice="en-us"):
    """Turn a raw Piper model (.onnx + .onnx.json) into a sherpa-onnx voice folder:
    metadata patched into model.onnx, tokens.txt from phoneme_id_map, espeak-ng-data from espeakng-loader."""
    try:
        import onnx, espeakng_loader  # noqa
    except Exception:
        pip_install("onnx", "espeakng-loader")
    import onnx, espeakng_loader
    os.makedirs(outdir, exist_ok=True)
    cfg = json.load(open(json_path))
    m = onnx.load(onnx_path)
    meta = {"model_type": "vits", "comment": "piper", "language": cfg.get("language", {}).get("name_english", lang),
            "voice": cfg.get("espeak", {}).get("voice", espeak_voice), "has_espeak": "1",
            "n_speakers": str(cfg.get("num_speakers", 1)), "sample_rate": str(cfg.get("audio", {}).get("sample_rate", 22050))}
    del m.metadata_props[:]
    for k, v in meta.items():
        kv = m.metadata_props.add(); kv.key, kv.value = k, v
    onnx.save(m, os.path.join(outdir, "model.onnx"))
    pim = {sym: ids[0] for sym, ids in cfg["phoneme_id_map"].items()}
    lines = [str(pid) if sym == " " else f"{sym} {pid}" for sym, pid in sorted(pim.items(), key=lambda kv: kv[1])]
    open(os.path.join(outdir, "tokens.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    src = os.path.join(os.path.dirname(espeakng_loader.__file__), "espeak-ng-data")
    shutil.rmtree(os.path.join(outdir, "espeak-ng-data"), ignore_errors=True)
    shutil.copytree(src, os.path.join(outdir, "espeak-ng-data"))


def smoke(name, lang):
    """Synthesize a short phrase with the installed voice. Returns seconds of audio (0 = broken)."""
    sys.path.insert(0, HERE)
    try:
        import tts
        engine = "supertonic" if name.startswith("supertonic") else "sherpa"
        text = "안녕하세요. 테스트입니다." if lang == "ko" else "Hello. This is a test."
        x, sec = tts.synth(text, lang, {"engine": engine, "model": name}, None)
        rms = float((x ** 2).mean() ** 0.5) if len(x) else 0.0
        return sec if (sec > 0.5 and rms > 0.01) else 0.0
    except Exception as ex:
        log(f"  smoke test error: {type(ex).__name__}: {str(ex)[:120]}")
        return 0.0


def install_voice(name, lang):
    spec = SOURCES["voices"][name]
    vd = os.path.join(ASSETS, "voices")
    target = os.path.join(vd, spec["dir"])
    os.makedirs(vd, exist_ok=True)
    if os.path.isdir(target) and smoke(name, lang):
        return True
    for src in spec["sources"]:
        shutil.rmtree(target, ignore_errors=True)
        with tempfile.TemporaryDirectory(dir=vd) as td:
            if src["type"] == "tarball":
                url = _expand(src["url"])
                if not url:
                    continue
                log(f"voice {name}: trying {url}")
                tb = os.path.join(td, "v.tar.bz2")
                sha = src.get("sha256") or mirror_sha256(url)
                if not sha:
                    log(f"  no sha256 for {url}; relying on the smoke test")
                if not fetch(url, tb, sha, min_bytes=1_000_000):
                    continue
                try:
                    safe_extract(tb, vd, spec["dir"])
                except Exception as ex:
                    log("  bad archive:", ex); continue
            elif src["type"] == "piper_raw":
                log(f"voice {name}: trying raw Piper model {src['onnx']}")
                o, j = os.path.join(td, "m.onnx"), os.path.join(td, "m.json")
                if not (fetch(src["onnx"], o, src.get("onnx_sha256"), 1_000_000) and fetch(src["json"], j, src.get("json_sha256"))):
                    continue
                repack_piper(o, j, target, src.get("lang", lang), src.get("espeak_voice", "en-us"))
        if all(os.path.exists(os.path.join(target, c)) for c in spec["check"]) and smoke(name, lang):
            log(f"voice {name}: installed and tested ✓")
            return True
        log(f"voice {name}: source failed its test, trying next")
    shutil.rmtree(target, ignore_errors=True)
    return False


def voices(langs, all_voices=False):
    ok = {}
    for lang in langs:
        ok[lang] = install_voice(PRIMARY_VOICE, lang)
        if all_voices or not ok[lang]:
            fb = FALLBACK_VOICE.get(lang)
            if fb:
                ok[lang] = install_voice(fb, lang) or ok[lang]
        if not ok[lang]:
            log(f"WARNING: no offline voice for '{lang}'. Rendering will use an online voice if reachable, "
                f"else silent drafts. Fix: set SKETCH_MIRROR to a mirror that has the voices (see --make-mirror).")
    return ok


# ================================================================ mirror export
def make_mirror(dst):
    """Export installed fonts + voices in the layout sources.json expects (big files split into .partNN)."""
    os.makedirs(os.path.join(dst, "fonts"), exist_ok=True)
    os.makedirs(os.path.join(dst, "voices"), exist_ok=True)
    for f in FONTS:
        p = os.path.join(ASSETS, "fonts", f)
        if os.path.exists(p):
            shutil.copy(p, os.path.join(dst, "fonts", f))
    sums = []
    for name, spec in SOURCES["voices"].items():
        d = os.path.join(ASSETS, "voices", spec["dir"])
        if not os.path.isdir(d):
            continue
        tb = os.path.join(dst, "voices", spec["dir"] + ".tar.bz2")
        log("packing", spec["dir"])
        with tarfile.open(tb, "w:bz2") as t:
            t.add(d, arcname=spec["dir"])
        sums.append(f"{_sha256(tb)}  voices/{os.path.basename(tb)}")
        if os.path.getsize(tb) > SPLIT:
            with open(tb, "rb") as f:
                k = 0
                for chunk in iter(lambda: f.read(SPLIT), b""):
                    open(f"{tb}.part{k:02d}", "wb").write(chunk); k += 1
            os.remove(tb)
    open(os.path.join(dst, "SHA256SUMS"), "w").write("\n".join(sums) + "\n")
    open(os.path.join(dst, "README.md"), "w").write(
        "# sketch-explainer asset mirror\n\nPush this folder to a GitHub repo (e.g. yourorg/sketch-explainer-assets), then:\n\n"
        "    export SKETCH_MIRROR=https://raw.githubusercontent.com/yourorg/sketch-explainer-assets/main\n"
        "    python3 setup.py\n\nOr copy the folder to an offline machine and set SKETCH_MIRROR=/path/to/folder.\n"
        "Files over 45 MB are split into .partNN pieces; setup.py joins them automatically.\n")
    log("mirror written to", dst)


# ================================================================ check
def check(langs):
    ok = True
    for tool in ("ffmpeg", "node", "npm"):
        if not shutil.which(tool):
            print("MISSING:", tool); ok = False
    if not shutil.which("curl"):
        print("note: curl not found; downloads use Python urllib only")
    for p in ["node/peeps.cjs"] + ["fonts/" + f for f in FONTS]:
        if not os.path.exists(os.path.join(ASSETS, p)):
            print("MISSING:", p); ok = False
    for lang in langs:
        found = []
        for name in [PRIMARY_VOICE, FALLBACK_VOICE.get(lang)]:
            if name and os.path.isdir(os.path.join(ASSETS, "voices", SOURCES["voices"][name]["dir"])):
                sec = smoke(name, lang)
                found.append(f"{name} {'✓ %.1fs test audio' % sec if sec else '✗ BROKEN'}")
        print(f"voice {lang}: " + (", ".join(found) if found else "none installed (online/silent only)"))
    try:
        import sherpa_onnx
        if sherpa_onnx.__version__.startswith("2."):
            print("PROBLEM: sherpa-onnx", sherpa_onnx.__version__, "-> run: pip install 'sherpa-onnx<2'"); ok = False
    except Exception:
        print("MISSING: sherpa-onnx"); ok = False
    for mod, pkg in (("pymupdf", "pymupdf"), ("pptx", "python-pptx")):
        try:
            __import__(mod)
        except Exception:
            print("MISSING:", pkg, "(needed by ingest.py)"); ok = False
    import ingest
    print("document converter:", ingest.soffice() or "none (convert decks to PDF first, or ingest.py rebuilds pptx slides approximately)")
    print("assets:", ASSETS, "->", "READY" if ok else "INCOMPLETE")
    return ok


def summary():
    if _bad_hosts:
        log("blocked/unreachable hosts this run:", ", ".join(sorted(_bad_hosts)))
    fails = [u for s, u in _report if s != "ok"]
    if fails:
        log(f"{len(fails)} download attempt(s) failed (normal when a fallback succeeded).")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", default="en,ko")
    ap.add_argument("--all-voices", action="store_true", help="also install the Piper/Mimic3 fallback voices")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--make-mirror", metavar="DIR")
    ap.add_argument("--no-pip", action="store_true",
                    help="never pip-install: fail on missing Python packages (image builds with pinned deps)")
    a = ap.parse_args()
    langs = [l.strip() for l in a.lang.split(",") if l.strip()]
    if a.check:
        sys.exit(0 if check(langs) else 1)
    if a.make_mirror:
        make_mirror(a.make_mirror); sys.exit(0)
    for tool in ("ffmpeg", "node", "npm"):
        if not shutil.which(tool):
            sys.exit(f"[setup] '{tool}' not found on PATH — install it first.")
    os.makedirs(ASSETS, exist_ok=True)
    if MIRROR:
        log("using mirror first:", MIRROR)
    if not py_deps(install=not a.no_pip):
        sys.exit(1)
    node_deps(); fonts(); voices(langs, a.all_voices)
    if "ko" in langs and not a.no_pip and not shutil.which("edge-tts"):
        try:
            pip_install("edge-tts")
        except Exception:
            pass
    summary()
    sys.exit(0 if check(langs) else 1)
