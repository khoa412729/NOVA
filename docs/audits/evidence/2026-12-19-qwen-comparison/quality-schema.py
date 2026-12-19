import subprocess,json,time,re
from pathlib import Path
schema={"type":"object","properties":{"tool":{"type":"string","enum":["observe","execute","verify","create_file"]},"path":{"type":"string"}},"required":["tool","path"],"additionalProperties":False}
cases=[
("en","Choose the correct tool for a missing file at report.txt. Options: observe (inspect), execute (perform an arbitrary action), verify (check an action), create_file (create a missing file). Return JSON with tool and path.","create_file"),
("vi","Tệp report.txt vừa được tạo thành công nhưng chưa kiểm tra. Công cụ: observe (quan sát), execute (thực thi), verify (xác minh), create_file (tạo tệp). Chọn công cụ tiếp theo, trả về JSON có tool và path.","verify")]
out=[]
for model in ['Qwen3-0.6B-Q8_0.gguf','Qwen3-1.7B-Q4_K_M.gguf']:
 for ident,p,expected in cases:
  prompt='<|im_start|>user\n'+p+'<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
  args=['source-b11600/build-poco/bin/llama-completion','-m','models/'+model,'-p',prompt,'-no-cnv','--offline','-t','8','-c','1024','-n','64','--temp','0','--no-display-prompt','--json-schema',json.dumps(schema)]
  t=time.monotonic();r=subprocess.run(args,capture_output=True,text=True,timeout=120);actual=r.stdout.replace('[end of text]','').strip();elapsed=time.monotonic()-t
  try:a=json.loads(actual);valid=set(a.keys())=={"tool","path"} and a["tool"] in schema["properties"]["tool"]["enum"] and isinstance(a["path"],str);ok=a=={"tool":expected,"path":"report.txt"}
  except Exception:valid=ok=False
  out.append(dict(model=model,case=ident,prompt=p,expected={"tool":expected,"path":"report.txt"},actual=actual,valid=valid,correct=ok,wall_s=elapsed,exit=r.returncode,stderr=r.stderr,schema=schema))
  Path('quality-schema.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
  print(model,ident,"valid",valid,"correct",ok,repr(actual),round(elapsed,2),flush=True)
