import time,json,traceback
from pathlib import Path
from litert_lm import Engine,Backend,ThinkingConfig
model=Path("Qwen3-0.6B_dynamic_wi4b32_afp32.litertlm").resolve()
prompts=["Return exactly the number 42, with no extra text. /no_think","Trả lời bằng một từ: thủ đô Việt Nam là gì? /no_think","Write three short sentences about the benefits of exercise. /no_think"]
for b in [Backend.CPU(thread_count=4)]:
 try:
  t=time.monotonic()
  with Engine(str(model),backend=b,max_num_tokens=1024,enable_benchmark=True,cache_dir=str(Path("linux-cache").resolve())) as e:
   print("ENGINE",b,"INIT_MS",(time.monotonic()-t)*1000,flush=True)
   for p in prompts:
    with e.create_conversation(max_output_tokens=80,thinking_config=ThinkingConfig(enable_thinking=False)) as c:
     t=time.monotonic();response=c.send_message(p)
     print(json.dumps({"backend":str(b),"prompt":p,"response":response,"ms":(time.monotonic()-t)*1000,"benchmark":str(c.get_benchmark_info())},ensure_ascii=False,default=str),flush=True)
 except BaseException as x:
  print("ERROR",repr(x),flush=True);traceback.print_exc()
print("DONE",flush=True)

