#!/usr/bin/env python3
"""Build a private ARM64 APK payload from a Bionic Node and two clean npm trees."""
import hashlib, json, os, pathlib, re, shutil, subprocess, sys, zipfile

Path = pathlib.Path
here = Path(__file__).resolve().parent
runtime = here.parent / "runtime"
native = os.environ.get("POCO_NATIVE_PAYLOAD") or os.environ.get("NOVA_NATIVE_PAYLOAD")
prefix = Path(os.environ["PREFIX"]) if not native else None
out = Path(sys.argv[1]).resolve()
abi = "arm64-v8a"
lib, assets = out / "libs" / abi, out / "assets"
lib.mkdir(parents=True, exist_ok=True)
assets.mkdir(parents=True, exist_ok=True)
if native:
    source = Path(native).resolve()
    if source == out:
        raise ValueError("Use a separate output for payload regeneration")
    source_lib = source / "libs" / abi
    with zipfile.ZipFile(source / "assets" / "nova-runtime.zip") as previous:
        aliases = json.loads(previous.read("libraries.json"))
    for old in lib.glob("libnova_*.so"):
        old.unlink()
    for name in {"libnova_node.so", *aliases.values()}:
        artifact = source_lib / name
        shutil.copyfile(artifact, lib / name)
    meta = "android arm64 (existing native payload)"
    if not (os.environ.get("POCO_SCRCPY_SERVER") or os.environ.get("NOVA_SCRCPY_SERVER")):
        os.environ["NOVA_SCRCPY_SERVER"] = str(source / "assets" / "secondary-display" / "scrcpy-server.jar")
else:
    for old in lib.glob("libnova_*.so"):
        old.unlink()
    aliases = {}
    def collect(file, dest):
        info = subprocess.check_output(["readelf", "-d", file], text=True)
        shutil.copyfile(file, lib / dest)
        for name in re.findall(r"\(NEEDED\).*?\[([^\]]+)\]", info):
            if name in aliases or name in ("libc.so","libm.so","libdl.so","liblog.so","libandroid.so"):
                continue
            artifact = "libnova_" + re.sub(r"[^a-zA-Z0-9_]", "_", name) + ".so"
            aliases[name] = artifact
            collect(prefix / "lib" / name, artifact)

    node = prefix / "bin/node"
    meta = subprocess.check_output([node,"-p","[process.platform,process.arch,process.versions.node].join(' ')"],text=True).strip()
    if not meta.startswith("android arm64 ") or tuple(map(int,meta.split()[-1].split("."))) < (24,5,0):
        raise SystemExit("Use an Android ARM64 build of Node >=24.5")
    collect(node, "libnova_node.so")
    rg = Path(os.environ.get("POCO_RIPGREP") or os.environ.get("NOVA_RIPGREP",prefix/"bin/rg"))
    if rg.is_file():
        collect(rg,"libnova_rg.so")
        aliases["rg"] = "libnova_rg.so"
    elif "POCO_RIPGREP" in os.environ or "NOVA_RIPGREP" in os.environ:
        raise FileNotFoundError(rg)
    else:
        print("No ripgrep supplied. RDC content search will be unavailable.",file=sys.stderr)
# Only clean install directories with public lockfile entries. Never package a user home.
targets = [(out/"clean", ""), (out/"js","compute/")]
for root, folder in targets:
    root.mkdir(exist_ok=True)
    changed = False
    for name in ("package.json","package-lock.json"):
        expected = here / root.name / name
        installed = root / name
        if not installed.exists() or installed.read_bytes() != expected.read_bytes():
            shutil.copyfile(expected,installed)
            changed = True
    lock = json.loads((root/"package-lock.json").read_text())
    for key, entry in lock["packages"].items():
        if key and (not entry.get("integrity") or not entry.get("resolved","").startswith("https://registry.npmjs.org/")):
            raise ValueError("Expected public npm integrity metadata for " + key)
    # An interrupted npm ci may leave a directory and a matching lockfile.
    # Rebuild that tree if any required locked package is absent.
    required = [key for key, entry in lock["packages"].items()
                if key and not entry.get("optional")]
    def missing_packages():
        return [key for key in required if not (root/key/"package.json").is_file()]
    if changed or missing_packages() or not (root/"node_modules").exists():
        subprocess.run(["npm","ci","--ignore-scripts","--no-fund","--no-audit"],cwd=root,check=True)
    missing = missing_packages()
    if missing:
        raise RuntimeError("Incomplete npm installation: " + ", ".join(missing[:10]))
    print(root.name, "required npm packages", len(required), "verified")
# This archive is used by the Android/Bionic Node process. The Debian guest
# has its own runtime and is reached via SSH. Keep Sharp WASM and native rg.
linux_only_packages = {
    ("@img", "sharp-libvips-linux-arm64"),
    ("@img", "sharp-libvips-linuxmusl-arm64"),
    ("@img", "sharp-linux-arm64"),
    ("@img", "sharp-linuxmusl-arm64"),
    ("@vscode", "ripgrep-linux-arm64"),
}
# Source maps are useful for debugging but not required by ordinary execution.
# Keep them by default; a lean APK can omit them without altering the npm tree.
omit_source_maps = os.environ.get("POCO_OMIT_SOURCE_MAPS",os.environ.get("NOVA_OMIT_SOURCE_MAPS")) == "1"
with zipfile.ZipFile(assets/"nova-runtime.zip","w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    z.writestr("libraries.json",json.dumps(aliases))
    for root,folder in targets:
        for path in sorted((root/"node_modules").rglob("*")):
            if path.is_symlink() or not path.is_file() or ".bin" in path.parts:
                continue
            if path.name in (".npmrc",".env","device.json","droidpilot.token"):
                raise ValueError("Unexpected credential file in npm tree")
            relative = path.relative_to(root)
            if relative.parts[1:3] in linux_only_packages:
                continue
            if omit_source_maps and path.suffix == ".map":
                continue
            z.write(path,folder+relative.as_posix())
    for path in here.glob("*.cjs"):
        if path.name == "compute.cjs": continue
        z.write(path,path.name)
    for name in ["droidpilot.cjs","droidpilot-terminal.cjs","commands.json","legacy.cjs"]:
        z.write(runtime/name,name)
    z.write(here/"compute.cjs","compute/compute.cjs")
with (assets/"nova-runtime.zip").open("rb") as f:
    digest=hashlib.file_digest(f,"sha256").hexdigest()
(assets/"nova-runtime.sha256").write_text(digest)
# The same audited secondary-display server used by the existing POCO virtual backend.
# It is a build input, never read from Termux at runtime.
display_dir = assets / "secondary-display"
display_dir.mkdir(exist_ok=True)
display = display_dir / "scrcpy-server.jar"
server = (os.environ.get("POCO_SCRCPY_SERVER") or os.environ.get("NOVA_SCRCPY_SERVER"))
source = Path(server) if server else (runtime/"scrcpy-focus-server" if (runtime/"scrcpy-focus-server").is_file() else display)
if source.is_file():
    expected = "1573ae4addb8c6f9a37e5edcdabf1498edfca8b1fd1cd49a849b490ba1fa21ec"
    with source.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest() != expected:
            raise ValueError("Secondary display build input differs from the audited server")
    if source.resolve()!=display.resolve(): shutil.copyfile(source,display)
    print("Secondary display server",expected)
else:
    raise FileNotFoundError("Supply the audited secondary display server with NOVA_SCRCPY_SERVER")
print(meta, "libraries",len(aliases),"archive",digest)
