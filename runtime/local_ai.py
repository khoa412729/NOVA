"""Request-scoped offline text inference. Output is advisory, not an execution plan."""
import hashlib,json,pathlib,subprocess,tempfile,time,os,sys,re
MODEL_DIR=pathlib.Path.home()/'AI-Workspace/Models/LocalAI'
def generate(prompt,tokens=64,threads=4,context=512,timeout=60):
    if not isinstance(prompt,str) or not prompt:raise ValueError("Prompt required")
    for n,v in [('tokens',tokens),('threads',threads),('context',context),('timeout',timeout)]:
        if type(v) is not int or v<=0:raise ValueError("Positive integer required: "+n)
    if tokens>=context:raise ValueError("Output token budget must fit context")
    meta=json.loads((MODEL_DIR/'model-source.json').read_text())
    model=MODEL_DIR/meta['file']
    h=hashlib.sha256()
    with model.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''):h.update(block)
    if h.hexdigest()!=meta['sha256']:raise RuntimeError("Model integrity mismatch")
    t=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='poco-local-ai-') as td:
        f=pathlib.Path(td)/'prompt.txt';f.write_text(prompt,encoding='utf-8')
        r=subprocess.run(['llama-completion','-m',str(model),'-t',str(threads),'-ngl','0','-c',str(context),'-n',str(tokens),'--temp','0','--no-conversation','--simple-io','--no-display-prompt','-f',str(f)],stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=timeout)
        if r.returncode or not r.stdout.strip():raise RuntimeError("Local inference failed")
    perf=re.search(r'(?m)^.*?I\s+eval time =\s*([0-9.]+) ms /\s*(\d+) runs.*?([0-9.]+) tokens per second',r.stderr)
    return {'status':'PASS','backend':'llama.cpp_cpu','model':meta['file'],'text':r.stdout.strip(),'elapsed_ms':round((time.monotonic()-t)*1000),'generation_tps':float(perf.group(3)) if perf else None,'advisory_only':True}
def main():
    print(json.dumps(generate(**json.loads(sys.argv[1])),ensure_ascii=False))
if __name__=='__main__':main()
