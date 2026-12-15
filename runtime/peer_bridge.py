"""Bridge between the scoped LAN peer inbox and DroidPilot private file store."""
import native_bridge as b,pathlib,sys,json
ROOT=pathlib.Path.home()/'AI-Workspace/Runtime/PeerBridge/inbox'
def path(name):
    p=ROOT/name
    if not name or name in ('.','..') or p.is_symlink() or p.resolve().parent!=ROOT.resolve():raise ValueError("Expected peer inbox filename")
    return p
def main():
    op,name,*args=sys.argv[1:]
    if op=='to-apk':r=b.push(path(name),args[0] if args else name)
    elif op=='from-apk':r=b.pull(name,path(args[0] if args else name))
    else:raise ValueError("to-apk PEER_NAME [APK_NAME] | from-apk APK_NAME [PEER_NAME]")
    print(json.dumps(r,ensure_ascii=False))
if __name__=='__main__':main()
