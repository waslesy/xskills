const offlineWorker = new Worker(URL.createObjectURL(new Blob([OFFLINE_WORKER], {type:'text/javascript'})));
let offlineSequence=0;
const offlinePending=new Map();
offlineWorker.onmessage=({data})=>{
 if(data.progress){if(data.id!==offlineSequence)return;document.querySelector('#status').textContent=data.progress;return;}
 const request=offlinePending.get(data.id);if(!request)return;
 offlinePending.delete(data.id);data.error?request.reject(new Error(data.error)):request.resolve(data.results);
};
offlineWorker.onerror=event=>{
 for(const r of offlinePending.values())r.reject(new Error(event.message||'离线引擎启动失败'));
 offlinePending.clear();document.querySelector('#status').textContent='离线引擎启动失败，请使用新版 Chrome 或 Edge';
};
offlineWorker.postMessage({init:OFFLINE_BUNDLE});
delete OFFLINE_BUNDLE.assets;
delete OFFLINE_BUNDLE.wasm;
async function offlineRequest(url,options){
 if(url==='/api/registry')return {ok:true,json:async()=>OFFLINE_BUNDLE.registry};
 const id=++offlineSequence;
 const results=await new Promise((resolve,reject)=>{offlinePending.set(id,{resolve,reject});offlineWorker.postMessage({id,text:JSON.parse(options.body).text});});
 const models=OFFLINE_BUNDLE.registry.models.filter(m=>OFFLINE_BUNDLE.registry.featured_model_ids.includes(m.id));
 const expanded=results.map(item=>{
  const model=models.find(m=>m.tokenizer_id===item.tokenizer_id);
  const spec=OFFLINE_BUNDLE.registry.tokenizers.find(s=>s.id===item.tokenizer_id);
  return {model_id:model.id,model_name:model.name,family:model.family,tokenizer_id:spec.id,tokenizer_name:spec.name,logo:model.logo,
   token_count:item.token_count??null,status:item.status,error:item.error??null,
   ...Object.fromEntries(['implementation_source','applicable_models','algorithm','count_type','accuracy_note','body_count_note','version','asset_revision','dependency_versions'].map(key=>[key,spec[key]]))};
 });
 return {ok:true,json:async()=>({text_length:Array.from(JSON.parse(options.body).text).length,results:expanded})};
}
