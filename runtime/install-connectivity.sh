#!/data/data/com.termux/files/usr/bin/bash
# Install over an existing paired Desktop Commander Remote and NOVA runtime.
set -eu
umask 077
runtime=${NOVA_RUNTIME:-"$HOME/AI-Workspace/Runtime/POCO-Agent"}
launcher=${NOVA_RDC_HOME:-"$HOME/poco-workspace/desktop-commander-runtime"}
panel="$HOME/AI-Workspace/Environments/rdc-launcher"
boot="$HOME/.termux/boot/desktop-commander.sh"
script="$(cd "$(dirname "$0")" && pwd)/nova_connect.py"
export NOVA_RDC_HOME="$launcher"
test -f "$runtime/droidpilot.cjs" && test -f "$runtime/droidpilot.token" || { echo 'NOVA runtime unavailable'; exit 1; }
python "$script" --check
mkdir -p "$(dirname "$boot")" "$HOME/bin" "$panel"
backup="$(mktemp -d "$launcher/before-connectivity-XXXXXXXX")"
save() {
    if [ -f "$1" ]; then cp -p "$1" "$backup/$(basename "$1")"; fi
}
for file in "$boot" "$launcher/launch.py" "$panel/start-poco-rdc.sh" "$panel/poco-status.py" "$runtime/nova_connect.py" "$HOME/bin/nova-connect"; do
    save "$file"
done
if ! [ "$script" -ef "$runtime/nova_connect.py" ]; then
    install -m700 "$script" "$runtime/nova_connect.py.new"
    mv "$runtime/nova_connect.py.new" "$runtime/nova_connect.py"
fi
# Record paths with Python quoting. The boot add-on may not inherit the login shell environment.
python - "$runtime" "$launcher" "$panel" <<'PY'
import sys,os
from pathlib import Path
runtime,launcher,panel=map(Path,sys.argv[1:])
header=f"""#!{sys.executable}
import os, sys
os.environ["NOVA_RDC_HOME"] = {str(launcher)!r}
sys.path.insert(0, {str(runtime)!r})
import nova_connect as nova
"""
def write(path,body):
    tmp=path.with_suffix(".new")
    tmp.write_text(header+body)
    tmp.chmod(0o700)
    tmp.replace(path)
write(launcher/"launch.py", """if __name__ == "__main__":
    if len(sys.argv) == 1:
        sys.argv.append("supervise")
    sys.exit(nova.main())
""")
write(panel/"poco-status.py", """status = nova.status
def rdc_running():
    return bool(nova.agents())
if __name__ == "__main__":
    if len(sys.argv) == 1:
        sys.argv.append("panel")
    sys.exit(nova.main())
""")
write(Path.home()/"bin/nova-connect", "sys.exit(nova.main())\n")
PY
printf '#!%s/bin/bash\nexport HOME=%q PREFIX=%q\nexport PATH="$PREFIX/bin:$PATH"\nexec "$PREFIX/bin/python" %q supervise\n' \
    "$PREFIX" "$HOME" "$PREFIX" "$launcher/launch.py" > "$boot.new"
chmod 700 "$boot.new"
mv "$boot.new" "$boot"
printf '#!%s/bin/bash\nexec "$HOME/bin/nova-connect" start\n' "$PREFIX" > "$panel/start-poco-rdc.sh"
chmod 700 "$panel/start-poco-rdc.sh"
echo "Previous entrypoints saved in $backup"
