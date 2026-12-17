"use strict";
const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
const result=data=>({status:"COMPLETED",data});
const one=(nodes,what)=>{
 if(nodes.length!==1)throw Error(what+" absent or ambiguous");
 return nodes[0];
};
function element(n){
 const [left,top,right,bottom]=n.bounds;
 return {...n,className:n.class,viewId:n.view_id,contentDescription:n.description,bounds:{left,top,right,bottom}};
}
function matches(n,p){
 const fields={className:"class",viewId:"view_id",contentDescription:"description",text:"text",
   hint:"hint",description:"description",view_id:"view_id",node:"id",clickable:"clickable",editable:"editable"};
 const keys=Object.keys(fields).filter(k=>p[k]!=null);
 return keys.length>0 && keys.every(k=>n[fields[k]]===p[k]);
}
function selfName(){
 const file=path.join(__dirname,"messenger.local.json");
 const name=process.env.POCO_SELF_NAME || process.env.NOVA_SELF_NAME || (fs.existsSync(file)&&JSON.parse(fs.readFileSync(file,"utf8")).name);
 if(typeof name!=="string"||!name.trim())throw Error("Configure the Messenger self display name");
 return name.trim();
}
async function legacy(action,p,send,deadline){
 const messenger=action.endsWith("-self")||action==="draft-test";
 const target={package:messenger?"com.facebook.orca":p.package,display_id:p.display_id};
 const observe=async()=>{
  let f;
  try{f=(await send("ui_observe",{...target,include_text:true,observation_budget:p.observation_budget})).data;}
  catch(e){
   if(target.display_id!=null||!target.package||e.message!=="No isolated display session")throw e;
   const launch=(await send("ui_open",{package:target.package})).data;
   target.display_id=launch.display_id;
   f=(await send("ui_observe",{...target,include_text:true,observation_budget:p.observation_budget})).data;
  }
  if(target.display_id==null && f.geometry?.display_id!=null)target.display_id=f.geometry.display_id;
  if(!f.snapshot||!f.package||(target.package&&target.package!==f.package))throw Error("Window changed");
  target.package=f.package;
  while(f.has_more){
   const offset=f.next_offset;
   const page=(await send("ui_observe",{...target,page_snapshot:f.snapshot,page_offset:offset})).data;
   if(page.package!==f.package||page.snapshot!==f.snapshot||page.page_offset!==f.nodes.length||!page.nodes.length)throw Error("Observation page changed");
   f.nodes.push(...page.nodes);
   f.has_more=page.has_more;f.next_offset=page.next_offset;
  }
  if(f.truncated||f.sensitive_fields_omitted)throw Error("Incomplete or sensitive observation");
  return f;
 };
 const act=(frame,node,kind,effect,extra={})=>send("ui_act",{...extra,...target,snapshot:frame.snapshot,node:node?.id,action:kind,effect});
 const until=async(test,end=deadline)=>{
  do{
   const f=await observe();
   if(test(f))return f;
   await sleep(Math.min(100,Math.max(0,end-Date.now())));
  }while(Date.now()<end);
 };
 if(messenger){
  const name=selfName();
  const rows=f=>f.nodes.filter(n=>n.enabled&&n.clickable&&n.description?.startsWith(name+",")&&n.description.includes("Mở cuộc trò chuyện"));
  const editors=f=>f.nodes.filter(n=>n.editable&&n.enabled&&n.class==="android.widget.EditText");
  const header=f=>f.nodes.filter(n=>n.description===name+", Chi tiết chuỗi bài").length===1;
  const value=n=>n.showing_hint?"":n.text;
  const probe=f=>{
   const e=editors(f);
   return {unique_self_row:rows(f).length===1,candidate_header:header(f),composer_candidates:e.length,
    composer_focused:e.length===1&&e[0].focused,empty_composer:e.length===1&&value(e[0])==="",sent:false};
  };
  let f=await observe();
  if(action==="probe-self")return result(probe(f));
  await act(f,one(rows(f),"Self row"),"click","navigate");
  const inChat=f=>header(f)&&!rows(f).length&&editors(f).length===1;
  f=await until(inChat);
  if(!f)throw Error("Conversation not verified");
  const prepared={...probe(f),row_clicked:true};
  if(action==="prepare-self")return result(prepared);
  if(action==="read-self"){
   const prefix=name+", ",suffix=", nhấn đúp để xem ngày giờ gửi/nhận";
   return result({visible_only:true,visible_messages:f.nodes.filter(n=>!n.editable&&n.description?.startsWith(prefix)&&n.description.endsWith(suffix))
    .map(n=>n.description.slice(prefix.length,-suffix.length))});
  }
  const window=f.window;
  const same=f=>f.window===window&&inChat(f);
  if(!probe(f).composer_focused) {
   await act(f,editors(f)[0],"focus_input","edit");
   f=await until(x=>same(x)&&probe(x).composer_focused);
  }
  if(!f)throw Error("Composer focus not verified; no message sent");
  if(action==="focus-self")return result({focused:true,empty:probe(f).empty_composer,sent:false});
  if(!probe(f).empty_composer)throw Error("Existing draft; no overwrite");
  const marker="POCO-"+crypto.randomUUID();
  try{
   await act(f,editors(f)[0],"set_text","edit",{text:marker});
   f=await observe();
   if(!same(f)||value(editors(f)[0])!==marker)throw Error();
   await act(f,editors(f)[0],"set_text","edit",{text:""});
   f=await observe();
   if(!same(f)||!probe(f).empty_composer)throw Error();
   return result({draft_verified:true,cleanup_verified:true,sent:false});
  }catch{throw Error("Cleanup not verified; no send")}
 }
 if(action==="wait"){
  const f=await until(x=>x.nodes.some(n=>matches(n,p)),Math.min(deadline,Date.now()+(p.timeout??p.timeout_ms??5000)));
  return result({found:!!f});
 }
 if(action==="screenshot" && p.snapshot)return send("ui_screenshot",p);
 const kinds={tap:"tap_xy","long-press":"long_xy",pinch:"pinch_xy",swipe:"swipe_xy",click:"click",
             "set-text":"set_text","type-text":"commit_input",scroll:"scroll_"+(p.direction??"forward")};
 const kind=kinds[action];
 const params={...p,x:p.x??p.startX??p.centerX,y:p.y??p.startY??p.centerY,end_x:p.end_x??p.endX,
  end_y:p.end_y??p.endY,start_radius:p.start_radius??p.startRadius,end_radius:p.end_radius??p.endRadius};
 const effect=p.effect??(action.endsWith("-text")?"edit":"navigate");
 if(action.endsWith("-text")&&typeof p.text!=="string")throw Error("Text required");
 // A caller-supplied snapshot must never be replaced with a new target.
 if(kind&&p.snapshot)return send("ui_act",{...params,action:kind,effect});
 let f=await observe();
 if(action==="tree")return result({...f,tree:{children:f.nodes.map(element)}});
 if(action==="screenshot")return send("ui_screenshot",{...target,snapshot:f.snapshot});
 if(action==="find"){
  const hits=f.nodes.filter(n=>matches(n,p));
  return result({count:hits.length,elements:hits.slice(0,p.maxResults??hits.length).map(element),snapshot:f.snapshot,package:f.package});
 }
 if(action==="focus")return result({element:element(one(f.nodes.filter(n=>n.focused),"Focus"))});
 let node;
 if(action==="click")node=one(f.nodes.filter(n=>matches(n,p)&&n.clickable&&n.enabled),"Clickable target");
 if(action==="scroll")node=one(f.nodes.filter(n=>n.scrollable&&(!p.node||n.id===p.node)),"Scroll target");
 if(action.endsWith("-text")){
  const focused=frame=>one(frame.nodes.filter(n=>n.editable&&n.focused&&n.enabled&&(!p.node||n.id===p.node)),"Focused editor");
  node=focused(f);
  const window=f.window;
  const editor=frame=>{
   const n=focused(frame);
   if(frame.window!==window||n.view_id!==node.view_id||n.class!==node.class||n.hint!==node.hint)throw Error("Editor changed");
   return n;
  };
  const initial=node;
  const settled=frame=>{
   const n=editor(frame);
   const b=frame.geometry?.window_bounds;
   if(!b||!n.bounds)return true;
   const [l,t,r,d]=n.bounds;
   return r>b[0]&&d>b[1]&&l<b[2]&&t<b[3];
  };
  if(!settled(f)){
   f=await until(settled);
   if(!f||editor(f).text!==initial.text)throw Error("Editor changed during transition");
   node=editor(f);
  }
  const old=node.showing_hint?"":node.text;
  let wanted=p.text;
  if(action==="type-text"){
   if(node.text_complete!==true||node.selection_start<0||node.selection_end<node.selection_start)throw Error("Selection unavailable");
   wanted=old.slice(0,node.selection_start)+p.text+old.slice(node.selection_end);
  }
  const response=await act(f,node,action==="type-text"&&target.display_id?"set_text":kind,effect,
       {...params,text:target.display_id?wanted:p.text});
  const observed=await until(frame=>{
   const n=editor(frame);
   return n.text_complete && (n.showing_hint?"":n.text)===wanted;
  },Math.min(deadline,Date.now()+Math.max(0,p.wait_ms??1500)));
  if(!observed)throw Error("Edit dispatched; readback uncertain");
  return result({...response.data,outcome_verified:true});
 }
 if(!kind)throw Error("Unsupported command");
 try{return await act(f,node,kind,effect,params)}
 catch(error){
  // As in Agent.act, only reacquire a semantic target rejected before dispatch.
  // A keyboard transition may change bounds while leaving the editor unchanged.
  if(!node||!["Window geometry changed","Node changed","Node no longer exists","Target observation changed"].includes(error.message))throw error;
  const fields=["view_id","class","text","description","hint","editable","enabled","focused","clickable","selection_start","selection_end"];
  const identical=n=>fields.every(key=>node[key]===n[key]);
  if(f.nodes.filter(identical).length!==1)throw error;
  const next=await observe();
  const candidates=next.nodes.filter(identical);
  if(next.window!==f.window||candidates.length!==1)throw error;
  return act(next,candidates[0],kind,effect,params);
 }
}
module.exports={legacy};
