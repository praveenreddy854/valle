"""Portal page: live annotated camera + stored room map graph."""

WORLD_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Valle World View</title>
<style>
:root{--bg:#f7f7f5;--fg:#1d1d1b;--muted:#6b6b66;--card:#fff;--line:#e2e2dc;--accent:#2563eb;--node:#dbe6ff;--seen:#0e7490}
@media (prefers-color-scheme:dark){:root{--bg:#161615;--fg:#ececea;--muted:#9a9a94;--card:#20201e;--line:#33332f;--accent:#7aa2ff;--node:#26324d;--seen:#67e8f9}}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.45 system-ui,sans-serif}
main{max-width:1200px;margin:0 auto;padding:16px;display:grid;gap:16px;grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
@media (max-width:860px){main{grid-template-columns:minmax(0,1fr)}}
h1{grid-column:1/-1;font-size:22px;margin:0}
section{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px;min-width:0}
h2{font-size:16px;margin:0 0 10px}
button{font:inherit;padding:6px 12px;border-radius:6px;border:1px solid var(--line);background:var(--accent);color:#fff;cursor:pointer}
#live{width:100%;border-radius:6px;background:#000;min-height:120px;display:block}#live[hidden]{display:none}
.muted{color:var(--muted);font-size:13px}
svg{width:100%;height:auto;display:block}
.node{fill:var(--node);stroke:var(--accent);cursor:pointer}.node.sel{stroke-width:3}
.edge{stroke:var(--muted);stroke-width:1.5}
.lbl{fill:var(--fg);font-size:11px;pointer-events:none}
.wall{stroke:#dc2626;stroke-width:4;stroke-linecap:round}
.chip{display:inline-block;border:1px solid var(--line);border-radius:999px;padding:1px 8px;margin:2px;font-size:13px}
.seen{color:var(--seen)}
dl{margin:8px 0}dt{font-weight:600;margin-top:6px}dd{margin:0}
</style></head><body><main>
<h1>Valle World View</h1>
<section><h2>Live view</h2>
<img id="live" alt="" hidden>
<p><button id="go">Start live view (60s)</button></p>
<p class="muted">Depth heat-map (red = close), L/C/R clearance bars (red = blocked) and auto-labelled objects. Runs the depth model and detector on the brain, so it updates a few times a second.</p>
</section>
<section><h2>Room map <button id="reload" style="float:right">Refresh</button></h2>
<svg id="map" viewBox="0 0 400 300" role="img" aria-label="Room map graph"></svg>
<p class="muted">Places Valle recorded, laid out by the heading that links them. No odometry, so positions are approximate. Red marks = blocked headings. Click a place for details.</p>
<div id="detail"></div>
</section>
</main>
<script>
const H=["ahead","right","behind","left"], D={ahead:[0,-1],right:[1,0],behind:[0,1],left:[-1,0]};
const esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
document.getElementById("go").onclick=()=>{const im=document.getElementById("live");im.hidden=false;im.alt="Live annotated camera feed";im.src="/portal/world.mjpg?seconds=60&t="+Date.now()};
let MAP={places:[],links:[]}, SEL=null;
function layout(){
  const pos={}, used=new Set(), places=MAP.places;
  if(!places.length) return pos;
  const key=(x,y)=>x+","+y, put=(id,x,y)=>{let r=0;while(used.has(key(x,y))){x+=(r%2?-1:1)*(++r);}pos[id]=[x,y];used.add(key(x,y));};
  for(const start of places){
    if(pos[start.id]) continue;
    const ys=Object.values(pos).map(p=>p[1]); put(start.id,0,ys.length?Math.max(...ys)+2:0);
    const queue=[start.id];
    while(queue.length){const id=queue.shift();
      for(const l of MAP.links){ if(l.from!==id||pos[l.to]) continue;
        const [dx,dy]=D[l.heading]||[1,0]; put(l.to,pos[id][0]+dx,pos[id][1]+dy); queue.push(l.to);} }
  }
  return pos;
}
function draw(){
  const svg=document.getElementById("map"), pos=layout(), ids=Object.keys(pos);
  if(!ids.length){svg.innerHTML='<text x="200" y="150" text-anchor="middle" class="lbl">No places yet. Run a scout.</text>';return;}
  const xs=ids.map(i=>pos[i][0]), ys=ids.map(i=>pos[i][1]), S=90, P=60;
  const minX=Math.min(...xs), minY=Math.min(...ys);
  const w=Math.max(400,(Math.max(...xs)-minX)*S+2*P), h=Math.max(300,(Math.max(...ys)-minY)*S+2*P);
  svg.setAttribute("viewBox",`0 0 ${w} ${h}`);
  const at=id=>[(pos[id][0]-minX)*S+P,(pos[id][1]-minY)*S+P];
  let out="";
  for(const l of MAP.links){ if(!pos[l.from]||!pos[l.to]) continue;
    const [x1,y1]=at(l.from),[x2,y2]=at(l.to); out+=`<line class="edge" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/>`;}
  for(const p of MAP.places){ const [x,y]=at(p.id);
    for(const hd of Object.keys(p.obstacles||{})){ const [dx,dy]=D[hd]||[0,0];
      const cx=x+dx*28, cy=y+dy*28, ox=dy*12, oy=dx*12;
      out+=`<line class="wall" x1="${cx-ox}" y1="${cy-oy}" x2="${cx+ox}" y2="${cy+oy}"><title>${esc(hd)}: ${esc(p.obstacles[hd])}</title></line>`;}
    out+=`<circle class="node${p.id===SEL?" sel":""}" data-id="${esc(p.id)}" cx="${x}" cy="${y}" r="20"><title>${esc(p.summary)}</title></circle>`;
    out+=`<text class="lbl" x="${x}" y="${y+((p.obstacles||{}).behind?50:36)}" text-anchor="middle">${esc((p.summary||p.id).slice(0,22))}</text>`;
    const n=(p.sightings||[]).length; if(n) out+=`<text class="lbl" x="${x}" y="${y+4}" text-anchor="middle">${n}</text>`;}
  svg.innerHTML=out;
  svg.querySelectorAll(".node").forEach(c=>c.onclick=()=>{SEL=c.dataset.id;draw();detail();});
}
function detail(){
  const p=MAP.places.find(x=>x.id===SEL), el=document.getElementById("detail");
  if(!p){el.innerHTML="";return;}
  const chips=(xs)=>xs.length?xs.map(x=>`<span class="chip">${x}</span>`).join(""):'<span class="muted">none</span>';
  el.innerHTML=`<h2>${esc(p.summary)} <span class="muted">${esc(p.id)}</span></h2><dl>
  <dt>Views</dt><dd>${H.map(h=>`<b>${h}</b>: ${esc((p.views||{})[h]||"?")}`).join("<br>")}</dd>
  <dt>Openings</dt><dd>${chips((p.openings||[]).map(esc))}</dd>
  <dt>Blocked by</dt><dd>${chips(Object.entries(p.obstacles||{}).map(([h,v])=>`${esc(h)}: ${esc(v)}`))}</dd>
  <dt>Landmarks</dt><dd>${chips((p.landmarks||[]).map(esc))}</dd>
  <dt>Objects seen</dt><dd>${chips((p.sightings||[]).map(s=>`<span class="seen">${esc(s.label)}</span> ${esc(s.heading)} ${Number(s.score).toFixed(2)}`))}</dd>
  <dt>Last visit</dt><dd>${esc(p.visited_at)}</dd></dl>`;
}
async function load(){
  try{const r=await fetch("/map"); MAP=(await r.json()).map||MAP;}catch(e){}
  draw(); detail();
}
document.getElementById("reload").onclick=load; load();
</script></body></html>
"""
