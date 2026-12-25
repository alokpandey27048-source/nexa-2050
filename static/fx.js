/* side ambience, cursor effects and count-ups */
(()=>{const calm=matchMedia('(prefers-reduced-motion: reduce)').matches,fine=matchMedia('(pointer:fine)').matches;
const c=document.getElementById('fx'),x=c.getContext('2d');let W,H,items=[],mx=0,my=0;
const rnd=(a,b)=>a+Math.random()*(b-a);
// width of the free strip on each side of the content column
function gutter(){const dash=document.querySelector('.shell');return dash?0:Math.max(W<700?26:90,(W-1240)/2+20)}
function size(){const r=Math.min(devicePixelRatio||1,2);W=innerWidth;H=innerHeight;c.width=W*r;c.height=H*r;x.setTransform(r,0,0,r,0,0);
items=[];const n=W<700?10:30;for(let i=0;i<n;i++){const type=i%6==0?'coin':i%6==3?'ring':i%10==5?'card':'dot';items.push({type,side:i%2,u:Math.random(),y:Math.random()*H,r:type=='coin'?rnd(14,26):type=='ring'?rnd(24,52):type=='card'?rnd(34,48):rnd(1,3),v:rnd(.15,.55),p:rnd(0,6.3),z:rnd(.3,1)})}}
function draw(t){x.clearRect(0,0,W,H);const g=gutter();if(g){const pts=[[],[]];
for(const o of items){if(!calm){o.y-=o.v*o.z;if(o.y<-80){o.y=H+80;o.u=Math.random()}}const s=t/1000+o.p;
let px=o.u*g*.9+Math.sin(s*.6)*12;if(o.side)px=W-px;px+=(mx-.5)*26*o.z*(o.side?-1:1);const py=o.y+(my-.5)*26*o.z;x.save();x.translate(px,py);x.globalAlpha=(.35+.55*o.z)*Math.min(1,Math.max(0,(py-70)/90))*(W<700?.55:1);const k=W<700?.5:1;x.scale(k,k);
if(o.type=='coin'){const w=Math.abs(Math.cos(s*1.3))*.85+.15;x.scale(w,1);const f=x.createLinearGradient(-o.r,-o.r,o.r,o.r);f.addColorStop(0,'#fff0c8');f.addColorStop(.5,'#e8a23d');f.addColorStop(1,'#8a5410');x.fillStyle=f;x.shadowColor='#ee8b2d';x.shadowBlur=18;x.beginPath();x.arc(0,0,o.r,0,7);x.fill();x.shadowBlur=0;x.strokeStyle='#fff3d699';x.lineWidth=1.5;x.beginPath();x.arc(0,0,o.r*.72,0,7);x.stroke();x.fillStyle='#5a3506';x.font=`600 ${o.r}px system-ui`;x.textAlign='center';x.textBaseline='middle';x.fillText('₹',0,1)}
else if(o.type=='ring'){x.rotate(s*.4);x.strokeStyle='#f0b463';x.lineWidth=1.4;x.beginPath();x.ellipse(0,0,o.r,o.r*.38,0,0,7);x.stroke();x.fillStyle='#ffe3ad';x.shadowColor='#ffb45e';x.shadowBlur=12;x.beginPath();x.arc(Math.cos(s*2)*o.r,Math.sin(s*2)*o.r*.38,3.5,0,7);x.fill()}
else if(o.type=='card'){x.rotate(Math.sin(s*.5)*.35);const w=o.r*1.6,h=o.r;const f=x.createLinearGradient(-w/2,-h/2,w/2,h/2);f.addColorStop(0,'#3a2a0ccc');f.addColorStop(.6,'#c08a2ccc');f.addColorStop(1,'#3a2a0ccc');x.fillStyle=f;x.strokeStyle='#ffe3ad88';x.beginPath();x.roundRect?x.roundRect(-w/2,-h/2,w,h,7):x.rect(-w/2,-h/2,w,h);x.fill();x.stroke();x.fillStyle='#ffe3ad';x.fillRect(-w/2+8,-4,12,9)}
else{x.fillStyle='#ffd9a0';x.shadowColor='#ff9a3d';x.shadowBlur=10;x.beginPath();x.arc(0,0,o.r,0,7);x.fill();pts[o.side].push([px,py])}
x.restore()}
x.strokeStyle='#f0b46333';x.lineWidth=1;for(const l of pts)for(let i=0;i<l.length;i++)for(let j=i+1;j<l.length;j++)if(Math.hypot(l[i][0]-l[j][0],l[i][1]-l[j][1])<190){x.beginPath();x.moveTo(...l[i]);x.lineTo(...l[j]);x.stroke()}}
if(!calm)requestAnimationFrame(draw)}
addEventListener('resize',()=>{size();if(calm)draw(0)});size();requestAnimationFrame(draw);
/* cursor spotlight and 3D tilt */
let last;const reset=b=>{b.style.removeProperty('--rx');b.style.removeProperty('--ry')};
addEventListener('pointermove',e=>{mx=e.clientX/W;my=e.clientY/H;if(!fine||calm)return;const b=e.target.closest?.('.box');if(last&&last!=b)reset(last);last=b;if(!b)return;const r=b.getBoundingClientRect(),px=(e.clientX-r.left)/r.width,py=(e.clientY-r.top)/r.height;b.style.setProperty('--mx',px*100+'%');b.style.setProperty('--my',py*100+'%');if(b.matches('.tile,.solid .glow')){b.style.setProperty('--rx',(.5-py)*14+'deg');b.style.setProperty('--ry',(px-.5)*14+'deg')}},{passive:true});
addEventListener('pointerdown',e=>{const b=e.target.closest?.('.tile,.qa,.btn');if(!b||calm)return;const r=b.getBoundingClientRect(),s=document.createElement('span');s.className='ripple';s.style.left=e.clientX-r.left+'px';s.style.top=e.clientY-r.top+'px';if(getComputedStyle(b).position=='static')b.style.position='relative';b.style.overflow='hidden';b.append(s);setTimeout(()=>s.remove(),700)});
/* count-up numbers */
function count(el,end,fmt){if(calm)return;const t0=performance.now(),step=t=>{const p=Math.min(1,(t-t0)/1100);el.textContent=fmt(p<1?end*(1-Math.pow(1-p,3)):end);if(p<1&&el.isConnected)requestAnimationFrame(step)};requestAnimationFrame(step)}
window.FX={scan(animate){document.querySelectorAll('.box').forEach(b=>{if(!b.querySelector(':scope>.spot')){const s=document.createElement('i');s.className='spot';b.append(s)}});
document.querySelectorAll('.grid').forEach(g=>[...g.children].forEach((e,i)=>e.style.setProperty('--d',(i%6)*.08+'s')));
if(!animate){document.querySelectorAll('.shell').forEach(e=>e.classList.add('still'));document.querySelectorAll('.dash>.box').forEach(e=>e.style.animation='none');return}
document.querySelectorAll('[data-count]').forEach(e=>count(e,+e.dataset.count,v=>'₹'+(Math.round(v)/100).toLocaleString('en-IN',{maximumFractionDigits:2})));
const io=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){io.unobserve(e.target);count(e.target,+e.target.dataset.num,v=>Math.round(v))}}));document.querySelectorAll('[data-num]').forEach(e=>io.observe(e))}}})();
