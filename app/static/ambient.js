(() => {
  const canvas = document.getElementById('ambient-canvas');
  if(!canvas || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const ctx = canvas.getContext('2d');
  let width=0,height=0,last=0,nodes=[],sparks=[];
  const pointer={x:-1000,y:-1000};
  function resize(){
    width=innerWidth;height=innerHeight;const ratio=Math.min(devicePixelRatio||1,2);
    canvas.width=Math.round(width*ratio);canvas.height=Math.round(height*ratio);ctx.setTransform(ratio,0,0,ratio,0,0);
    nodes=Array.from({length:Math.min(50,Math.round(width*height/28000))},()=>({x:Math.random()*width,y:Math.random()*height,vx:(Math.random()-.5)*.3,vy:(Math.random()-.5)*.3}));
  }
  function burst(x,y){for(let i=0;i<16;i++){let angle=Math.random()*Math.PI*2,speed=1+Math.random()*3;sparks.push({x,y,vx:Math.cos(angle)*speed,vy:Math.sin(angle)*speed,life:1});}}
  function draw(now){requestAnimationFrame(draw);if(document.hidden||now-last<30)return;last=now;ctx.clearRect(0,0,width,height);
    for(const n of nodes){n.x+=n.vx;n.y+=n.vy;if(n.x<0||n.x>width)n.vx*=-1;if(n.y<0||n.y>height)n.vy*=-1;ctx.beginPath();ctx.arc(n.x,n.y,1.2,0,Math.PI*2);ctx.fillStyle='#f36a7277';ctx.fill();}
    for(let i=0;i<nodes.length;i++)for(let j=i+1;j<nodes.length;j++){const a=nodes[i],b=nodes[j],d=Math.hypot(a.x-b.x,a.y-b.y);if(d<130){ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.strokeStyle=`rgba(227,74,87,${(1-d/130)*.16})`;ctx.stroke();}}
    sparks=sparks.filter(s=>s.life>0);for(const s of sparks){s.x+=s.vx;s.y+=s.vy;s.life-=.045;ctx.beginPath();ctx.arc(s.x,s.y,2*s.life,0,Math.PI*2);ctx.fillStyle=`rgba(255,100,110,${s.life})`;ctx.fill();}
  }
  addEventListener('resize',resize);document.addEventListener('pointermove',e=>{pointer.x=e.clientX;pointer.y=e.clientY;});
  document.addEventListener('pointerdown',e=>{if(!e.target.closest('#opening'))burst(e.clientX,e.clientY);});
  resize();requestAnimationFrame(draw);
})();
