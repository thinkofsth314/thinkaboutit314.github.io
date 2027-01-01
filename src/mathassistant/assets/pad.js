const pad = element.querySelector(".ms-direct-pad");
const board = pad.querySelector("canvas");
const ctx = board.getContext("2d");
const button = name => pad.querySelector('[data-pad="'+name+'"]');
const strokes = [], undone = [];
let pointer = null;
board.exportStrokes = () => JSON.stringify(strokes);
function render() {
  ctx.clearRect(0,0,360,360);
  ctx.lineCap = ctx.lineJoin = "round";
  ctx.lineWidth = 15;
  ctx.strokeStyle = ctx.fillStyle = "#14243c";
  for (const line of strokes) {
    ctx.beginPath();
    ctx.moveTo(...line[0]);
    for (const p of line) ctx.lineTo(...p);
    ctx.stroke();
    if (line.length===1) {
      ctx.beginPath();
      ctx.arc(...line[0],7.5,0,Math.PI*2);
      ctx.fill();
    }
  }
  button("undo").disabled = !strokes.length || pointer!==null;
  button("clear").disabled = !strokes.length || pointer!==null;
  button("redo").disabled = !undone.length || pointer!==null;
}
function point(ev) {
  const box=board.getBoundingClientRect();
  const bound=v=>Math.max(0,Math.min(359,Math.round(360*v)));
  return [bound((ev.clientX-box.left)/box.width),bound((ev.clientY-box.top)/box.height)];
}
board.onpointerdown = ev => {
  if (ev.button!==0 || pointer!==null) return;
  ev.preventDefault();
  pointer=ev.pointerId;
  board.setPointerCapture(pointer);
  strokes.push([point(ev)]);
  undone.length=0;
  render();
};
board.onpointermove = ev => {
  if (pointer!==ev.pointerId) return;
  const p=point(ev), line=strokes.at(-1), q=line.at(-1);
  if (q[0]!==p[0] || q[1]!==p[1]) { line.push(p); render(); }
};
board.onpointerup = board.onpointercancel = board.onlostpointercapture = ev => {
  if (pointer!==ev.pointerId) return;
  if (ev.type==="pointerup") board.onpointermove(ev);
  pointer=null;
  render();
};
button("undo").onclick=()=>{ if(strokes.length) undone.push(strokes.pop()); render(); };
button("redo").onclick=()=>{ if(undone.length) strokes.push(undone.pop()); render(); };
board.resetPad = () => { pointer=null; strokes.length=undone.length=0; render(); };
button("clear").onclick=board.resetPad;
render();
