const $=(s,e=document)=>e.querySelector(s), app=$('#app');
let S={}, tab='My Account', view='home', adm=null, mkt=null, svc=null;
const THEMES=['heritage','luxury','infinity','elite','diamond','platinum'];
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
async function loadMarket(){try{mkt=await api('/api/market')}catch{mkt={fx:{},metals:{}}}if(view==='dash'&&tab==='My Account')render()}
async function act(url,data,msg='Ho gaya ✔'){try{await api(url,data);toast(msg);await refresh()}catch(e){toast(e.message)}}
const form=(id,inner,btn)=>`<form data-f="${id}">${inner}<button>${btn}</button></form>`;
const inp=(n,p,t='text',x='')=>`<input name="${n}" type="${t}" placeholder="${p}" required ${x}>`;
const amt=inp('amount','Amount ₹','number','min="0.01" step="0.01"');
const box=(h,b)=>`<div class="glass"><h3>${h}</h3><br>${b}</div>`;
const card=(u)=>`<div class="card ${esc(u.theme)} ${u.frozen?'frozen':''}" id="card"><div class="row"><b>NEXA 2050</b><span>ROYAL ${esc(u.theme).toUpperCase()} ${u.frozen?'❄ FROZEN':''}</span></div><i class="chip"></i><div class="num">${esc(u.card).replace(/(.{4})/g,'$1 ')}</div><div class="row between"><span>${esc(u.name)}<br><small>${esc(u.acct)}</small></span><b>DEMO ONLY</b></div></div>`;
const txList=l=>l.map(t=>`<div class="item"><div><b>${esc(t.note)}</b><br><small class="mut">${esc(t.category)} · ${esc(t.created)}</small></div><b class="${t.kind==='credit'?'plus':'minus'}">${t.kind==='credit'?'+':'−'}${inr(t.amount)}</b></div>`).join('')||'<p class="mut">Kuch nahi mila</p>';
const views={
home:()=>`<div class="hero"><div class="orb3d"><i></i><i></i><i></i></div><h1>Banking from<br>the year 2050</h1><p>AI help, holo cards aur smart goals. Sab kuch demo paise se.</p><div class="row center"><button data-go="signup">Account banao</button><button class="ghost" data-go="login">Sign in</button></div>${card({acct:'NX20502050',card:'0000205020502050',name:'FUTURE CITIZEN',theme:'heritage'})}</div><div class="grid">${box('✦ AI Support','Neeche wale orb se kabhi bhi sawaal poochho.')}${box('⚡ Instant Transfer','Demo paisa ek second me bhejo.')}${box('◎ Smart Goals','Bachat ko progress rings me dekho.')}${box('❄ Card Control','Ek tap me freeze, chhah royal themes.')}</div><div class="marquee"><div>${'✦ ROYAL CARDS ✦ AI ASSISTANT ✦ LIVE RATES ✦ SMART GOALS ✦ PIN TRANSFER ✦ QR ACCOUNT '.repeat(2)}</div></div>`,
signup:()=>`<div class="grid">${box('Naya demo account',form('signup',inp('name','Poora naam')+inp('username','Username')+inp('password','Naya password (8+)','password','minlength="8"')+inp('pin','4-digit transfer PIN','password','inputmode="numeric" pattern="[0-9]{4}" maxlength="4"')+`<label class="mut">Royal card chuno</label><select name="theme">${THEMES.map(t=>`<option value="${t}">Royal ${t}</option>`).join('')}</select>`,'Create →'))}</div>`,
login:()=>`<div class="grid">${box('Sign in',form('login',inp('username','Username')+inp('password','Password','password'),'Enter →'))}${box('Password bhool gaye?',form('forgot',inp('username','Username')+inp('code','Recovery code')+inp('password','Naya password (8+)','password','minlength="8"'),'Reset'))}</div>`,
dash:()=>{const tabs=['My Account','Explore Services','History','Move Money','Card','Goals','Tools','Support','Settings'];return `<div class="tabs">${tabs.map(t=>`<button data-tab="${t}" class="${t===tab?'on':''}">${t}</button>`).join('')}</div><div class="page">${pages[tab]()}</div>`},
admin:()=>{if(!S.admin)return `<div class="grid">${box('Admin',form('admin',inp('password','Admin password','password'),'Unlock'))}</div>`;if(!adm)return'';
 const tg=(k,label,on)=>`<button class="ghost" data-toggle="${k}" data-on="${on?'':1}">${label}: ${on?'ON':'OFF'}</button>`;const f=adm.flags;
 return `<div class="grid">${box('Users',`<div class="big">${adm.stats.users}</div>`)}${box('Online abhi',`<div class="big">${adm.users.filter(u=>u.online).length}</div>`)}${box('Transactions',`<div class="big">${adm.stats.tx}</div>`)}${box('Total demo balance',`<div class="big">${inr(adm.stats.balance)}</div>`)}</div><div class="grid">
 ${box('Owner controls',`<div class="row">${tg('maintenance','Maintenance',f.maintenance)}${tg('signup_off','Signup band',f.signup_off)}${tg('login_off','Login band',f.login_off)}</div><br>${form('announce','<input name="message" placeholder="Announcement (khali = hatao)">','Publish')}<br><a class="btn" href="/api/admin/backup">Backup download</a>`)}
 ${box('Admin card + demo paisa bhejo',card({acct:'ADMIN',card:'0000000000002704',name:'NEXA OWNER',theme:'platinum'})+form('send',inp('to','Customer account (NX...)')+amt,'Send'))}
 ${box('AI ko sikhao',form('teach',inp('question','Sawaal')+inp('answer','Sahi jawab'),'Sikhao')+adm.knowledge.map(k=>`<div class="item"><span><b>${esc(k.question)}</b><br>${esc(k.answer)}</span><button data-forget="${k.id}">✕</button></div>`).join(''))}
 ${box('Customers',adm.users.map(u=>`<div class="item"><span>${u.online?'🟢':'⚪'} ${esc(u.name)}<br><small>${esc(u.acct)} · ${inr(u.balance)}</small></span><button data-admin="block" data-id="${u.id}">${u.blocked?'Unblock':'Block'}</button></div>`).join('')||'Koi nahi')}
 ${box('Support tickets',adm.tickets.map(t=>`<div><p><b>${esc(t.username)}</b>: ${esc(t.message)}</p>${t.reply?`<p class="plus">↳ ${esc(t.reply)}</p>`:form('reply',`<input type="hidden" name="id" value="${t.id}">`+inp('reply','Jawab'),'Reply')}<br></div>`).join('')||'Koi nahi')}
 ${box('Login / activity history',adm.logs.map(l=>`<div class="item"><span>${esc(l.actor)}: ${esc(l.action)}</span><small>${esc(l.created)}</small></div>`).join(''))}</div>`}};
