/* Behavioral harness for portable reviews; no browser or network access. */
const fs=require('fs'),vm=require('vm'),zlib=require('zlib'),assert=require('assert/strict'),path=require('path');
const decode=s=>JSON.parse(zlib.gunzipSync(Buffer.from(s,'base64')).toString('utf8'));
let checks=0;function check(ok,message){assert.ok(ok,message);checks++}
class Matrix{
 constructor(a=1,b=0,c=0,d=1,e=0,f=0){Object.assign(this,{a,b,c,d,e,f})}
 inverse(){const k=this.a*this.d-this.b*this.c;return new Matrix(this.d/k,-this.b/k,-this.c/k,this.a/k,(this.c*this.f-this.d*this.e)/k,(this.b*this.e-this.a*this.f)/k)}
}
class Point{constructor(x,y){this.x=x;this.y=y}matrixTransform(m){return new Point(m.a*this.x+m.c*this.y+m.e,m.b*this.x+m.d*this.y+m.f)}}
class Element{
 constructor(id,body=''){this.id=id;this.textContent=body;this.innerHTML='';this.value='';this.checked=false;this.hidden=false;this.dataset={};this.events={};this.attrs={};this.open=false}
 insertAdjacentHTML(_,html){this.innerHTML+=html}querySelectorAll(){return []}addEventListener(e,fn){this.events[e]=fn}
 scrollIntoView(options){this.scrolled=options} setAttribute(k,v){this.attrs[k]=v}showModal(){this.open=true}close(){this.open=false;this.events.close?.()}setPointerCapture(){}
 getScreenCTM(){const [x,y,w,h]=(this.attrs.viewBox||'0 0 3000 1400').split(' ').map(Number),s=Math.min(1200/w,600/h);return new Matrix(s,0,0,s,40+(1200-w*s)/2-x*s,80+(600-h*s)/2-y*s)}
}
async function boot(html,courierAvailable=true){
 const elements=new Map();for(const m of html.matchAll(/\bid="([^"]+)"/g))elements.set(m[1],new Element(m[1]));
 for(const m of html.matchAll(/<script type="application\/octet-stream" id="(payload-[^"]+)">([^<]+)<\/script>/g))elements.get(m[1]).textContent=m[2];
 const values={comfortaa:'auto',courier:'auto',scope:'global',kind:'all',script:'all',family:'all',markMode:'context',pageSize:'36',view:'side',zoom:'100'};
 for(const [key,value] of Object.entries(values))elements.get(key).value=value;
 elements.get('guides').checked=true;
 const document={body:{dataset:{mode:html.match(/data-mode="([^"]+)"/)[1]}},getElementById:id=>elements.get(id),fonts:{add(){}},createElement:()=>new Element('created')};
 const window={scrollTo(options){this.scrolled=options}};const sandbox={window,document,DecompressionStream,Blob,Response,Uint8Array,atob,console,setTimeout,clearTimeout,URL,DOMPoint:Point,FontFace:class{async load(){if(!courierAvailable)throw Error('Unavailable test face');return this}}};
 const context=vm.createContext(sandbox);const js=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].at(-1)[1];
 await vm.runInContext(js,context,{timeout:30000});
 check(!!window.NambliReview,'UI initializes: '+elements.get('loading').textContent);
 return {api:window.NambliReview,el:id=>elements.get(id),context};
}
async function test(file){
 const html=fs.readFileSync(file,'utf8'),mode=html.match(/data-mode="([^"]+)"/)[1],index=decode(html.match(/id="payload-index">([^<]+)</)[1]);
 check(html.includes('Родина коми: варіант 10'),'Applied selection and exhaustive family visible');
 check(!/<(?:script|link|img|iframe)[^>]+(?:src|href)\s*=/.test(html),'No external resources');
 check(!/\bfetch\s*\(|XMLHttpRequest|data:font|font\/ttf|font\/woff|\burl\(/i.test(html),'No network fetch or embedded font binaries');
 check(!/id="payload-q/.test(html),'No Courier geometry payload');
 check(index.courier.every(f=>f.metrics&&f.localNames&&!Object.values(f.metrics).some(g=>g.d||g.p)),'Courier metadata contains no outlines');
 check(index.pairs.length===12&&index.comfortaa.length===5&&index.courier.length===4,'All real style counts');
 check(index.comfortaa.every(f=>!f.italic&&f.weight>=300&&f.weight<=700),'No fabricated Comfortaa styles');
 const payloadIds=[...html.matchAll(/id="payload-([^"]+)"/g)].map(m=>m[1]);
 check(payloadIds.length===(mode==='changed'?30:18),'Correct independent payload inventory');
 if(mode==='all')check(!payloadIds.some(id=>/^b\d/.test(id)),'Full review omits unnecessary baseline outlines');
 const {api,el}=await boot(html),D=api.data;
 check(api.getFiltered().length===(mode==='changed'?D.records.filter(r=>r.changed).length:D.records.length),'Actual change filter');
 check(el('pageInfo').textContent===el('pageInfoBottom').textContent,'Top and bottom pager initial labels agree');
 check(el('prevBottom').disabled&&el('prev').disabled,'Both previous buttons disabled at first page');
 if(api.getFiltered().length>36){
  el('nextBottom').onclick();check(el('pageInfo').textContent.startsWith('2 /'),'Bottom next navigates');
  check(el('pageInfo').textContent===el('pageInfoBottom').textContent,'Pager labels synchronize after bottom next');
  check(el('grid').scrolled.block==='start','Bottom navigation moves to new page content');
  el('prev').onclick();check(el('pageInfoBottom').textContent.startsWith('1 /'),'Top previous updates bottom');
 }else{check(el('nextBottom').disabled&&el('next').disabled,'Small changed family fits on one page');}
 el('pageSizeBottom').value='72';el('pageSizeBottom').onchange();check(el('pageSize').value==='72','Bottom size updates top');
 el('pageSize').value='36';el('pageSize').onchange();check(el('pageSizeBottom').value==='36','Top size updates bottom');
 el('pageSizeBottom').value='all';el('pageSizeBottom').onchange();check(el('nextBottom').disabled&&el('prevBottom').disabled,'All mode disables both directions');
 el('pageSizeBottom').value='36';el('pageSizeBottom').onchange();
 const orig=api.getPair();check(orig.weight===400&&!orig.italic,'Default regular face');
 el('scope').value='requested';api.filter();check(api.getFiltered().every(r=>r.requested),'Requested corrections/families filter');
 check(api.getFiltered().length===D.records.filter(r=>r.requested&&(mode!=='changed'||r.changed)).length,'Requested filter exact count');
 el('scope').value='global';api.filter();
 const dot=D.records.find(r=>r.cp===46),dotCells=api.getCells(dot),newDot=dotCells[mode==='changed'?1:0];
 const cn=api.nodeCounts(newDot.g);check(cn.on+cn.off===newDot.g.p.length,'Anchor/control count matches actual font');
 const compDot=dotCells[mode==='changed'?2:1],cc=api.nodeCounts(compDot.g);check(cc.on===4&&cc.off===8,'Comfortaa dot counts: 4 on-curve, 8 controls');
 check(el('nodes').checked&&!el('controls').checked&&!el('implied').checked,'Default distinguishes anchor/control/implied types');
 el('search').value='U+002C';el('scope').value=mode==='all'?'global':'global';api.filter();
 check(api.getFiltered().length===1&&api.getFiltered()[0].cp===0x2c,'Exact Unicode search');
 el('search').value='';el('kind').value='unencoded';api.filter();check(api.getFiltered().every(r=>r.cp===null),'Unencoded glyph filter');
 el('kind').value='all';el('family').value='K / Κ / К';api.filter();check(api.getFiltered().every(r=>r.family==='K / Κ / К'),'Related family filter');
 el('family').value='all';api.filter();
 api.open(dot);check(el('inspector').open&&el('canvas').innerHTML.includes('<path'),'SVG inspector opens');
 el('glyphNextBottom').onclick();check(api.getActive().key!==dot.key,'Bottom inspector next navigates');el('glyphPrevBottom').onclick();api.open(dot);
 check(el('nodeCounts').innerHTML.includes(`${cc.on} явних`),'Inspector reports explicit anchor counts');
 const before=api.getCamera(),anchor={x:before.x+before.w*.3,y:before.y+before.h*.7};api.zoomTo(12800,anchor);const after=api.getCamera();
 check(Math.abs(after.w*128-before.w)<1e-6,'12800% zoom');
 check(Math.abs((anchor.x-after.x)/after.w-.3)<1e-9&&Math.abs((anchor.y-after.y)/after.h-.7)<1e-9,'Zoom anchors point under cursor');
 const canvas=el('canvas'),start=api.getCamera(),m=canvas.getScreenCTM();canvas.events.pointerdown({currentTarget:canvas,clientX:300,clientY:250,pointerId:1});canvas.events.pointermove({clientX:320,clientY:260});
 const moved=api.getCamera();check(Math.abs(moved.x-start.x+20/m.a)<1e-6&&Math.abs(moved.y-start.y+10/m.d)<1e-6,'Pan uses initial inverse ScreenCTM including letterbox offset');canvas.events.pointerup();
 el('implied').checked=true;el('controls').checked=true;api.inspect(false);check(el('canvas').innerHTML.includes('<rect'),'Control point overlay');
 const mark=D.records.find(r=>r.cp===0x301);api.open(mark);check(el('canvas').innerHTML.includes('fill-opacity="0.18"'),'Mark context has actual shaped ghost base');
 el('markMode').value='raw';api.inspect(true);check(!el('canvas').innerHTML.includes('fill-opacity="0.18"'),'Raw mode preserves standalone coordinates');el('markMode').value='context';
 for(const pair of D.pairs){
  el('face').value=pair.id;el('face').onchange();await api.refresh();
  check(api.getPair().id===pair.id,'Selected actual style '+pair.id);
  const cs=api.getCells(dot),comp=cs[mode==='changed'?2:1];check(!comp.m.italic&&comp.m.weight<=700,'True Comfortaa face '+pair.id);
  check(api.getCache().size===(mode==='changed'?3:2),'Lazy payload cache bounded');
  if(mode==='all')check(cs[2].m.italic===pair.italic&&cs[2].m.family==='Courier','Real matching Courier slope '+pair.id);
 }
 el('face').value=orig.id;el('face').onchange();await api.refresh();
 if(mode==='all'){
  const noReference=D.records.find(r=>r.cp!==null&&!D.courier[0].cmap[String(r.cp)]);check(noReference&&api.getCells(noReference)[2].g===null,'Unsupported Courier glyph never falls back');
  const internal=D.records.find(r=>r.cp===null);check(api.getCells(internal).slice(1).every(c=>c.g===null),'No false Unicode analogue for unencoded glyph');
  el('scope').value='unchanged';api.filter();check(api.getFiltered().length===D.records.filter(r=>!r.changed).length,'Unchanged inventory filter');
  const missing=await boot(html,false);check(missing.api.getCells(dot)[2].g===null&&missing.el('referenceNotice').textContent.includes('не завантажився'),'Missing local Courier explicitly reported');
 }
 el('closeBottom').onclick();check(!el('inspector').open&&!api.getActive(),'Bottom inspector close works');
 const variants=Object.values(D.alternatives?.faces||{}).flat();check(variants.length===0,'Revised selected comma is applied to the font; old proposals omitted');for(const v of variants){check(!!v.glyph?.d,'Alternative contains actual geometry');if(v.glyph.curveType==='cubic')check(v.glyph.counts.implied===0&&v.glyph.i.length===0,'Cubic control pairs are not implied quadratic nodes');}
 if(variants.length){const first=D.alternatives.faces['Nambli-Regular'][0],row={key:'variant:'+first.id,cp:0x2c,character:',',name:first.label,variant:first,isMark:false};api.open(row);check(el('canvas').innerHTML.includes(first.glyph.d),'Variant inspector uses actual cubic proposal');check(el('inspectLegend').innerHTML.includes('кубічне джерело'),'Variant source representation clearly identified');}
 console.log(JSON.stringify({file:path.basename(file),mode,version:D.candidate,baseline:D.baseline,counts:D.counts,checks,variants:variants.length,bytes:Buffer.byteLength(html)}));
}
(async()=>{for(const file of process.argv.slice(2))await test(file);console.log('PASS '+checks+' behavioral/static assertions. This harness does not claim a browser visual inspection.');})().catch(error=>{console.error(error);process.exitCode=1});
