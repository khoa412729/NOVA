"""POCO acceptance on a secondary display. No physical input or messaging."""
from pathlib import Path
import base64, hashlib, os, subprocess, sys, time, uuid
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import virtual_backend as vb
from universal_runtime import Session
import native_vision
PKG="com.mobilemcp.pro"

def test_ui(serial,embedded=False):
    factory=vb.VirtualSession
    if embedded:
        from local_virtual_backend import LocalVirtualSession
        factory=LocalVirtualSession
    with Session() as session:
        call=session.call
        host=call("ui-current")["package"]
        assert host!=PKG
        with factory(serial,PKG) as z:
            print("display",z.did,"embedded",embedded,flush=True)
            params={"display_id":z.did,"package":PKG}
            def wait(predicate,timeout=7):
                end=time.monotonic()+timeout
                previous=None;since=None
                while time.monotonic()<end:
                    try:
                        frame=call("observe",{**params,"include_text":True})
                        assert frame["geometry"]["display_id"]==z.did
                        left,top,right,bottom=frame["geometry"]["window_bounds"]
                        visible=[n for n in frame["nodes"] if left<=n["bounds"][0]<right and top<=n["bounds"][1]<bottom]
                        geometry=[(n["view_id"],n["bounds"]) for n in visible]
                        if predicate(visible):
                            if previous!=geometry or since is None:since=time.monotonic()
                            elif time.monotonic()-since>=.35:return frame
                            previous=geometry
                        else:previous=since=None
                    except RuntimeError as exc:
                        if "unavailable" not in str(exc).lower():raise
                    time.sleep(.1)
                raise AssertionError("Expected secondary screen not observed")
            def visible(label):
                return wait(lambda nodes:any(n["text"]==label for n in nodes))
            def tap(label):
                f=visible(label)
                return call("click",{**params,"text":label})
            home=visible("Workspace")
            assert call("ui-current")["package"]==host
            print("workspace visible",flush=True)
            if os.getenv("NOVA_SCREEN_DIR"):
                # Only the console overview and a lab screen containing test text.
                z.check()
                Path(os.environ["NOVA_SCREEN_DIR"],"home.png").write_bytes(vb.png(z.frame()[1]))
            for label,expected in [("Job history & receipts","Step receipts"),("Apps & updates","App sources"),
                                   ("Files & text recognition","Private file bridge"),("Device & tools","Embedded shell")]:
                tap(label)
                visible(expected)
                print(label,"visible",flush=True)
                tap("‹  Home")
                visible("Workspace")
            response=session.response("open-fixture",params)
            assert response["status"]=="DISPATCHED"
            visible("POCO TEST LAB")
            assert call("find",{**params,"text":"POCO_TEST_BUTTON"})["count"]==1
            job_id=uuid.uuid4().hex
            selector=lambda label:{**params,"label":label}
            steps=[{"action":"assert","post":selector("POCO_READY")},
                   {"action":"click","target":selector("POCO_TEST_BUTTON"),"effect":"navigate","post":selector("POCO_CLICK_OK")}]
            receipt=call("job-run",{"job_id":job_id,"steps":steps})
            assert receipt["state"]=="DONE" and all(row["post_observed"] for row in receipt["receipts"])
            assert call("job-status",{"job_id":job_id})["state"]=="DONE"
            assert job_id in {r["job_id"] for r in call("capability",{"op":"job_list"})["items"]}
            print("job verified",job_id,flush=True)
            f=visible("POCO_CLICK_OK")
            editor,=[n for n in f["nodes"] if n["editable"]]
            call("act",{**params,"action":"focus_input","node":editor["id"],"snapshot":f["snapshot"],"effect":"edit"})
            wait(lambda ns:any(n.get("focused") and n.get("editable") for n in ns))
            marker="Kiểm thử tiếng Việt"
            call("set-text",{**params,"text":marker})
            assert call("focus",params)["element"]["text"]==marker
            call("type-text",{**params,"text":" 123"})
            assert call("focus",params)["element"]["text"]==marker+" 123"
            print("unicode readback verified",flush=True)
            shot=call("screenshot",params)
            raw=base64.b64decode(shot["image"],validate=True)
            if os.getenv("NOVA_SCREEN_DIR"):
                Path(os.environ["NOVA_SCREEN_DIR"],"lab.jpg").write_bytes(raw)
            words=native_vision.ocr(raw,"eng+vie")["words"]
            text=" ".join(w["text"] for w in words)
            print("OCR",len(words),"words",text[:220],flush=True)
            assert "POCO" in text and "TEST" in text
            call("set-text",{**params,"text":""})
            wait(lambda ns:any(n.get("editable") and (n["showing_hint"] or not n["text"]) for n in ns))
            assert z.check().get(0)==host
        assert call("ui-current")["package"]==host
        print("foreground unchanged",flush=True)
if __name__=="__main__":
    test_ui(sys.argv[1],"--embedded" in sys.argv)
