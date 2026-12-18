import subprocess,json,time,resource,re,os
from pathlib import Path
exe='source-b11600/build-poco/bin/llama-completion'
cases=[
("en_arithmetic","What is 7 plus 5? Answer only the number.","12"),
("vi_arithmetic","Ba cộng bốn bằng bao nhiêu? Chỉ trả lời bằng số.","7"),
("en_tool","Available tools: read_file (read an existing file), create_file (write a missing file), list_files (list directory). The target file is missing and its content is known. Choose the correct tool. Respond with only its exact tool name.","create_file"),
("vi_tool","Ba công cụ: observe (đọc trạng thái), execute (thực thi hành động), verify (xác nhận kết quả). Hành động đã thực thi xong nhưng chưa xác nhận. Chọn một tên công cụ, chỉ trả lời đúng tên.","verify"),
("en_sequence","A local agent must create a missing report. The directory exists. Write the correct order of tools from CREATE, VERIFY, OBSERVE, separated by commas, with no other text.","OBSERVE,CREATE,VERIFY"),
("vi_logic","Nếu A đã xong và B chưa xong, C chỉ được chạy sau khi cả A và B xong. C có được chạy ngay không? Chỉ trả lời CÓ hoặc KHÔNG.","KHÔNG"),
("json","Return only valid JSON for selecting the tool verify with one argument path equal to report.txt. Use object keys tool and path.",'{"tool":"verify","path":"report.txt"}'),
]
out=[]
for model in ['Qwen3-0.6B-Q8_0.gguf','Qwen3-1.7B-Q4_K_M.gguf']:
 for ident,p,expected in cases:
  prompt='<|im_start|>user\n'+p+'<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
  cmd=[exe,'-m','models/'+model,'-p',prompt,'-no-cnv','--offline','-t','8','-c','1024','-n','64','--temp','0','--no-display-prompt']
  t=time.monotonic();r=subprocess.run(cmd,capture_output=True,text=True,timeout=150);elapsed=time.monotonic()-t
  actual=r.stdout.replace('[end of text]','').strip()
  norm=lambda x:re.sub(r'\s+','',x).casefold()
  ok=norm(actual)==norm(expected)
  if ident=='json':
   try:ok=json.loads(actual)==json.loads(expected)
   except Exception:ok=False
  result=dict(model=model,case=ident,prompt=p,expected=expected,actual=actual,pass_exact=ok,wall_s=round(elapsed,3),exit=r.returncode,stderr=r.stderr)
  out.append(result);Path('quality-compare.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
  print(model,ident,ok,repr(actual),round(elapsed,3),flush=True)
