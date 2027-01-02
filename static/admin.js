const $=s=>document.querySelector(s),app=$('#app');let D=null,view='Overview',find='',shown=null,last='';
const OWNER=location.pathname.startsWith('/owner'),ROLE=OWNER?'OWNER':'ADMIN';if(OWNER)document.title='NEXA Owner';
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const inr=p=>'₹'+(p/100).toLocaleString('en-IN',{maximumFractionDigits:2});
async function api(url,data){const r=await fetch(url,data?{method:'POST',headers:{'Content-Type':'application/json','X-Nexa':'1'},body:JSON.stringify(data)}:{});const j=await r.json().catch(()=>({}));if(!r.ok){const e=Error(j.error||j.message||'Something went wrong');e.status=r.status;throw e}return j}
let tm;function toast(m){$('#toast').textContent=m;$('#toast').className='on';clearTimeout(tm);tm=setTimeout(()=>$('#toast').className='',3000)}
const pane=(label,body,cls='')=>`<section class="g pane ${cls}"><div class="lbl">${label}</div>${body}</section>`;
const none='<small>Nothing here yet.</small>';
function brief(){const open=D.tickets.filter(t=>!t.reply).length,big=D.tx.filter(t=>Math.abs(t.amount)>=10000000).length,bl=D.users.filter(u=>u.blocked).length,out=[];
out.push(open?`${open} support ticket(s) are waiting for a reply.`:'All support tickets are answered.');if(big)out.push(`${big} recent transaction(s) are ₹1,00,000 or more. Please review them.`);if(bl)out.push(`${bl} account(s) are blocked.`);if(D.flags.maintenance)out.push('Maintenance mode is ON, so customers cannot use the site.');return out.join(' ')}
const txRows=list=>list.map(t=>`<div class="row"><div>${esc(t.username)}<small>${esc(t.category)} · ${esc(t.note)} · ${esc(t.created)}</small></div><b class="${['credit','deposit'].includes(t.kind)?'ok':''}">${inr(Math.abs(t.amount))}<small>${esc(t.kind)}</small></b></div>`).join('')||none;
const userRows=()=>D.users.filter(u=>(u.name+u.username+u.code+u.email).toLowerCase().includes(find.toLowerCase())).map(u=>`<div class="row"><div>${esc(u.name)} <span class="pill ${u.online?'ok':''}">${u.online?'online':'offline'}</span> ${u.blocked?'<span class="pill bad">blocked</span>':''}${u.admin_freeze?'<span class="pill bad">frozen</span>':''}<small>@${esc(u.username)} · ${esc(u.email)} · code ${esc(u.code)} · ${inr(u.balance)}</small><small>Card ${esc(u.card)}</small></div><button class="b o" data-freeze="${u.id}">${u.admin_freeze?'Unfreeze':'Freeze'}</button><button class="b o" data-block="${u.id}">${u.blocked?'Unblock':'Block'}</button></div>`).join('')||none;
let aiNote='';
const views={
Overview(){const days={};D.tx.forEach(t=>{const d=t.created.slice(5,10);days[d]=(days[d]||0)+1});const ks=Object.keys(days).sort().slice(-7),mx=Math.max(1,...ks.map(k=>days[k]));
return `<div class="cols">${[['Customers',D.stats.users],['Online now',D.users.filter(u=>u.online).length],['Transactions',D.stats.tx],['Total demo balance',inr(D.stats.balance)]].map(x=>pane(x[0],`<div class="big">${x[1]}</div>`)).join('')}</div>
<section class="g pane ai"><div class="orb"></div><div><div class="lbl">Smart summary</div>${esc(brief())}</div></section>${pane('Activity, last days (latest 100 transactions)',ks.length?`<div class="bars">${ks.map(k=>`<div><i style="height:${days[k]/mx*110}px"></i>${esc(k)} · ${days[k]}</div>`).join('')}</div>`:none)}${pane('Latest transactions',txRows(D.tx.slice(0,6)))}`},
Customers(){return pane('Search','<input id="find" placeholder="Name, username or account" value="'+esc(find)+'">')+pane('Customers (latest 100)',`<div id="ul">${userRows()}</div>`)},
Transactions(){return pane('Latest 100',txRows(D.tx))},
Support(){return pane('Tickets (latest 50)',D.tickets.map(t=>`<div class="row"><div style="flex:1 1 100%">${esc(t.message)}<small>${esc(t.contact||'@'+t.username)} · ${esc(t.created)}</small>${t.reply?`<small class="ok">Replied: ${esc(t.reply)}</small>`:''}</div><form data-f="reply"><input type="hidden" name="id" value="${t.id}"><textarea name="reply" id="r${t.id}" rows="2" placeholder="Write a reply" required></textarea><button type="button" class="b o" data-suggest="${t.id}">AI suggest</button><button class="b">Send reply</button></form></div>`).join('')||none)},
Requests(){return pane('Service requests',D.requests.map(r=>`<div class="row"><div>${esc(r.service)} <span class="pill">${esc(r.status)}</span><small>@${esc(r.username)} · ${esc(r.details)} · ${esc(r.created)}</small></div><div><button class="b" data-req="${r.id}" data-s="approved">Approve</button> <button class="b o" data-req="${r.id}" data-s="rejected">Reject</button></div></div>`).join('')||none)},
'Send money'(){return pane('Send demo money to a customer',`<form data-f="send"><input name="to" placeholder="Receiver 4-digit code" required><input name="amount" type="number" min="1" step="0.01" placeholder="Amount ₹" required><button class="b">Send</button></form>`)+pane('Customers',D.users.map(u=>`<div class="row"><div>${esc(u.name)}<small>code ${esc(u.code)}</small></div></div>`).join('')||none)},
'Train AI'(){return pane('Full AI',`<p>${esc(aiNote||'Press the button to check that full AI is working.')}</p><button class="b" data-aitest="1">Test AI</button>`)+pane('Teach an answer',`<form data-f="teach"><input name="question" placeholder="Question" required><input name="answer" placeholder="Answer" required><button class="b">Teach</button></form>`)+pane('Taught answers',D.knowledge.map(k=>`<div class="row"><div>${esc(k.question)}<small>${esc(k.answer)}</small></div><button class="b o" data-forget="${k.id}">Remove</button></div>`).join('')||none)},
Controls(){return pane('Site switches',[['maintenance','Maintenance mode'],['signup_off','Stop new signups'],['login_off','Stop customer login']].map(([k,l])=>`<div class="row"><div>${l}</div><button class="sw ${D.flags[k]?'on':''}" data-toggle="${k}" aria-label="${l}" aria-pressed="${D.flags[k]}"></button></div>`).join(''))+pane('Announcement (leave empty to remove)',`<form data-f="announce"><input name="message" maxlength="200" value="${esc(D.announcement)}" placeholder="Message for all customers"><button class="b">Publish</button></form>`)+(D.me.role=='staff'?'':pane('Backup','<a class="b o" href="/api/admin/backup">Download backup (no passwords or PINs)</a>'))},
Logs(){return pane('Latest 60 events',D.logs.map(l=>`<div class="row"><div>${esc(l.actor)}<small>${esc(l.action)}</small></div><small>${esc(l.created)}</small></div>`).join('')||none)}};
if(OWNER){Object.assign(views,{
'Accounts & Security'(){const r=D.rep;
const customers=D.users.map(u=>`<div class="row"><div><b>${esc(u.name)}</b><small>@${esc(u.username)} · ${esc(u.email)} · account ${esc(u.acct)} · transfer code ${esc(u.code)}</small><small>Last activity: ${u.online?'Online now':'Offline'} · Balance ${inr(u.balance)} · ${u.blocked?'Blocked':'Active'} · ${u.admin_freeze?'Frozen':'Not frozen'}</small></div><button class="b o" data-resetcustomer="${u.id}" data-name="${esc(u.username)}">Reset password</button></div>`).join('')||none;
const admins=r.admins.map(a=>`<div class="row"><div><b>${esc(a.name)}</b><small>@${esc(a.userid)} · ${a.active?'Active':'Disabled'} · Created ${esc(a.created)} · Last login ${esc(a.last_login||'Never')}</small><small>Password: securely hashed · Reset/change events are recorded; original password is never stored in readable form.</small></div><button class="b o" data-adm="password" data-id="${a.id}" data-n="${esc(a.name)}">Set new password</button></div>`).join('')||none;
const ce=r.credential_events.map(e=>`<div class="row"><div>${esc(e.account_type)} · ${esc(e.account_label)}<small>${esc(e.event)} · by ${esc(e.actor)}</small></div><small>${esc(e.created)}</small></div>`).join('')||none;
const se=r.security_events.map(e=>`<div class="row"><div>${esc(e.username||'Unknown customer')}<small>${esc(e.event)} · ${esc(e.detail||'')}</small></div><small>${esc(e.created)}</small></div>`).join('')||none;
return pane('Customer accounts (latest 100)',customers)+pane('Admin accounts',admins)+pane('Credential history · no passwords stored',ce)+pane('Customer security activity',se)+pane('Main admin credential',`<p>The main admin password is managed through Render Environment as ADMIN_PASSWORD. It is not readable from the database or Owner Panel. Use the Render dashboard to rotate it.</p>`)
},
'Money report'(){const r=D.rep,days={};r.days.forEach(x=>{(days[x.day]??={credit:0,debit:0})[x.kind]=x.total});const ks=Object.keys(days).sort(),mx=Math.max(1,...ks.flatMap(k=>[days[k].credit,days[k].debit]));
return `<div class="cols">${[['Money held',inr(r.balance)],['Active accounts',r.users-r.blocked-r.frozen],['Frozen',r.frozen],['Blocked',r.blocked]].map(x=>pane(x[0],`<div class="big">${x[1]}</div>`)).join('')}</div>`
+pane('Money in and out, last 14 days',ks.length?`<div class="bars pair">${ks.map(k=>`<div><span><i style="height:${days[k].credit/mx*110}px" title="In ${inr(days[k].credit)}"></i><i class="out" style="height:${days[k].debit/mx*110}px" title="Out ${inr(days[k].debit)}"></i></span>${esc(k.slice(5))}</div>`).join('')}</div><small>Gold bar: money in. Green bar: money out.</small>`:none)
+pane('By category',r.cats.map(c=>`<div class="row"><div>${esc(c.category)}<small>${c.n} transaction(s)</small></div><b class="${c.kind=='credit'?'ok':''}">${inr(c.total)}<small>${c.kind=='credit'?'money in':'money out'}</small></b></div>`).join('')||none)
+pane('Top balances',r.top.map(u=>`<div class="row"><div>${esc(u.name)}<small>code ${esc(u.code)}</small></div><b>${inr(u.balance)}</b></div>`).join('')||none)},
'Admins'(){const r=D.rep,on=r.admins.filter(a=>a.active).length+(r.main_admin_off?0:1),
sw=(on,attr,l)=>`<button class="sw ${on?'on':''}" ${attr} aria-label="${l}" aria-pressed="${on}"></button>`;
return `<section class="g pane flow"><div><b>Owner</b><small>You</small></div><i>→</i><div><b>Admins</b><small>${r.admin_off?0:on} can log in</small></div><i>→</i><div><b>Customers</b><small>${r.users}</small></div></section>`
+pane('Add a new admin',`<form data-f="addadmin" autocomplete="off"><input name="name" placeholder="Admin name" minlength="2" maxlength="40" required><input name="userid" placeholder="User ID" autocapitalize="none" spellcheck="false" autocomplete="off" minlength="3" maxlength="20" required><input name="password" type="password" autocomplete="new-password" placeholder="Password (8+ characters)" minlength="8" maxlength="64" required><button type="button" class="b o" data-peek="1">Show</button><button class="b">Add admin</button></form><small>The new admin opens the Admin page and logs in with this user ID and password. Saved passwords cannot be viewed again, only changed.</small>`)
+pane('Your admins',r.admins.map(a=>`<div class="row"><div>${esc(a.name)} <span class="pill ${a.active?'ok':'bad'}">${a.active?'on':'off'}</span><small>User ID: ${esc(a.userid)} · ${a.last_login?'last login '+esc(a.last_login):'not logged in yet'}</small></div><div class="acts"><button class="b o" data-adm="toggle" data-id="${a.id}">${a.active?'Switch off':'Switch on'}</button><button class="b o" data-adm="password" data-id="${a.id}" data-n="${esc(a.name)}">New password</button><button class="b o" data-adm="delete" data-id="${a.id}" data-n="${esc(a.name)}">Delete</button></div></div>`).join('')||'<small>No admins added yet.</small>')
+pane('Access',`<div class="row"><div>Admin panel<small>When off, no admin can log in. Only the owner can.</small></div>${sw(!r.admin_off,'data-adminsw="1"','Admin panel')}</div><div class="row"><div>Main admin<small>The login that uses the server password (no user ID).</small></div>${sw(!r.main_admin_off,'data-mainsw="1"','Main admin')}</div>`)
+pane('Latest admin actions',r.logs.map(l=>`<div class="row"><div>${esc(l.action)}<small>${esc(l.actor)}</small></div><small>${esc(l.created)}</small></div>`).join('')||none)}});
const order=['Overview','Admins','Accounts & Security','Support','Money report'],all={...views};for(const k in views)delete views[k];for(const k of [...order,...Object.keys(all).filter(k=>!order.includes(k))])views[k]=all[k]}
const label=v=>OWNER&&v=='Support'?'Support requests':v;
function paint(){
if(!D){shown=null;app.innerHTML=`<section class="g login"><div class="orb"></div><div class="logo">NEXA</div><div class="sub">${ROLE} PORTAL · DEMO</div><form data-f="login">${OWNER?'':'<input name="userid" autocomplete="username" autocapitalize="none" spellcheck="false" placeholder="User ID (main admin: leave empty)">'}<input name="password" type="password" autocomplete="current-password" placeholder="${OWNER?'Owner password':'Password'}" required><button class="b">Unlock</button></form></section>`;return}
// entrance animations play only when the page changes, never on a refresh of the same page
app.classList.toggle('still',shown===view);shown=view;
const a=$('aside'),x=a?a.scrollLeft:0,y=a?a.scrollTop:0;
app.innerHTML=`<div class="shell"><aside class="g"><div class="logo">NEXA</div><div class="sub">${ROLE} · DEMO</div>${Object.keys(views).map(v=>`<button class="nv ${v==view?'on':''}" data-v="${v}">${label(v)}</button>`).join('')}<button class="nv out" data-out="1">Log out</button></aside><main><small>Signed in as ${esc(D.me.name)}</small><h1>${label(view)}</h1>${views[view]()}</main></div>`;
$('aside').scrollLeft=x;$('aside').scrollTop=y}
const typing=()=>['INPUT','TEXTAREA','SELECT'].includes(document.activeElement.tagName)||[...app.querySelectorAll('input:not([type=hidden]):not(#find),textarea')].some(e=>e.value!==e.defaultValue);
async function load(auto){let n=null;
try{n=await api('/api/admin/data');if(OWNER)n.rep=await api('/api/owner/report')}
catch(e){if(auto&&e.status!=403)return;n=null;if(e.status!=403||D)toast(e.message)}
const sig=JSON.stringify(n);
if(auto&&n&&(sig===last||typing()))return; // nothing new, or the person is typing: leave the screen alone
last=sig;D=n;paint()}
async function act(data,msg='Done'){try{await api('/api/admin/action',data);toast(msg);await load()}catch(e){toast(e.message);load(true)}}
async function owner(data,msg='Saved'){try{await api('/api/owner/admins',data);toast(msg);await load()}catch(e){toast(e.message)}}
app.addEventListener('submit',async e=>{e.preventDefault();const f=e.target,k=f.dataset.f,d=Object.fromEntries(new FormData(f));
if(k=='login'){try{await api(OWNER?'/api/owner/login':'/api/admin/login',d);await load()}catch(x){toast(x.message)}return}
if(k=='addadmin'){owner({action:'add',...d},'Admin added');return}
if(k=='send'&&!confirm(`Send ₹${d.amount} to ${d.to}?`))return;act({action:k,...d})});
app.addEventListener('input',e=>{if(e.target.id=='find'){find=e.target.value;$('#ul').innerHTML=userRows()}});
app.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;const d=b.dataset;
if(d.v){view=d.v;paint();scrollTo(0,0)}else if(d.out){try{await api('/api/logout',{})}catch(x){toast(x.message)}D=null;paint()}
else if(d.block){if(confirm(b.textContent+' this customer?'))act({action:'block',id:d.block})}else if(d.freeze)act({action:'freeze',id:d.freeze});else if(d.req)act({action:'request',id:d.req,status:d.s});else if(d.forget)act({action:'forget',id:d.forget})
else if(d.aitest){b.disabled=true;toast('Testing…');try{aiNote=(await api('/api/admin/aitest',{})).message}catch(x){aiNote=x.message}paint()}
else if(d.adminsw){try{await api('/api/owner/admin',{off:!D.rep.admin_off});toast('Saved');await load()}catch(x){toast(x.message)}}
else if(d.peek){const i=b.form.elements.password,hide=i.type=='text';i.type=hide?'password':'text';b.textContent=hide?'Show':'Hide'}
else if(d.mainsw)owner({action:'main',off:!D.rep.main_admin_off})
else if(d.resetcustomer){if(!confirm('Reset password for @'+d.name+'? A one-time temporary password will be shown once.'))return;try{const j=await api('/api/owner/admins',{action:'reset_customer',id:d.resetcustomer});alert('Temporary password for @'+j.username+'\n\n'+j.temporary_password+'\n\nShare securely and ask the customer to change it after login. It will not be shown again.');await load()}catch(x){toast(x.message)}}
else if(d.adm){const data={action:d.adm,id:d.id};
if(d.adm=='password'){const p=prompt('New password for '+d.n+' (8+ characters)');if(!p)return;data.password=p}
if(d.adm=='delete'&&!confirm('Delete admin '+d.n+'?'))return;owner(data)}
else if(d.toggle)act({action:'toggle',key:d.toggle,on:!D.flags[d.toggle]})
else if(d.suggest){try{const j=await api('/api/admin/suggest',{id:d.suggest});$('#r'+d.suggest).value=j.reply;toast(j.source+' reply ready. Check it, then send.')}catch(x){toast(x.message)}}});
// quietly check for new data every 8s; the screen is redrawn only when something changed
setInterval(()=>{if(D&&!document.hidden&&!typing())load(true)},8000);
load();
