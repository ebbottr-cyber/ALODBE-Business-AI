HTML = """<!doctype html>
<html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ALODBE Business AI</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101722;color:#e5edf7;font:15px system-ui}header{padding:22px;border-bottom:1px solid #334155}main{max-width:1100px;margin:auto;padding:20px}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}article,form{background:#192435;border:1px solid #334155;border-radius:12px;padding:18px;margin-bottom:12px}small{color:#aabbd0}h1,h2,h3{margin:0 0 12px}h2{margin-top:24px}button,input,textarea,select{font:inherit;background:#101722;color:#e5edf7;border:1px solid #516580;border-radius:8px;padding:10px}button{background:#2a5d96;cursor:pointer}label{display:block;margin-bottom:7px}input,textarea,select{width:100%;margin-bottom:12px}pre{white-space:pre-wrap;overflow-wrap:anywhere;color:#b8cce4}p{overflow-wrap:anywhere}.muted{color:#aabbd0}.actions{display:flex;gap:8px;flex-wrap:wrap}button:disabled{opacity:.5;cursor:default}
</style></head><body><header><h1>ALODBE BUSINESS AI</h1><small>Agent Office · Yerel entegrasyon önizlemesi</small></header><main>
<form id="login"><label for="token">Yerel erişim anahtarı</label><input type="password" id="token" autocomplete="off" required><button>Bağlan</button><p id="status" role="status" class="muted"></p></form>
<div id="secure" hidden><h2>Sistem sağlığı</h2><section><article>Ölçülen RAM<p id="ram">Bilinmiyor</p></article><article>Model ön kontrolü<p id="gate">Bilinmiyor</p></article><article>Görev motoru<p id="worker">Bilinmiyor</p></article></section><small>8 GiB bütçe · Fiziksel sınır henüz uygulanmadı · Canlı pazaryeri erişimi kapalı</small>
<h2>Agent Office</h2><section id="agents"></section>
<h2>Yeni görev</h2><form id="task"><label for="role">Uzman</label><select id="role"></select><label for="question">Görev</label><textarea id="question" required maxlength="4000" rows="3"></textarea><label for="evidence">Araştırma kanıtları (isteğe bağlı)</label><textarea id="evidence" maxlength="16000" rows="3"></textarea><div class="actions"><button>Gönder</button><button type="button" id="refresh">Yenile</button><button type="button" id="logout">Çıkış</button></div><p id="taskStatus" role="status"></p></form>
<h2>Görev kayıtları</h2><div id="jobs"></div></div></main>
<script>
let token='',generation=0;
const el=id=>document.getElementById(id);
const names={director:'Director',commerce:'Commerce',finance:'Finance',social:'Social',growth:'Growth'};
const labels={QUEUED:'Bekliyor',RUNNING:'Çalışıyor',DONE:'Tamamlandı',FAILED:'Başarısız',REVIEW:'İnceleme gerekli',CANCELLED:'İptal edildi'};
function make(tag,text){const node=document.createElement(tag);node.textContent=text;return node;}
async function request(path,options={}){const r=await fetch('/api/'+path,{...options,headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'}});if(!r.ok)throw Error('İstek başarısız ('+r.status+')');return r.json()}
async function refresh(){
 const current=generation;
 const [data,ram]=await Promise.all([request('jobs'),request('resources')]);
 if(current!==generation)return;
 el('ram').textContent=ram.process_tree_rss===null?'Ölçülemedi':(ram.process_tree_rss/1073741824).toFixed(2)+' GiB';
 el('gate').textContent=ram.can_start_model_task?'Uygun':'Kapalı / yetersiz kaynak';
 el('worker').textContent={DISABLED:'Kapalı',STARTED:'Başlatıldı',STOPPED:'Durdu'}[data.worker]||data.worker;
 let agents=el('agents');agents.replaceChildren();for(const role of data.roles){const a=make('article','');a.append(make('h3',names[role]),make('p',data.jobs.some(j=>j.role===role&&j.state==='RUNNING')?'Görev yürütüyor':'Aktif görev görünmüyor'));agents.append(a)}
 if(!el('role').options.length)for(const role of data.roles){const o=make('option',names[role]);o.value=role;el('role').append(o)}
 let jobs=el('jobs');jobs.replaceChildren();if(!data.jobs.length)jobs.append(make('p','Henüz görev yok.'));
 for(const j of data.jobs){const a=make('article','');a.append(make('h3',names[j.role]+' · '+labels[j.state]),make('p',j.question));if(j.result){let text=j.result;try{const x=JSON.parse(text);if(x.report){text=x.report.summary+'\\n\\nEksikler: '+x.report.unknowns.join(', ')+'\\nÖnerilen ajanlar: '+x.report.proposed_next_roles.join(', ')+'\\nDoğrulanmış sonuç değil.'}}catch{}a.append(make('pre',text))}
 if(j.state==='REVIEW')a.append(make('p','Model işlemi belirsiz. Yeni görevler güvenlik için bekletiliyor; operatör incelemesi gerekli.'));if(j.state==='QUEUED'){const b=make('button','İptal et');b.onclick=async()=>{b.disabled=true;try{await request('jobs/'+encodeURIComponent(j.id),{method:'DELETE'});await refresh()}catch(e){el('taskStatus').textContent=e.message;b.disabled=false}};a.append(b)} jobs.append(a)}
}
el('login').onsubmit=async e=>{e.preventDefault();generation++;token=el('token').value;el('token').value='';try{await refresh();el('secure').hidden=false;el('login').hidden=true;el('status').textContent=''}catch(err){token='';el('status').textContent=err.message}};
el('task').onsubmit=async e=>{e.preventDefault();const b=e.submitter;b.disabled=true;try{await request('jobs',{method:'POST',body:JSON.stringify({role:el('role').value,question:el('question').value,evidence:el('evidence').value})});el('question').value='';el('evidence').value='';el('taskStatus').textContent='Görev kuyruğa alındı.';await refresh()}catch(err){el('taskStatus').textContent=err.message}finally{b.disabled=false}};
el('refresh').onclick=()=>refresh().catch(e=>el('taskStatus').textContent=e.message);
el('logout').onclick=()=>{generation++;token='';el('secure').hidden=true;el('login').hidden=false;el('jobs').replaceChildren();el('question').value='';el('evidence').value='';el('taskStatus').textContent=''};
setInterval(()=>{if(token&&!document.hidden)refresh().catch(e=>el('taskStatus').textContent=e.message)},5000);
</script></body></html>"""
