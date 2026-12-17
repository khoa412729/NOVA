#!/usr/bin/env python3
"""Prepare NOVA's native payload from a verified upstream build artifact."""
import argparse
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import tarfile
import tempfile
import zipfile

P = pathlib.Path
def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def prepare(archive, expected, base, out):
    if sha(archive) != expected:
        raise ValueError("Native artifact checksum mismatch")
    if base.resolve() == out.resolve():
        raise ValueError("Prepare the new native payload separately")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="nova-native-", dir=out.parent) as work:
        w = P(work)
        with zipfile.ZipFile(archive) as z, z.open("nova-arm64-upstream-candidate.tar.gz") as f:
            with tarfile.open(fileobj=f, mode="r|gz") as t:
                for m in t:
                    if m.isdir():
                        continue
                    rel = pathlib.PurePosixPath(m.name)
                    if not m.isfile() or rel.is_absolute() or ".." in rel.parts or not (
                        m.name.startswith("termux-packages/output/") or m.name.startswith("native-evidence/")
                    ):
                        raise ValueError("Unexpected archive member: " + m.name)
                    target = w / rel
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with t.extractfile(m) as src, target.open("wb") as dst:
                        shutil.copyfileobj(src, dst)
        evidence = w / "native-evidence"
        packages = w / "termux-packages"
        manifest = {}
        for line in (evidence / "package-sha256.txt").read_text().splitlines():
            digest, name = line.split(maxsplit=1)
            rel = P(name)
            if rel.is_absolute() or ".." in rel.parts:
                raise ValueError("Unexpected package path")
            file = packages / rel
            if sha(file) != digest:
                raise ValueError("Package checksum mismatch: " + name)
            manifest[file] = digest
        debs = set((packages / "output").glob("*.deb"))
        if not debs or debs != set(manifest):
            raise ValueError("Package manifest and archive do not match")
        prefix_root = w / "prefix"
        prefix_root.mkdir()
        for deb in sorted(debs):
            subprocess.run(["dpkg-deb", "-x", str(deb), str(prefix_root)], check=True)
        prefix = prefix_root / "data/data/com.termux/files/usr"
        staged = w / "payload"
        lib = staged / "libs/arm64-v8a"
        lib.mkdir(parents=True)
        aliases = {}
        platform = {"libc.so", "libm.so", "libdl.so", "liblog.so", "libandroid.so"}
        def collect(src, dest):
            shutil.copyfile(src, lib / dest)
            for needed in re.findall(r"\(NEEDED\).*?\[([^\]]+)\]", subprocess.check_output(
                ["readelf", "-d", str(src)], text=True
            )):
                if needed in platform or needed in aliases:
                    continue
                name = "libnova_" + re.sub(r"[^a-zA-Z0-9_]", "_", needed) + ".so"
                aliases[needed] = name
                collect(prefix / "lib" / needed, name)
        collect(prefix / "bin/node", "libnova_node.so")
        collect(prefix / "bin/rg", "libnova_rg.so")
        aliases["rg"] = "libnova_rg.so"
        assets = staged / "assets"
        (assets / "secondary-display").mkdir(parents=True)
        with zipfile.ZipFile(assets / "nova-runtime.zip", "w") as z:
            z.writestr("libraries.json", json.dumps(aliases))
        shutil.copyfile(base / "assets/secondary-display/scrcpy-server.jar",
                        assets / "secondary-display/scrcpy-server.jar")
        for name in ("clean", "js"):
            (staged / name).symlink_to((base / name).resolve(), target_is_directory=True)
        receipt = {
            "upstream_commit": (evidence / "upstream-commit.txt").read_text().strip(),
            "artifact_sha256": expected,
            "packages_verified": len(manifest),
            "native_files": {f.name: sha(f) for f in sorted(lib.iterdir())},
        }
        (staged / "native-provenance.json").write_text(json.dumps(receipt, indent=2) + "\n")
        if out.exists():
            # Reuse the candidate only when all native inputs match the verified archive.
            old_lib = out / "libs/arm64-v8a"
            if {f.name: sha(f) for f in old_lib.glob("*.so")} != receipt["native_files"]:
                raise ValueError("Existing candidate differs; use a new output directory")
            (out / "native-provenance.json").write_text(json.dumps(receipt, indent=2) + "\n")
        else:
            staged.rename(out)
        print(json.dumps(receipt, indent=2))

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=P)
    p.add_argument("base", type=P)
    p.add_argument("output", type=P)
    p.add_argument("--sha256", required=True)
    a = p.parse_args()
    prepare(a.archive, a.sha256, a.base, a.output)
