"""Request-scoped offline text inference. Output is advisory, not an execution plan."""
import hashlib,json,pathlib,subprocess,tempfile,time,os,sys,re
MODEL_DIR=pathlib.Path.home()/'AI-Workspace/Models/LocalAI'
def discover():
    import shutil
    data={"entrypoint":"--local-ai JSON","role":"advisory_only","backend":"llama.cpp CPU",
          "executable_found":bool(shutil.which("llama-completion")),"model_present":False,
          "integrity":"checked_at_inference"}
    try:
        model=json.loads((MODEL_DIR/"model-source.json").read_text())["file"]
        data.update(model=pathlib.Path(model).name,model_present=(MODEL_DIR/model).is_file())
    except (OSError,KeyError,TypeError,ValueError):
        data["metadata_available"]=False
    return data

def generated_text(output):
    # llama-completion may print an EOS marker even when no token was produced.
    return re.sub(r"(?:\s*(?:\[end of text\]|\[eos\]|<\|(?:endoftext|im_end|eot_id)\|>|</s>))+\s*$","",output,flags=re.I).strip()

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
        if r.returncode:raise RuntimeError("Local inference failed")
    perf=re.search(r'(?m)^.*?I\s+eval time =\s*([0-9.]+) ms /\s*(\d+) runs.*?([0-9.]+) tokens per second',r.stderr)
    text=generated_text(r.stdout)
    return {'status':'PASS' if text else 'NO_OUTPUT','process_succeeded':True,'text_generated':bool(text),'outcome_verified':False,'backend':'llama.cpp_cpu','model':meta['file'],'text':text,'elapsed_ms':round((time.monotonic()-t)*1000),'generation_tps':float(perf.group(3)) if perf else None,'advisory_only':True}
def main():
    print(json.dumps(generate(**json.loads(sys.argv[1])),ensure_ascii=False))
if __name__=='__main__':main()
