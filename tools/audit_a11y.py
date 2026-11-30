"""Prueba de extremo a extremo (navegador real + servidor + base de datos temporal).
Requiere: pip install -r requirements-dev.txt && playwright install chromium
Uso:      python tools/e2e.py
"""
"""Auditoría de accesibilidad automática (aproxima los errores y alertas de WAVE)."""
import os,subprocess,sys,time,tempfile,urllib.request,json
from playwright.sync_api import sync_playwright
REPO=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PORT=5059; BASE=f'http://127.0.0.1:{PORT}'
tmp=tempfile.mkdtemp()
env=dict(os.environ,CONDOACTIVE_DB=os.path.join(tmp,'a.db'),PORT=str(PORT),CONDOACTIVE_HASH='pbkdf2:sha256:1000')
srv=subprocess.Popen([sys.executable,'run.py'],cwd=REPO,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
for _ in range(50):
    try: urllib.request.urlopen(BASE+'/api/salud'); break
    except Exception: time.sleep(0.2)
JS = r"""() => {
const out={errores:[],alertas:[]};
const E=(t,d)=>out.errores.push(t+': '+d), A=(t,d)=>out.alertas.push(t+': '+d);
const vis=e=>{const r=e.getClientRects();if(!r.length)return false;const c=getComputedStyle(e);if(c.visibility==='hidden'||c.display==='none')return false;const b=e.getBoundingClientRect();return b.width>1&&b.height>1;};
const desc=e=>(e.tagName.toLowerCase()+(e.id?'#'+e.id:'')+(e.className&&typeof e.className==='string'?'.'+e.className.split(' ')[0]:''));
const nombreAcc=e=>{
  const a=e.getAttribute('aria-label'); if(a&&a.trim())return a;
  const lb=e.getAttribute('aria-labelledby'); if(lb){const t=lb.split(' ').map(i=>document.getElementById(i)?.textContent||'').join(' ').trim(); if(t)return t;}
  let t=(e.innerText||e.textContent||'').trim(); if(t)return t;
  const img=e.querySelector('img[alt]'); if(img&&img.alt.trim())return img.alt;
  const svg=e.querySelector('title'); if(svg&&svg.textContent.trim())return svg.textContent;
  return (e.getAttribute('title')||'').trim();
};
// idioma, título
if(!document.documentElement.lang)E('Falta idioma','html sin lang');
if(!document.title.trim())E('Falta título','documento sin title');
// imágenes
document.querySelectorAll('img').forEach(i=>{ if(!i.hasAttribute('alt'))E('Falta texto alternativo',desc(i)); else if(i.alt.length>150)A('Texto alternativo largo',desc(i));
  const a=i.closest('a'); if(a&&!nombreAcc(a))E('Imagen enlazada sin alt',desc(i)); });
document.querySelectorAll('svg').forEach(s=>{ if(!vis(s))return; const dec=s.getAttribute('aria-hidden')==='true'; const nombre=s.getAttribute('aria-label')||s.querySelector('title'); if(!dec&&!nombre)E('SVG sin nombre ni aria-hidden',desc(s)); });
// enlaces, botones
document.querySelectorAll('a[href]').forEach(a=>{ if(!vis(a))return; if(!nombreAcc(a))E('Enlace vacío',desc(a)+' '+a.getAttribute('href')); });
document.querySelectorAll('button').forEach(b=>{ if(!vis(b))return; if(!nombreAcc(b))E('Botón vacío',desc(b)); });
// enlaces redundantes adyacentes
const links=[...document.querySelectorAll('a[href]')].filter(vis);
links.forEach((a,i)=>{const n=links[i+1]; if(n&&n.getAttribute('href')===a.getAttribute('href')&&a.getAttribute('href')!=='#'&&a.nextElementSibling===n)A('Enlace redundante',a.getAttribute('href'));});
// controles de formulario
document.querySelectorAll('input,select,textarea').forEach(c=>{ if(c.type==='hidden'||c.type==='submit')return; if(!vis(c)&&!(c.type==='radio'||c.type==='checkbox'))return;
  const tiene=(c.labels&&c.labels.length)||c.getAttribute('aria-label')||c.getAttribute('aria-labelledby');
  if(!tiene)E('Falta etiqueta de formulario',desc(c)+'[name='+c.name+']');
  if(c.labels&&c.labels.length>1)E('Múltiples etiquetas',desc(c));
});
// radios sin fieldset
const grupos={};document.querySelectorAll('input[type=radio]').forEach(r=>{(grupos[r.name]=grupos[r.name]||[]).push(r);});
Object.entries(grupos).forEach(([n,rs])=>{ if(rs.length>1&&!rs[0].closest('fieldset'))A('Falta fieldset',n); });
// encabezados
const hs=[...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].filter(vis);
if(hs.filter(h=>h.tagName==='H1').length!==1)A('H1','hay '+hs.filter(h=>h.tagName==='H1').length+' h1 visibles');
let prev=0;hs.forEach(h=>{const n=+h.tagName[1]; if(!h.textContent.trim())E('Encabezado vacío',desc(h)); if(prev&&n>prev+1)A('Nivel de encabezado omitido',desc(h)+' después de h'+prev); prev=n;});
// ids duplicados, referencias ARIA rotas
const ids={};document.querySelectorAll('[id]').forEach(e=>{ids[e.id]=(ids[e.id]||0)+1;});Object.entries(ids).filter(([,n])=>n>1).forEach(([i])=>E('ID duplicado',i));
document.querySelectorAll('[aria-labelledby],[aria-describedby]').forEach(e=>{['aria-labelledby','aria-describedby'].forEach(at=>{(e.getAttribute(at)||'').split(' ').filter(Boolean).forEach(i=>{if(!document.getElementById(i))E('Referencia ARIA rota',desc(e)+' '+at+'='+i);});});});
// tablas
document.querySelectorAll('table').forEach(t=>{ if(!vis(t))return; if(!t.querySelector('caption'))A('Tabla sin caption',desc(t)); t.querySelectorAll('th').forEach(h=>{ if(!h.textContent.trim())E('Encabezado de tabla vacío',desc(h)); if(!h.hasAttribute('scope'))A('th sin scope',desc(h)); }); });
// atributos que WAVE señala
document.querySelectorAll('[tabindex]:not([tabindex="0"]):not([tabindex="-1"])').forEach(e=>A('tabindex positivo',desc(e)));
document.querySelectorAll('[accesskey]').forEach(e=>A('accesskey',desc(e)));
document.querySelectorAll('noscript').forEach(e=>A('noscript',desc(e)));
document.querySelectorAll('[title]').forEach(e=>{const t=e.getAttribute('title').trim(); if(t&&t===(e.textContent||'').trim())A('Título redundante',desc(e));});
// contraste
const parse=s=>{const m=s.match(/rgba?\(([^)]+)\)/);if(!m)return null;const p=m[1].split(/[ ,\/]+/).filter(Boolean).map(Number);return {r:p[0],g:p[1],b:p[2],a:p.length>3?p[3]:1};};
const mezcla=(f,b)=>({r:f.r*f.a+b.r*(1-f.a),g:f.g*f.a+b.g*(1-f.a),b:f.b*f.a+b.b*(1-f.a),a:1});
const fondo=e=>{const capas=[];let n=e;while(n&&n.nodeType===1){const c=parse(getComputedStyle(n).backgroundColor);if(c&&c.a>0){capas.push(c);if(c.a>=1)break;} if(getComputedStyle(n).backgroundImage!=='none'&&n!==document.body){return null;} n=n.parentElement;}
  let base={r:255,g:255,b:255,a:1}; for(let i=capas.length-1;i>=0;i--)base=mezcla(capas[i],base); return base;};
const lum=c=>{const f=v=>{v/=255;return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4)};return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b);};
const cr=(a,b)=>{const x=lum(a),y=lum(b);return (Math.max(x,y)+0.05)/(Math.min(x,y)+0.05);};
const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;const vistos=new Set();
while(n=walker.nextNode()){ if(!n.textContent.trim())continue; const e=n.parentElement; if(!e||vistos.has(e))continue; vistos.add(e); if(e.closest('script,style,noscript,.sr-only,dialog:not([open])')||!vis(e))continue;
  const cs=getComputedStyle(e); const fg=parse(cs.color); const bg=fondo(e); if(!fg||!bg)continue; const fgm=fg.a<1?mezcla(fg,bg):fg;
  const size=parseFloat(cs.fontSize), bold=parseInt(cs.fontWeight)>=700; const grande=size>=24||(size>=18.66&&bold); const min=grande?3:4.5;
  const r=cr(fgm,bg); if(r<min&&!e.closest('[disabled],:disabled'))E('Error de contraste',desc(e)+' "'+n.textContent.trim().slice(0,30)+'" '+r.toFixed(2)+':1 (mín '+min+')');
  if(size<11)A('Texto muy pequeño',desc(e)+' '+size+'px'); }
// objetivos táctiles
const movil=matchMedia('(max-width:820px)').matches;
document.querySelectorAll('a[href],button,input:not([type=hidden]),select,summary').forEach(e=>{ if(!vis(e))return; if(e.type==='radio'||e.type==='checkbox'){return;} const b=e.getBoundingClientRect(); if(e.closest('.skip-link'))return; const min=movil?40:24; if((b.width<min||b.height<min)&&getComputedStyle(e).display!=='inline')A('Objetivo táctil pequeño',desc(e)+' '+Math.round(b.width)+'x'+Math.round(b.height)); });
return out;}"""
PAGINAS={'':['index.html'],'residente':['residente-catalogo.html','residente-reservar.html?amenidad=1','residente-reservas.html','residente-pase-qr.html','residente-clases-pagos.html'],
 'instructor':['instructor-clases.html','instructor-nueva-clase.html','instructor-acceso.html'],'administrador':['admin-panel.html','admin-amenidades.html','admin-usuarios.html']}
CRED={'residente':('residente@condominio.co','Residente123'),'instructor':('instructor@condominio.co','Instructor123'),'administrador':('admin@condominio.co','Admin12345')}
resumen={}
try:
  with sync_playwright() as p:
    b=p.chromium.launch()
    for mobile in (False,True):
        tag='móvil' if mobile else 'escritorio'
        for rol,pags in PAGINAS.items():
            ctx=b.new_context(viewport={'width':390,'height':844} if mobile else {'width':1440,'height':900},is_mobile=mobile,has_touch=mobile); pg=ctx.new_page()
            if rol:
                pg.goto(BASE+'/index.html'); pg.fill('#correo',CRED[rol][0]); pg.fill('#password',CRED[rol][1]); pg.click('#btn-login'); pg.wait_for_url('**/'+PAGINAS[rol][0])
            for ruta in pags:
                pg.goto(BASE+'/'+ruta); pg.wait_for_load_state('networkidle'); pg.wait_for_timeout(400)
                res=pg.evaluate(JS); resumen[f'{tag} · {ruta}']=res
                # estados con diálogos abiertos
                extra=[]
                if ruta.startswith('admin-amenidades'): extra=[('#btn-nueva','dialogo nueva amenidad')]
                if ruta.startswith('admin-usuarios'): extra=[('#btn-invitar','dialogo invitar usuario')]
                for sel,nombre in extra:
                    pg.click(sel); pg.wait_for_timeout(200); r2=pg.evaluate(JS); resumen[f'{tag} · {ruta} [{nombre}]']=r2; pg.keyboard.press('Escape')
            ctx.close()
    b.close()
finally: srv.terminate()
te=ta=0
for k,v in resumen.items():
    te+=len(v['errores']); ta+=len(v['alertas'])
    if v['errores'] or v['alertas']:
        print('\n##',k)
        for e in v['errores']: print('  ERROR ',e)
        for a in v['alertas']: print('  alerta',a)
print(f'\nTOTAL: {len(resumen)} vistas · errores={te} · alertas={ta}')