const pages={
'My Account':()=>{const u=S.user,last=S.tx.slice(0,10).reverse(),max=Math.max(1,...last.map(t=>t.amount));
 const sum=k=>S.tx.filter(t=>t.kind===k).reduce((a,t)=>a+t.amount,0),cr=sum('credit'),dr=sum('debit'),saved=S.goals.reduce((a,g)=>a+g.saved,0);
 const ring=(v,l)=>`<div><div class="ring" style="--p:${v}"><span>${v}%</span></div><small class="mut">${l}</small></div>`;
 const pct=(a,b)=>b?Math.min(100,Math.round(a/b*100)):0;
 if(!mkt){mkt={fx:{},metals:{},loading:1};loadMarket()}
 const rows=(o,f)=>Object.entries(o).map(([k,v])=>`<div class="item"><span>${f(k)}</span><b>${inr(v*100)}</b></div>`).join('')||`<p class="mut">${mkt.loading?'Loading…':'Rates abhi nahi mile'}</p>`;
 return `<div class="grid">${box('Namaste, '+esc(u.name),`<p class="mut">Demo balance</p><div class="big" data-v="${u.balance}">${inr(u.balance)}</div><p class="mut">${esc(u.acct)}</p>`)}<div>${card(u)}</div></div>
 <div class="grid">${box('Account insights',`<div class="rings">${ring(pct(dr,cr),'Kharch')}${ring(pct(saved,u.balance+saved),'Bachat')}${ring(pct(cr,cr+dr),'Credit share')}</div>`)}
 ${box('Activity (last 10)',`<div class="bars">${last.map(t=>`<i style="height:${Math.max(4,t.amount/max*100)}%" title="${inr(t.amount)}"></i>`).join('')}</div>`)}
 ${box('◈ Metal rates',rows(mkt.metals,k=>k)+'<small class="mut">Andaza spot rate, dukaan ka rate alag hoga.</small>')}
 ${box('◎ Currency → INR',rows(mkt.fx,k=>'1 '+k)+'<small class="mut"><a href="https://www.exchangerate-api.com">Rates by Exchange Rate API</a></small>')}
 ${box('Account QR','<img class="qr" src="/api/qr.svg" alt="Account QR">')}${box('Recent',txList(S.tx.slice(0,5)))}</div>`},
'Explore Services':()=>{const list=[['💸','Instant Transfer','Move Money','PIN se demo paisa bhejo.'],['💳','Royal Cards','Card','Chhah royal themes aur freeze.'],['🎯','Smart Goals','Goals','Bachat ke target banao.'],['🧮','EMI & SIP','Tools','Loan aur investment ka andaza.'],['🧾','Bill Pay','Move Money','Demo bijli, mobile, paani bills.'],['📊','Statements','History','CSV aur PDF download.'],['🤖','AI + Support','Support','AI se poochho ya ticket bhejo.'],['🔐','Security','Settings','Password aur theme.']];
 if(svc!==null){const s=list[svc];return `<button class="ghost" data-back="1">← Sab services</button><div class="glass" style="margin-top:14px;text-align:center"><div class="icon">${s[0]}</div><h2>${s[1]}</h2><p class="mut">${s[3]}</p><br><button data-tab="${s[2]}">Kholo →</button></div>`}
 return `<div class="grid">${list.map((s,i)=>`<div class="glass service" data-svc="${i}"><div class="icon">${s[0]}</div><h3>${s[1]}</h3><p class="mut">${s[3]}</p></div>`).join('')}</div>`},
'Move Money':()=>`<div class="grid">${box('Deposit',form('deposit',amt,'Deposit'))}${box('Withdraw',form('withdraw',amt,'Withdraw'))}${box('Transfer',form('transfer',inp('to','Receiver account (NX...)')+amt+inp('pin','Aapka 4-digit PIN','password','inputmode="numeric" maxlength="4"'),'Send ⚡'))}${box('Pay bill (demo)',form('bill','<select name="bill"><option>Electricity<option>Mobile<option>Water<option>Internet<option>Gas</select>'+amt,'Pay'))}</div>`,
Card:()=>`${card(S.user)}<div class="row center"><button data-card="freeze">${S.user.frozen?'Unfreeze':'❄ Freeze'}</button><button class="ghost" data-card="copy">Copy account no.</button></div><div class="row center">${THEMES.map(t=>`<button class="ghost" data-theme="${t}">${t}</button>`).join('')}</div>`,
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
  if(f.id==='chatf'){const add=(c,t)=>{const p=document.createElement('p');p.className=c;p.textContent=t;$('#msgs').append(p);p.scrollIntoView();return p};d.lang=$('#lang').value;add('me',d.message);f.reset();const w=add('bot','✦ soch raha hoon…');try{const r=await api('/api/chat',d);w.textContent=r.reply;if(r.escalate&&S.user){const b=document.createElement('button');b.textContent='Owner ko bhejo';b.onclick=()=>{b.remove();act('/api/ticket',{message:'AI chat: '+d.message},'Owner ko bhej diya')};$('#msgs').append(b)}}catch(x){w.textContent=x.message}w.scrollIntoView();return}
  if(k==='emi'){const r=d.r/1200,n=+d.n,v=r?d.p*r*(1+r)**n/((1+r)**n-1):d.p/n;$('#emiOut').textContent='EMI '+inr(v*100);return}
  if(k==='sip'){const r=d.r/1200,n=d.n*12,v=r?d.p*((1+r)**n-1)/r*(1+r):d.p*n;$('#sipOut').textContent='≈ '+inr(v*100);return}
  if(['deposit','withdraw','transfer','bill'].includes(k)){if(k==='transfer'&&!confirm(`₹${d.amount} bhejein ${d.to} ko?`))return;return act('/api/money/'+k,d)}
  if(k==='save')return act('/api/goal',d);
  if(k==='teach'||k==='send')return act('/api/admin/action',{action:k,...d});
  if(k==='signup'){try{const r=await api('/api/signup',d);await refresh();alert('Recovery code: '+r.recovery+'\n\nIse likh lo. Password bhoolne par yahi kaam aayega. Dobara nahi dikhega.')}catch(x){toast(x.message)}return}
  if(k==='forgot')return act('/api/forgot',d,'Password badal gaya. Ab sign in karo.');
  if(k==='announce')return act('/api/admin/action',{action:k,...d});
  if(k==='reply')return act('/api/admin/action',{action:k,...d});
  if(k==='admin')return act('/api/admin/login',d,'Welcome admin');
  return act('/api/'+k,d)});
