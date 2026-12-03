(() => {
  const opening = document.getElementById('opening');
  const canvas = document.getElementById('opening-canvas');
  const ctx = canvas.getContext('2d');
  const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');
  let width = 0, height = 0, frame = 0, active = false, closing = false;
  let points = [], sparks = [], pointer = {x: -1000, y: -1000};
  const random = (min, max) => min + Math.random() * (max - min);
  function resize() {
    width = innerWidth; height = innerHeight;
    const ratio = Math.min(devicePixelRatio || 1, 2);
    canvas.width = Math.round(width * ratio); canvas.height = Math.round(height * ratio);
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    points = Array.from({length: Math.min(80, Math.round(width * height / 14000))}, () => ({
      x: random(0,width), y: random(0,height), vx: random(-.23,.23), vy: random(-.23,.23), r: random(1,2.3)
    }));
  }
  function burst(x,y,count=34) {
    if(reduceMotion.matches) return;
    for(let i=0;i<count;i++){const angle=random(0,Math.PI*2),speed=random(1.6,7);sparks.push({x,y,vx:Math.cos(angle)*speed,vy:Math.sin(angle)*speed,life:1,size:random(1,3.5)});}
    opening.classList.add('is-hit');
    clearTimeout(opening.hitTimer);
    opening.hitTimer=setTimeout(()=>opening.classList.remove('is-hit'),380);
  }
  function draw() {
    if(!active) return;
    ctx.clearRect(0,0,width,height);
    for(const p of points){
      p.x+=p.vx; p.y+=p.vy;
      if(p.x<0||p.x>width)p.vx*=-1; if(p.y<0||p.y>height)p.vy*=-1;
      const dx=p.x-pointer.x,dy=p.y-pointer.y,dist=Math.hypot(dx,dy);
      if(dist<130&&dist>1){p.x+=dx/dist*.32;p.y+=dy/dist*.32;}
      ctx.beginPath();ctx.arc(p.x,p.y,p.r,0,Math.PI*2);ctx.fillStyle='#ef8b8f88';ctx.fill();
    }
    for(let i=0;i<points.length;i++){for(let j=i+1;j<points.length;j++){
      const a=points[i],b=points[j],distance=Math.hypot(a.x-b.x,a.y-b.y);
      if(distance<125){ctx.strokeStyle=`rgba(231,80,88,${(1-distance/125)*.24})`;ctx.lineWidth=.8;ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke();}
    }}
    sparks=sparks.filter(s=>s.life>0);
    for(const s of sparks){s.x+=s.vx;s.y+=s.vy;s.vx*=.975;s.vy*=.975;s.life-=.025;ctx.beginPath();ctx.arc(s.x,s.y,s.size*s.life,0,Math.PI*2);ctx.fillStyle=`rgba(255,${Math.round(110+100*(1-s.life))},${Math.round(110+80*(1-s.life))},${s.life})`;ctx.fill();}
    frame=requestAnimationFrame(draw);
  }
  function open() {
    if(active) return;
    closing=false;opening.classList.remove('is-exiting');opening.hidden=false;document.body.classList.add('intro-locked');
    document.getElementById('opening-enter').focus();
    if(!reduceMotion.matches){resize();active=true;draw();burst(innerWidth/2,innerHeight/2,22);}
  }
  function close(immediate=false) {
    if(closing) return;closing=true;sessionStorage.setItem('studyforge-intro-seen','1');
    if(!immediate){opening.classList.add('is-exiting');burst(innerWidth/2,innerHeight/2,95);}
    setTimeout(()=>{active=false;cancelAnimationFrame(frame);opening.hidden=true;opening.classList.remove('is-exiting');document.body.classList.remove('intro-locked');document.getElementById('replay-opening').focus();},immediate?0:850);
  }
  opening.addEventListener('pointermove',event=>{pointer={x:event.clientX,y:event.clientY};opening.style.setProperty('--pointer-x',event.clientX+'px');opening.style.setProperty('--pointer-y',event.clientY+'px');});
  opening.addEventListener('pointerdown',event=>burst(event.clientX,event.clientY));
  document.getElementById('opening-enter').addEventListener('click',()=>close());
  document.getElementById('opening-skip').addEventListener('click',()=>close(true));
  document.getElementById('replay-opening').addEventListener('click',open);
  document.addEventListener('keydown',event=>{if(event.key==='Escape'&&!opening.hidden)close(true);});
  addEventListener('resize',()=>{if(active)resize();});
  if(!sessionStorage.getItem('studyforge-intro-seen')&&!reduceMotion.matches)open();
})();
