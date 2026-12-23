const $=(s,e=document)=>e.querySelector(s), app=$('#app');
let S={}, tab='Home', view='home', adm=null;
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const inr=p=>'₹'+(p/100).toLocaleString('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2});
function toast(m){const t=$('#toast');t.textContent=m;t.classList.add('show');clearTimeout(t.h);t.h=setTimeout(()=>t.classList.remove('show'),3000)}
async function api(url,data){
  const r=await fetch(url,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-Nexa':'1'},body:JSON.stringify(data)});
  const j=await r.json().catch(()=>({error:'Server error'}));
  if(!r.ok)throw new Error(j.error||'Error');return j}
async function refresh(){
  S=await api('/api/state');
  if(S.user&&view!=='admin')view='dash'; else if(!S.user&&view==='dash')view='home';
  if(view==='admin'&&S.admin)adm=await api('/api/admin/data');
  render()}
async function act(url,data,msg='Ho gaya ✔'){try{await api(url,data);toast(msg);await refresh()}catch(e){toast(e.message)}}
const form=(id,inner,btn)=>`<form data-f="${id}">${inner}<button>${btn}</button></form>`;
const inp=(n,p,t='text',x='')=>`<input name="${n}" type="${t}" placeholder="${p}" required ${x}>`;
const amt=inp('amount','Amount ₹','number','min="0.01" step="0.01"');
const box=(h,b)=>`<div class="glass"><h3>${h}</h3><br>${b}</div>`;
const card=(u)=>`<div class="card ${esc(u.theme)} ${u.frozen?'frozen':''}" id="card"><div class="row"><b>NEXA 2050</b><span>DEMO ${u.frozen?'❄ FROZEN':''}</span></div><div class="num">${esc(u.acct)}</div><div>${esc(u.name)}</div></div>`;
const txList=l=>l.map(t=>`<div class="item"><div><b>${esc(t.note)}</b><br><small class="mut">${esc(t.category)} · ${esc(t.created)}</small></div><b class="${t.kind==='credit'?'plus':'minus'}">${t.kind==='credit'?'+':'−'}${inr(t.amount)}</b></div>`).join('')||'<p class="mut">Kuch nahi mila</p>';
const views={
home:()=>`<div class="hero"><h1>Banking from<br>the year 2050</h1><p>AI help, holo cards aur smart goals. Sab kuch demo paise se.</p><div class="row center"><button data-go="signup">Account banao</button><button class="ghost" data-go="login">Sign in</button></div>${card({acct:'NX 2050 2050',name:'FUTURE CITIZEN',theme:'aurora'})}</div><div class="grid">${box('✦ AI Support','Neeche wale orb se kabhi bhi sawaal poochho.')}${box('⚡ Instant Transfer','Demo paisa ek second me bhejo.')}${box('◎ Smart Goals','Bachat ko progress rings me dekho.')}${box('❄ Card Control','Ek tap me freeze, chaar holo themes.')}</div>`,
signup:()=>`<div class="grid">${box('Naya demo account',form('signup',inp('name','Poora naam')+inp('username','Username')+inp('password','Naya password (8+)','password','minlength="8"'),'Create →'))}</div>`,
login:()=>`<div class="grid">${box('Sign in',form('login',inp('username','Username')+inp('password','Password','password'),'Enter →'))}</div>`,
dash:()=>{const tabs=['Home','Move Money','Card','Goals','History','Tools','Support','Settings'];return `<div class="tabs">${tabs.map(t=>`<button data-tab="${t}" class="${t===tab?'on':''}">${t}</button>`).join('')}</div>${pages[tab]()}`},
admin:()=>{if(!S.admin)return `<div class="grid">${box('Admin',form('admin',inp('password','Admin password','password'),'Unlock'))}</div>`;if(!adm)return'';
 return `<div class="grid">${box('Users',`<div class="big">${adm.stats.users}</div>`)}${box('Transactions',`<div class="big">${adm.stats.tx}</div>`)}${box('Total demo balance',`<div class="big">${inr(adm.stats.balance)}</div>`)}</div><div class="grid">
 ${box('Controls',`<button data-admin="maintenance" data-on="${adm.maintenance?'':1}">Maintenance ${adm.maintenance?'OFF':'ON'} karo</button><br><br>${form('announce','<input name="message" placeholder="Announcement (khali = hatao)">','Publish')}`)}
 ${box('Customers',adm.users.map(u=>`<div class="item"><span>${esc(u.name)}<br><small>${esc(u.acct)} · ${inr(u.balance)}</small></span><button data-admin="block" data-id="${u.id}">${u.blocked?'Unblock':'Block'}</button></div>`).join('')||'Koi nahi')}
 ${box('Support tickets',adm.tickets.map(t=>`<div><p><b>${esc(t.username)}</b>: ${esc(t.message)}</p>${t.reply?`<p class="plus">↳ ${esc(t.reply)}</p>`:form('reply',`<input type="hidden" name="id" value="${t.id}">`+inp('reply','Jawab'),'Reply')}<br></div>`).join('')||'Koi nahi')}
 ${box('Activity log',adm.logs.map(l=>`<div class="item"><span>${esc(l.actor)}: ${esc(l.action)}</span><small>${esc(l.created)}</small></div>`).join(''))}</div>`}};
const pages={
Home:()=>{const u=S.user,last=S.tx.slice(0,10).reverse(),max=Math.max(1,...last.map(t=>t.amount));const spent=S.tx.filter(t=>t.kind==='debit'&&t.category!=='Savings').reduce((a,t)=>a+t.amount,0);const saved=S.goals.reduce((a,g)=>a+g.saved,0);
 return `<div class="grid">${box('Namaste, '+esc(u.name),`<p class="mut">Demo balance</p><div class="big" id="bal" data-v="${u.balance}">${inr(u.balance)}</div>`)}<div>${card(u)}</div></div><div class="grid">${box('Activity (last 10)',`<div class="bars">${last.map(t=>`<i style="height:${Math.max(4,t.amount/max*100)}%" title="${inr(t.amount)}"></i>`).join('')}</div>`)}${box('✦ Smart Insight',`Kharch: <b>${inr(spent)}</b><br>Goals me bachat: <b>${inr(saved)}</b><br><br>${saved?'Badhiya, bachat chal rahi hai!':'Ek goal banao aur bachat shuru karo.'}`)}${box('Recent',txList(S.tx.slice(0,5)))}</div>`},
'Move Money':()=>`<div class="grid">${box('Deposit',form('deposit',amt,'Deposit'))}${box('Withdraw',form('withdraw',amt,'Withdraw'))}${box('Transfer',form('transfer',inp('to','Receiver account (NX...)')+amt,'Send ⚡'))}${box('Pay bill (demo)',form('bill','<select name="bill"><option>Electricity<option>Mobile<option>Water<option>Internet<option>Gas</select>'+amt,'Pay'))}</div>`,
Card:()=>`${card(S.user)}<div class="row center"><button data-card="freeze">${S.user.frozen?'Unfreeze':'❄ Freeze'}</button><button class="ghost" data-card="copy">Copy account no.</button></div><div class="row center">${['aurora','solar','nebula','matrix'].map(t=>`<button class="ghost" data-theme="${t}">${t}</button>`).join('')}</div>`,
Goals:()=>`<div class="grid">${box('Naya goal',form('goal',inp('title','Jaise: Naya phone','text','maxlength="30"')+amt,'Banao'))}${S.goals.map(g=>{const p=Math.min(100,Math.round(g.saved/g.target*100));return box(esc(g.title),`<div class="ring" style="--p:${p}"><span>${p}%</span></div><p class="mut">${inr(g.saved)} / ${inr(g.target)}</p>`+form('save',`<input type="hidden" name="id" value="${g.id}">`+amt,'Add')+`<br><button class="ghost" data-del="${g.id}">Close goal (paisa wapas)</button>`)}).join('')}</div>`,
History:()=>`<div class="glass"><div class="row"><input id="search" placeholder="Search..."><a class="btn" href="/api/statement.csv">Download CSV</a><button class="ghost" data-print="1">Print / PDF</button></div><div id="list">${txList(S.tx)}</div></div>`,
Tools:()=>`<div class="grid">${box('EMI calculator',form('emi',inp('p','Loan ₹','number','min="1"')+inp('r','Byaj % saal','number','min="0" step="0.1"')+inp('n','Mahine','number','min="1" max="480"'),'Calculate')+'<h2 id="emiOut"></h2>')}${box('SIP estimate',form('sip',inp('p','Har mahine ₹','number','min="1"')+inp('r','Return % saal (andaza)','number','min="0" max="30" step="0.1"')+inp('n','Saal','number','min="1" max="40"'),'Calculate')+'<h2 id="sipOut"></h2><small class="mut">Sirf andaza, guarantee nahi.</small>')}</div>`,
Support:()=>`<div class="grid">${box('Ticket bhejo',form('ticket','<textarea name="message" rows="4" minlength="5" maxlength="500" placeholder="Problem likho" required></textarea>','Send'))}${box('Mere tickets',S.tickets.map(t=>`<p>${esc(t.message)}</p><p class="plus">${t.reply?'↳ '+esc(t.reply):'⏳ Pending'}</p><br>`).join('')||'Koi ticket nahi')}</div>`,
Settings:()=>`<div class="grid">${box('Password badlo',form('password',inp('old','Purana','password')+inp('new','Naya (8+)','password','minlength="8"'),'Update'))}${box('Theme','<button data-light="1">🌓 Light / Dark</button>')}</div>`};
function render(){
  $('#announce').hidden=!S.announcement;$('#announce').textContent='📢 '+S.announcement;
  $('#topnav').innerHTML=(S.user?'<button class="ghost" data-out="1">Logout</button> ':'')+(S.admin?'<button class="ghost" data-out="1">Admin logout</button> ':'')+'<button class="ghost" data-go="admin">Admin</button>';
  app.innerHTML=S.maintenance&&view!=='admin'?'<div class="hero"><h1>Upgrading…</h1><p>Maintenance chal raha hai.</p></div>':views[view]()}
document.addEventListener('submit',async e=>{
  e.preventDefault();const f=e.target,d=Object.fromEntries(new FormData(f)),k=f.dataset.f;
  if(f.id==='chatf'){const add=(c,t)=>{const p=document.createElement('p');p.className=c;p.textContent=t;$('#msgs').append(p);p.scrollIntoView();return p};add('me',d.message);f.reset();const w=add('bot','✦ soch raha hoon…');try{w.textContent=(await api('/api/chat',d)).reply}catch(x){w.textContent=x.message}w.scrollIntoView();return}
  if(k==='emi'){const r=d.r/1200,n=+d.n,v=r?d.p*r*(1+r)**n/((1+r)**n-1):d.p/n;$('#emiOut').textContent='EMI '+inr(v*100);return}
  if(k==='sip'){const r=d.r/1200,n=d.n*12,v=r?d.p*((1+r)**n-1)/r*(1+r):d.p*n;$('#sipOut').textContent='≈ '+inr(v*100);return}
  if(['deposit','withdraw','transfer','bill'].includes(k)){if(k==='transfer'&&!confirm(`₹${d.amount} bhejein ${d.to} ko?`))return;return act('/api/money/'+k,d)}
  if(k==='save')return act('/api/goal',d);
  if(k==='announce')return act('/api/admin/action',{action:k,...d});
  if(k==='reply')return act('/api/admin/action',{action:k,...d});
  if(k==='admin')return act('/api/admin/login',d,'Welcome admin');
  return act('/api/'+k,d)});
document.addEventListener('click',e=>{
  const b=e.target.closest('button,a.logo');if(!b)return;const d=b.dataset;
  if(d.go){view=d.go==='home'&&S.user?'dash':d.go;refresh().catch(x=>toast(x.message))}
  else if(d.tab){tab=d.tab;render()}
  else if(d.out){view='home';act('/api/logout',{},'Bye 👋')}
  else if(d.card==='freeze')act('/api/card',{frozen:!S.user.frozen});
  else if(d.card==='copy')navigator.clipboard.writeText(S.user.acct).then(()=>toast('Copied'));
  else if(d.theme)act('/api/card',{theme:d.theme});
  else if(d.del){if(confirm('Goal band karein?'))act('/api/goal',{id:d.del,delete:true})}
  else if(d.admin)act('/api/admin/action',{action:d.admin,id:d.id,on:!!d.on});
  else if(d.print)print();
  else if(d.light){document.body.classList.toggle('light');try{localStorage.light=document.body.classList.contains('light')?1:''}catch{}}
  else if(b.id==='orb'||b.id==='chatx')$('#chat').hidden=!$('#chat').hidden;
  else if(b.id==='mic'){const R=window.SpeechRecognition||window.webkitSpeechRecognition;if(!R)return toast('Is browser me voice nahi hai');const r=new R();r.lang='hi-IN';r.onresult=x=>$('#chatf input').value=x.results[0][0].transcript;r.start()}});
document.addEventListener('input',e=>{if(e.target.id==='search'){const s=e.target.value.toLowerCase();$('#list').innerHTML=txList(S.tx.filter(t=>(t.note+t.category+t.created).toLowerCase().includes(s)))}});
// 3D card tilt
document.addEventListener('pointermove',e=>{const c=e.target.closest('.card');document.querySelectorAll('.card').forEach(x=>{if(x!==c)x.style.transform=''});if(c){const r=c.getBoundingClientRect();c.style.transform=`perspective(700px) rotateY(${((e.clientX-r.left)/r.width-.5)*22}deg) rotateX(${-((e.clientY-r.top)/r.height-.5)*22}deg)`}});
// starfield
const cv=$('#space'),x=cv.getContext('2d');let stars=[];
function size(){cv.width=innerWidth;cv.height=innerHeight;stars=Array.from({length:Math.min(90,innerWidth/10)},()=>({x:Math.random()*cv.width,y:Math.random()*cv.height,v:.15+Math.random()*.5,u:Math.random()-.5}))}
function draw(){x.clearRect(0,0,cv.width,cv.height);x.fillStyle='#21e6ff';for(const s of stars){s.y-=s.v;s.x+=s.u*.3;if(s.y<0)s.y=cv.height;x.fillRect(s.x,s.y,2,2)}
  x.strokeStyle='rgba(140,90,255,.25)';for(let i=0;i<stars.length;i++)for(let j=i+1;j<stars.length;j++){const a=stars[i],b=stars[j];if(Math.hypot(a.x-b.x,a.y-b.y)<90){x.beginPath();x.moveTo(a.x,a.y);x.lineTo(b.x,b.y);x.stroke()}}
  if(!matchMedia('(prefers-reduced-motion: reduce)').matches)requestAnimationFrame(draw)}
addEventListener('resize',size);size();draw();
try{if(localStorage.light)document.body.classList.add('light')}catch{}
refresh().catch(e=>toast(e.message));
