"""Read-only local dashboard prototype."""
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from .api import app as api

app = FastAPI(title="ALODBE Business Panel")
app.mount("/api", api)

@app.get("/", response_class=HTMLResponse)
def home():
    return """<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ALODBE Business AI</title><style>
    *{box-sizing:border-box}body{margin:0;background:#101722;color:#e5edf7;font:15px system-ui}header{padding:24px;border-bottom:1px solid #334155}main{max-width:1100px;margin:auto;padding:20px}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}article{background:#192435;border:1px solid #334155;border-radius:12px;padding:18px}small{color:#aabbd0}h1,h2{margin:0 0 12px}button{background:#263a50;color:white;padding:10px;border:0;border-radius:8px}
    </style></head><body><header><h1>ALODBE BUSINESS AI</h1><small>Yönetim merkezi · Yerel önizleme</small></header><main><h2>Sistem sağlığı</h2><section><article>Backend<p id="health">Kontrol ediliyor</p></article><article>İşlem ağacı RAM<p id="ram">Bilinmiyor</p></article><article>RAM bütçesi<p>8 GiB</p><small>Fiziksel sınır henüz uygulanmadı</small></article></section><h2 style="margin-top:24px">Agent Office</h2><section id="agents"></section><h2 style="margin-top:24px">Departmanlar</h2><section id="modules"></section><p><button id="refresh">Durumu yenile</button></p></main><script>
    function cards(id,names,status){for(const name of names){const a=document.createElement('article');const h=document.createElement('h3');h.textContent=name;const p=document.createElement('small');p.textContent=status;a.append(h,p);document.getElementById(id).append(a)}}
    cards('agents',['Director','Commerce','Finance','Social','Growth'],'Canlı görev durumu bağlı değil');
    cards('modules',['Ürün avcısı','Pazaryeri analizi','Tedarikçiler','Kişisel finans','Ticari finans','Paper Commerce','Sosyal medya','Pazarlama','Otomasyon'],'Modül ekranı bekliyor');
    async function refresh(){try{const responses=await Promise.all([fetch('/api/health'),fetch('/api/resources')]);if(responses.some(r=>!r.ok))throw Error();const [h,r]=await Promise.all(responses.map(x=>x.json()));document.getElementById('health').textContent=h.status;document.getElementById('ram').textContent=(r.process_tree_rss/1073741824).toFixed(2)+' GiB'}catch(e){document.getElementById('health').textContent='Bağlantı hatası';document.getElementById('ram').textContent='Bilinmiyor'}}
    document.getElementById('refresh').onclick=refresh;refresh();
    </script></body></html>"""
