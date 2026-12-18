"""Regression checks for the application-independent harvested techniques."""
import sys, tempfile, hashlib, threading, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import adaptive_runtime as ad, execution_engine as ex, autonomous_runtime as ar
from local_vision import crop_rgb
from native_vision import label_key
class HarvestTests(unittest.TestCase):
    def test_resume_requires_exact_offset_and_state(self):
        import native_bridge as bridge
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"upload.bin"
            src.write_bytes(b"test")
            for state,offset in [("READY",True),("READY",-1),("READY",5),("DONE",0),("INVALID",0)]:
                def malformed(command,params):
                    self.assertEqual(params["op"],"file_begin")
                    return dict(state=state,offset=offset)
                with self.assertRaisesRegex(RuntimeError,"transfer state"):
                    bridge._push(malformed,src)
            info=dict(name=src.name,size=4,sha256=bridge.sha256(src))
            def finished(command,params):
                if params["op"]=="file_begin":return dict(state="DONE",offset=4)
                self.assertEqual(params["op"],"file_info")
                return info
            self.assertEqual(bridge._push(finished,src)["resumed_from"],4)
    def test_shared_matcher_handles_shift_and_large_region(self):
        import local_vision as lv, random
        from unittest.mock import patch
        import native_vision
        w,h=360,224
        src=random.Random(913).randbytes(w*h*3)
        frame=w,h,src
        shifted=w,h,b"".join(bytes(60)+src[y*w*3:(y+1)*w*3-60] for y in range(h))
        with patch.object(lv,"decode",side_effect=[frame,shifted,frame,(w,h,bytes(len(src)))]):
            roi=(0,0,320/w,1)
            result=native_vision.match(b"reference",b"changed",roi,w,h)
            self.assertEqual(result["bounds"],[20,0,340,h])
            self.assertEqual(native_vision.match(b"reference",b"blank",roi,w,h)["match_status"],"NOT_FOUND")
    def test_graph_receipts_are_bound_to_the_current_definition(self):
        import graph_learning as learn, graph_runner as routes, unified_runtime as ur, json
        graph=routes.settings_graph()
        changed=dict(graph,version=graph["version"]+1)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            dest=root/"route-evidence.json"
            result={"status":"PASS","transitions":["home->about"]}
            learn.record_transitions(dest,changed,"past",result)
            self.assertEqual(ur.knowledge_metadata(root,False)["evidence"],"unbound_or_prior_graph")
            for _ in range(2):learn.record_transitions(dest,graph,"actual",result)
            meta=ur.knowledge_metadata(root,False)
            self.assertEqual((meta["verified_runs"],meta["observed_edges"]),(1,1))
            self.assertEqual(json.loads(dest.read_text())["previous"][0]["runs"],["past"])
    def test_picker_preserves_file_id_and_checks_ambiguity(self):
        from workflows import document_picker as pick
        row=dict(text="a-b",bounds=[0,150,300,180],clickable=True)
        frame=dict(geometry=dict(window_bounds_verified=True,display_size=[300,200]),
                   snapshot="current",nodes=[row,dict(row,text="ab",bounds=[20,100,240,130])])
        self.assertEqual(pick.locate_entry(None,"a-b",frame=frame),(.5,.825))
        frame["nodes"].append(dict(row,bounds=[20,30,90,110]))
        self.assertIsNone(pick.locate_entry(None,"a-b",frame=frame))
        self.assertIsNone(pick.locate_entry(None,"a-b",frame=dict(frame,truncated=True)))
    def test_crop(self):
        self.assertEqual(crop_rgb((2,2,bytes(range(12))),(0,0,.5,1)),(1,2,bytes([0,1,2,6,7,8])))
    def test_names(self):
        self.assertEqual(label_key("Chọn tất cả"),"chontatca")
    def test_order(self):
        x=ad.OrderedPageSearch("m")
        self.assertEqual(x.next(["x","y","z"])["direction"],-1)
        self.assertEqual(x.next(["a","b","c"])["direction"],1)
        self.assertTrue(x.next(["l","n","p"])["small_step"])
    def test_repeat(self):
        x=ad.OrderedPageSearch("z")
        for _ in range(3):r=x.next(["a","b","c"])
        self.assertEqual(r["direction"],-1)
    def test_transition(self):
        ticks=[0];actions=[];frames=iter(["source","source","destination"])
        x=ad.wait_transition(lambda:next(frames),lambda f:f=="destination",timeout=20,source=lambda f:f=="source",retry=lambda f:actions.append(f),retry_after=1,sleep=lambda _:ticks.__setitem__(0,ticks[0]+1),clock=lambda:ticks[0])
        self.assertEqual(x,"destination");self.assertEqual(actions,["source"])
    def test_destination_first(self):
        self.assertEqual(ad.wait_transition(lambda:"done",lambda f:f=="done",timeout=2,retry=lambda f:self.fail("unexpected retry")),"done")
    def test_inventory(self):
        a=[{"name":"a","size":1}]
        self.assertTrue(ex.reconcile_inventory(a,a)["match"])
        self.assertFalse(ex.reconcile_inventory(a,a+a)["match"])
        self.assertEqual(ex.reconcile_inventory(a,[])["missing"],[("a",1)])
    def test_stage(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);src=p/"src";src.mkdir();(src/"a").write_bytes(b"test")
            files=[{"name":"a","size":4,"sha256":hashlib.sha256(b"test").hexdigest()}]
            self.assertTrue(ex.stage_verified_files(src,p/"dst",files)["match"])
            self.assertEqual((p/"dst"/"a").read_bytes(),b"test")
    def test_parallel(self):
        ready=threading.Event();received=[]
        def produce(i):
            if i==2:
                if not ready.wait(3):raise AssertionError("no overlap")
                raise RuntimeError("item failure")
            return i*10
        def consume(i,data):
            received.append((i,data));ready.set()
        r=ar.run_independent_pipeline([1,2,3],produce,consume)
        self.assertEqual(received,[(1,10),(3,30)])
        self.assertTrue(any(x.get("item")==2 and x.get("error")=="item failure" for x in r))
if __name__=="__main__":unittest.main()
