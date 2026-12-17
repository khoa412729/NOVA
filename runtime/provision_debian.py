"""Enroll POCO's public key through an already authenticated guest account."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
from universal_runtime import Session


def host_pin(known_hosts, port):
    rows = subprocess.check_output(
        ["ssh-keygen", "-F", f"[127.0.0.1]:{port}" if port != 22 else "127.0.0.1",
         "-f", str(known_hosts)], text=True).splitlines()
    keys = {r.split()[2] for r in rows if not r.startswith("#") and len(r.split()) >= 3
            and r.split()[1] == "ssh-ed25519"}
    if len(keys) != 1:
        raise ValueError("Expected one verified Ed25519 host key for the forwarded port")
    digest = hashlib.sha256(base64.b64decode(keys.pop(), validate=True)).digest()
    return "SHA256:" + base64.b64encode(digest).decode().rstrip("=")


def provision(user, port, known_hosts, identity):
    pin = host_pin(known_hosts, port)
    ssh = ["ssh", "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=yes",
           "-o", "HostKeyAlgorithms=ssh-ed25519", "-o", f"UserKnownHostsFile={known_hosts}",
           "-o", "GlobalKnownHostsFile=/dev/null", "-i", str(identity), "-p", str(port),
           "-l", user, "127.0.0.1"]
    if subprocess.check_output(ssh+["id -un"], text=True, timeout=20).strip() != user:
        raise RuntimeError("Unexpected Debian account")
    with Session() as s:
        def compute(action, **kw):
            result = s.call("capability", dict(op="computing", action=action, **kw))
            if result.get("error"):
                raise RuntimeError(result["error"])
            return result
        public = compute("identity")["public_key"]
        if not re.fullmatch(r"ssh-ed25519 [a-zA-Z0-9+/=]+ (?:poco|nova)-android", public):
            raise RuntimeError("Invalid client public key")
        # Only the public key crosses UIDs. Preserve existing keys and permissions.
        script = """set -eu
umask 077
mkdir -p "$HOME/.ssh"
file="$HOME/.ssh/authorized_keys"
IFS= read -r key
touch "$file"
# The comment may change with the agent name. Key options and identity must survive.
present() {
    awk -v public="${key% *}" '!/^[[:space:]]*#/ {
        for (i=1; i<NF; i++) if ($i " " $(i+1) == public) found=1
    } END { exit !found }' "$file"
}
if ! present; then printf '\\n%s\\n' "$key" >> "$file"; fi
present
"""
        subprocess.run(ssh+[script],input=public+"\n",text=True,timeout=20,check=True)
        configured = compute("configure",username=user,port=port,fingerprint=pin)
        assert configured["public_key"] == public
        reply = compute("probe")
        assert reply["exit_code"] == 0 and reply["stdout"].splitlines()[0] == user
        print(json.dumps({"key_enrolled":True,"pinned_ssh":True,"arch":reply["stdout"].splitlines()[1]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--user",required=True)
    parser.add_argument("--port",type=int,required=True)
    parser.add_argument("--known-hosts",type=Path,required=True)
    parser.add_argument("--identity",type=Path,required=True)
    args = parser.parse_args()
    provision(args.user,args.port,args.known_hosts,args.identity)
