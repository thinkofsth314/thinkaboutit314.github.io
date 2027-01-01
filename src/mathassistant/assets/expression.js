const root = element.querySelector('.mx');
const find = q => root.querySelector(q);
const ui = key => find('[data-ui="'+key+'"]');
const action = key => find('[data-do="'+key+'"]');
const canvas = find('canvas'), pen = canvas.getContext('2d');
const config = __MATH_CONFIG__;
const chars = new Map(config.symbols.map(s => [s.key, s]));
const glyph = k => chars.get(k).glyph;
const roles = {base:"正文", sup:"上标", sub:"下标"};
const empty = () => ({tokens:[],latex:"",mathml:""});
let result = empty(), active = -1, pending = [], busy = false, drawing = null;
const history = [];
const model = ui("model"), choice = ui("choice"), role = ui("role");
for (const [key,name] of config.models) model.add(new Option(name,key));
if(!chars.has('x'))action('sample').hidden=true;
let appliedModel=model.value;
choice.add(new Option('使用识别结果',''));
const hasLog=chars.has('l')&&chars.has('n');
if(hasLog)chars.set('ln',{key:'ln',glyph:'ln',zh:'自然对数（合并校对）'});
action('lnx').hidden=!hasLog;
action('lnx').onclick=()=>run([],[
  [[153,92],[150,137],[148,174],[149,190],[156,196],[165,193]],
  [[184,135],[184,196],[185,165],[194,148],[207,139],[217,137],[228,141],[233,153],[234,194]],
  [[261,137],[310,195]],[[310,139],[259,195]]
],true,null,true);
for (const s of chars.values()) choice.add(new Option(s.glyph+'  '+s.zh,s.key));
function message(text, error=false) {
  const el = find('.mx-tip');
  el.textContent=text;
  el.classList.toggle('bad',error);
}
function remember() {
  history.push({result,active,pending:pending.slice(),appliedModel});
  if (history.length>50) history.shift();
}
function ink(lines, color) {
  pen.strokeStyle=pen.fillStyle=color;
  pen.lineWidth=7; pen.lineCap=pen.lineJoin='round';
  for (const points of lines) {
    pen.beginPath(); pen.moveTo(...points[0]);
    for (const p of points) pen.lineTo(...p);
    pen.stroke();
    if(points.length===1){pen.beginPath();pen.arc(...points[0],3.5,0,Math.PI*2);pen.fill();}
  }
}
function repaint() {
  pen.clearRect(0,0,1100,300);
  pen.lineWidth=1; pen.strokeStyle='#ccdaec'; pen.setLineDash([5,6]);
  for (const y of [90,210]) {
    pen.beginPath();pen.moveTo(0,y);pen.lineTo(1100,y);pen.stroke();
  }
  pen.setLineDash([]);pen.fillStyle='#8b9cb1';pen.font='14px "Microsoft YaHei",sans-serif';
  for (const [t,y] of [['上标',52],['正文',155],['下标',259]]) pen.fillText(t,14,y);
  if (!pending.length && !result.tokens.length) {
    pen.fillStyle='#94a5ba';pen.font='20px "Microsoft YaHei",sans-serif';
    pen.fillText('在两条虚线之间书写正文',420,157);
  }
  result.tokens.forEach((t,i)=>{
    const [a,b,c,d]=t.box;
    if(i===active) {pen.fillStyle='#edf3ff';pen.fillRect(a-5,b-5,c-a+10,d-b+10);}
    ink(t.strokes,'#214fbb');
    pen.lineWidth=i===active?2:1;pen.strokeStyle=i===active?'#e7782d':'#b9c9e8';
    pen.strokeRect(a-4,b-4,c-a+8,d-b+8);
  });
  ink(pending,'#11213b');
}
function controls() {
  const locked=busy||drawing!==null;
  for(const el of root.querySelectorAll('button,select')) el.disabled=locked;
  if(locked) return;
  for(const a of ['line','one']) action(a).disabled=!pending.length;
  action('undo').disabled=!history.length;
  action('clear').disabled=!pending.length&&!result.tokens.length;
  action('delete').disabled=choice.disabled=active<0;
  role.disabled=active<=0;
  action('copy').disabled=!result.latex||!!pending.length;
}
function tokenButton(container,key,label,on,fn) {
  const b=document.createElement('button');
  b.type='button'; b.textContent=glyph(key); b.title=chars.get(key).zh;
  if(label) {const s=document.createElement('small'); s.textContent=label;b.append(s);}
  if(on)b.className='current';
  b.onclick=fn;
  container.append(b);
}
function display() {
  repaint();
  const selected=result.tokens[active], math=find('.mx-math'), seq=find('.mx-seq'), top=find('.mx-top');
  if (result.mathml) math.innerHTML=result.mathml;
  else math.textContent='识别后在这里显示公式';
  ui('count').textContent=result.tokens.length?result.tokens.length+' 个符号':'';
  find('input').value=result.latex;
  seq.replaceChildren(); top.replaceChildren();
  result.tokens.forEach((t,i)=>tokenButton(seq,t.key,{base:'',sup:'上',sub:'下'}[t.position],i===active,()=>{
    active=i;display();
  }));
  const hot=find('.mx-hot');hot.replaceChildren();
  if(selected && chars.has('e')){
    const k=selected.key;
    const opposite=k===k.toLowerCase()?k.toUpperCase():k.toLowerCase();
    const frequent=['ln','e','x','times','lt','1','l','n','i','0','o','lparen','rparen'];
    if(opposite.length===1&&chars.has(opposite))frequent.unshift(opposite);
    for(const key of new Set(frequent))tokenButton(hot,key,'',k===key,()=>edit('choice',key));
  }
  choice.value=selected?.choice||'';
  role.value=selected?.role||'auto';
  ui('index').textContent=selected?'第 '+(active+1)+' 个 · '+roles[selected.position]:'';
  if(selected) {
    for (const k of selected.top) tokenButton(top,k,(100*selected.scores[k]).toFixed(1)+'%',k===selected.key,()=>edit('choice',k));
  } else top.textContent='点选公式下方的符号进行校对';
  controls();
}
function clean(t) {return {strokes:t.strokes,choice:t.choice,role:t.role};}
async function run(items, lines, split, next, consume=false) {
  if (busy||drawing!==null) return;
  busy=true;controls();message('识别中…');
  try {
    const data=await server.read_formula({items,pending:lines,split,model:model.value});
    if(!data||data.error||!Array.isArray(data.tokens)) throw new Error(data?.error||'请检查识别服务是否在线。');
    remember();
    appliedModel=model.value;
    result=data;
    if(consume) pending=[];
    active=Math.min(next??data.tokens.length-1,data.tokens.length-1);
    const hints=result.tokens.flatMap((t,i)=>t.context && t.key!==t.raw && !t.choice
      ? ['第'+(i+1)+'格 '+glyph(t.raw)+' → '+glyph(t.key)] : []);
    message(!result.tokens.length?'已删除。':(pending.length?'黑色笔画尚未加入。':
      hints.length?'按上下文调整了'+hints.join('、')+'。点选对应格可改回，候选保留原模型分数。':'已更新公式。可点选符号校对，或在空白处继续写。'));
  } catch(e) {
    model.value=appliedModel;
    message(e.message||'识别失败，请重试。',true);
  } finally {busy=false;display();}
}
function edit(field,value) {
  if(active<0)return;
  const items=result.tokens.map(clean);items[active][field]=value;
  run(items,[],false,active);
}
function point(e) {
  const rect=canvas.getBoundingClientRect();
  return [Math.min(1099,Math.max(0,Math.round((e.clientX-rect.left)*1100/rect.width))),
          Math.min(299,Math.max(0,Math.round((e.clientY-rect.top)*300/rect.height)))];
}
canvas.addEventListener('pointerdown',e=>{
  if(busy||drawing!==null||e.button!==0)return;
  e.preventDefault(); canvas.setPointerCapture(e.pointerId);
  remember(); drawing=e.pointerId; pending.push([point(e)]); repaint();controls();
});
function extend(e) {
  if(e.pointerId!==drawing)return;
  const line=pending.at(-1), p=point(e), last=line.at(-1);
  if(Math.hypot(p[0]-last[0],p[1]-last[1])>=1.5){line.push(p);repaint();}
}
canvas.addEventListener('pointermove',extend);
for(const ev of ['pointerup','pointercancel','lostpointercapture']) canvas.addEventListener(ev,e=>{
  if(e.pointerId!==drawing)return;
  if(ev==='pointerup') extend(e);
  drawing=null;controls();message('黑色笔画待识别。可以继续书写，或点击「识别整行」。');
});
action('line').onclick=()=>run(result.tokens.map(clean),pending,true,null,true);
action('one').onclick=()=>run(result.tokens.map(clean),pending,false,null,true);
action('undo').onclick=()=>{
  const prev=history.pop();if(!prev)return;
  ({result,active,pending,appliedModel}=prev);model.value=appliedModel;display();message('已撤销上一步。');
};
action('clear').onclick=()=>{remember(); result=empty();active=-1;pending=[];display();message('已清空，可撤销。');};
action('delete').onclick=()=>run(result.tokens.filter((_,i)=>i!==active).map(clean),[],false,active);
choice.onchange=()=>edit('choice',choice.value);
role.onchange=()=>edit('role',role.value);
model.onchange=()=>{
  if(result.tokens.length)run(result.tokens.map(clean),[],false,active);
  else appliedModel=model.value;
};
action('copy').onclick=async()=>{
  try{await navigator.clipboard.writeText(result.latex);message('LaTeX 已复制。');}
  catch {find('input').select();message('已选中代码，请按 Ctrl+C 复制。');}
};
for (const key of ['exp','exp2']) action(key).hidden=!chars.has('e');
action('exp').onclick=()=>run([],[[[173,157],[191,155],[215,150],[234,141],[244,129],[243,118],[232,108],[218,105],[201,109],[185,123],[176,140],[175,161],[181,176],[195,189],[214,194],[235,190],[250,181]],[[277,47],[319,101]],[[320,44],[276,98]]],true,null,true);
action('exp2').onclick=()=>run([],[[[173,157],[191,155],[215,150],[234,141],[244,129],[243,118],[232,108],[218,105],[201,109],[185,123],[176,140],[175,161],[181,176],[195,189],[214,194],[235,190],[250,181]],[[272,53],[278,45],[287,41],[298,41],[306,46],[308,53],[306,60],[299,69],[272,96],[311,96]],[[333,47],[375,101]],[[376,44],[332,98]]],true,null,true);
action('sample').onclick=()=>{
  const cross=(x)=>[[[x,107],[x+67,201]],[[x+71,103],[x+2,199]]];
  const plus=x=>[[[x,150],[x+72,150]],[[x+36,114],[x+36,186]]];
  const two=(x,y,k)=>[[[0,20],[10,6],[24,0],[44,0],[56,8],[60,20],[57,32],[46,47],[1,92],[65,92]]
    .map(([a,b])=>[x+Math.round(a*k),y+Math.round(b*k)])];
  run([], [...cross(152),...two(237,37,.60),...plus(324),...two(450,105,1),...cross(547),
    ...plus(675),[[809,120],[831,103],[830,198]]],true,null,true);
};
display();message('点击试写按钮可体验整行识别。');