document.addEventListener('click',e=>{
  const sv=e.target.closest('[data-svc]');if(sv){svc=+sv.dataset.svc;render();return}
  const b=e.target.closest('button,a.logo');if(!b)return;const d=b.dataset;
  if(d.go){view=d.go==='home'&&S.user?'dash':d.go;refresh().catch(x=>toast(x.message))}
  else if(d.tab){tab=d.tab;svc=null;render()}
  else if(d.back){svc=null;render()}
  else if(d.toggle)act('/api/admin/action',{action:'toggle',key:d.toggle,on:!!d.on});
  else if(d.forget)act('/api/admin/action',{action:'forget',id:d.forget});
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
// live refresh every 4s; never redraw over something being typed
setInterval(async()=>{if(document.hidden||view!=='dash')return;try{const n=await api('/api/state');const changed=JSON.stringify(n)!==JSON.stringify(S);if(!changed)return;S=n;if(!S.user){view='home';return render()}
 const busy=[...app.querySelectorAll('input,textarea')].some(i=>i.value&&i.type!=='hidden'||i===document.activeElement);if(!busy)render()}catch{}},4000);
// click ripple, magnetic buttons, cursor glow
document.addEventListener('pointerdown',e=>{const s=document.createElement('span');s.className='ripple';s.style.left=e.clientX+'px';s.style.top=e.clientY+'px';document.body.append(s);setTimeout(()=>s.remove(),700)});
document.addEventListener('pointermove',e=>{const g=$('#glow');g.style.transform=`translate(${e.clientX}px,${e.clientY}px)`});
// 3D card tilt
document.addEventListener('pointermove',e=>{const c=e.target.closest('.card');document.querySelectorAll('.card').forEach(x=>{if(x!==c)x.style.transform=''});if(c){const r=c.getBoundingClientRect();c.style.transform=`perspective(700px) rotateY(${((e.clientX-r.left)/r.width-.5)*22}deg) rotateX(${-((e.clientY-r.top)/r.height-.5)*22}deg)`}});
// 3D particle galaxy
const cv=$('#space'),x=cv.getContext('2d'),calm=matchMedia('(prefers-reduced-motion: reduce)').matches;let stars=[],mx=0,my=0;
function size(){cv.width=innerWidth;cv.height=innerHeight;stars=Array.from({length:innerWidth<600?220:450},(_,i)=>{const r=Math.random()**.6,a=(i%3)*2.094+r*5+Math.random()*.7;return{x:Math.cos(a)*r,y:(Math.random()-.5)*.18*(1-r),z:Math.sin(a)*r,h:185+r*100}})}
function draw(t=0){x.clearRect(0,0,cv.width,cv.height);const a=t/9000+mx,tilt=.55+my,R=Math.max(cv.width,cv.height)*.65;
 for(const s of stars){const X=s.x*Math.cos(a)-s.z*Math.sin(a),Z=s.x*Math.sin(a)+s.z*Math.cos(a),Y=s.y*Math.cos(tilt)-Z*Math.sin(tilt),D=s.y*Math.sin(tilt)+Z*Math.cos(tilt),p=1.6/(1.9+D);
  x.fillStyle=`hsla(${s.h},100%,68%,${Math.min(1,p*.7)})`;x.beginPath();x.arc(cv.width/2+X*R*p,cv.height*.42+Y*R*p,p*1.5,0,7);x.fill()}
 if(!calm)requestAnimationFrame(draw)}
addEventListener('pointermove',e=>{mx=(e.clientX/innerWidth-.5)*.5;my=(e.clientY/innerHeight-.5)*.25});
addEventListener('resize',size);size();draw();
try{if(localStorage.light)document.body.classList.add('light')}catch{}
refresh().catch(e=>toast(e.message));
