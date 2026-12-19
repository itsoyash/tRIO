import React,{useState,useEffect} from 'react'
import {createRoot} from 'react-dom/client'

const lang=Number(localStorage.getItem('psLang'))||0
const t=(en,ne,roman)=>[en,ne,roman][lang]||en
document.documentElement.lang=['en','ne','ne-Latn'][lang]
const money=n=>new Intl.NumberFormat(lang===1?'ne-NP':'en-IN',{style:'currency',currency:'NPR',maximumFractionDigits:2}).format(n/100)
const fields=f=>Object.fromEntries(new FormData(f))
const labels=[t('Stores','पसलहरू','Pasal'),t('Stock','मौज्दात','Stock'),t('Staff','कर्मचारी','Karmachari'),t('Password','पासवर्ड','Password')]
const save=t('Save','सुरक्षित गर्नुहोस्','Save')
const change=t('Change password','पासवर्ड बदल्नुहोस्','Password badalnuhos')
const reset=t('Reset password','पासवर्ड रिसेट','Password reset')
const empty=t('No records yet','विवरण छैन','Record chhaina')
const username=t('Username','प्रयोगकर्ता नाम','Username')
const newPass=t('New password · 12+ characters','नयाँ पासवर्ड · कम्तीमा १२ अक्षर','Naya password · 12+ akshar')
const embedded=parent!==window
const requestedTab=Number(new URLSearchParams(location.search).get('tab'))
const returnToShop=()=>{if(embedded)parent.location.reload();else location.replace('/')}
const roles=[
 ['cashier',t('Cashier · POS only','क्यासियर · बिक्री मात्र','Cashier · POS matra')],
 ['stock',t('Stock clerk · inventory only','भण्डार · मौज्दात मात्र','Stock · inventory matra')],
 ['manager',t('Manager · POS and stock','प्रबन्धक · बिक्री र मौज्दात','Manager · POS ra stock')]
]
function Role({value='cashier'}){
 return <label>{t('Access','पहुँच','Pahunch')}<select name="preset" defaultValue={value}>{roles.map(([id,title])=><option key={id} value={id}>{title}</option>)}</select></label>
}
let me
async function api(path,body){
 const r=await fetch('/api/'+path,{cache:'no-store',method:body?'POST':'GET',headers:{'X-Shop-Session':me?.context||'','Content-Type':'application/json'},body:body?JSON.stringify(body):undefined})
 if(r.status===401){returnToShop();throw Error()}
 if(!r.ok)throw Error(r.status===409?t('Refresh and check the username, SKU, unit and available quantity.','विवरण फेरि खोलेर नाम, कोड, एकाइ र परिमाण जाँच्नुहोस्।','Refresh garera username, SKU, unit ra stock hernuhos.'):
 r.status===403?t('Check your access, password or reset code.','अनुमति, पासवर्ड वा कोड जाँच्नुहोस्।','Access, password wa code jaanchnuhos.'):t('Could not complete the request. Check the details and retry.','विवरण जाँचेर फेरि प्रयास गर्नुहोस्।','Bibaran janchera feri prayas garnuhos.'))
 return r.json()
}
function Form({submit,children,title=save}){
 const [busy,set]=useState(false),[error,fail]=useState('')
 async function send(e){
  e.preventDefault()
  if(busy)return
  const f=e.currentTarget
  set(true);fail('')
  try{await submit(fields(f),f)}catch(err){fail(err.message)}finally{set(false)}
 }
 return <form onSubmit={send}>{children}{error&&<p role="alert" className="bad">{error}</p>}<button type="submit" className="gold" disabled={busy}>{busy?'…':title}</button></form>
}
function Password({recover=false}){
 return <section><h2>{recover?reset:change}</h2><div className="gap"/>
 <Form title={recover?reset:change} submit={async f=>{
  if(f.password!==f.repeat)throw Error(t('Passwords do not match','पासवर्ड मिलेन','Password milena'))
  if(recover)await api('auth',{mode:'recover',username:f.username,code:f.code.trim(),password:f.password})
  else await api('password',{current:f.current,password:f.password})
  returnToShop()
 }}>
 {recover?<><label>{username}<input required name="username" autoComplete="username"/></label>
 <label>{t('One-time recovery code','एकपटक प्रयोग गर्ने कोड','Recovery code')}<input required name="code" autoComplete="one-time-code"/></label>
 <small>{t('Use your saved code or ask the owner for a staff reset code. Recovery removes the Google link.','सुरक्षित कोड प्रयोग गर्नुहोस् वा धनीसँग माग्नुहोस्। गुगल लिंक हट्छ।','Save gareko code wa owner ko code prayog garnuhos. Google link hatchha.')}</small></>:<label>{t('Current password','अहिलेको पासवर्ड','Ahileko password')}<input type="password" autoComplete="current-password" name="current" required/></label>}
 {['password','repeat'].map((k,i)=><label key={k}>{i?t('Confirm new password','नयाँ पासवर्ड दोहोर्‍याउनुहोस्','Password feri lekhnu'):newPass}<input type="password" name={k} required minLength={12} maxLength={256} autoComplete="new-password"/></label>)}
 </Form><a className="gap" href={recover?'/':'/account'}>{recover?t('Sign in','प्रवेश','Sign in'):t('Get a recovery code','कोड लिनुहोस्','Code linuhos')}</a></section>
}
function Metrics({data}){
 const stats=[['Sales','बिक्री','Bikri','sales'],['Bills','बिल','Bill','bills'],['Units sold','बिकेको संख्या','Bike ko sankhya','units'],['Missed units','नपुगेको संख्या','Napugeko','missed'],['Retail value','बिक्री मूल्य','Bikri mulya','value'],['Products','सामान','Saman','products'],['Low stock','कम मौज्दात','Kam stock','low'],['Out of stock','सकिएको','Sakiyeko','out']]
 return <div className="metrics">{stats.map(([en,ne,ro,k])=>{
  const n=data.reduce((a,x)=>a+x[k],0)
  return <div key={k}><small>{t(en,ne,ro)}</small><b>{['sales','value'].includes(k)?money(n):n}</b></div>
 })}</div>
}
function Stores({stores,period,refresh}){
 const [error,fail]=useState('')
 async function select(body){
  try{await api('stores',body);returnToShop()}catch(e){fail(e.message)}
 }
 return <><section><div className="line"><h2>{t('All stores','सबै पसल','Sabai pasal')}</h2>
 <select aria-label="Period" value={period} onChange={e=>refresh(+e.target.value)}>{[1,7,30,90].map(n=><option key={n} value={n}>{n===1?t('Today','आज','Aaja'):t('Last '+n+' days','पछिल्ला '+n+' दिन',n+' din')}</option>)}</select></div>
 <Metrics data={stores}/><small>{t('Sales follow Nepal time and exclude voids. Stock shows current quantities.','बिक्री नेपाल समयअनुसार हो। रद्द बिल हटाइएका छन्। मौज्दात अहिलेको हो।','Bikri Nepal samay anusar ho. Radda bill bahek. Stock ahileko ho.')}</small></section>
 <details><summary>＋ {t('Add store','पसल थप्नुहोस्','Pasal thapnuhos')}</summary><Form title={t('Create and open','बनाएर खोल्नुहोस्','Banayera kholnu')} submit={f=>select({...f,action:'create'})}><label>{t('Store name','पसलको नाम','Pasal ko naam')}<input required maxLength={80} name="name"/></label></Form></details>
 {error&&<p role="alert">{error}</p>}
 <div className="grid">{stores.map(s=><article className={s.id===me.store_id?'active':''} key={s.id}><div className="line"><h3>{s.name}</h3>{s.id===me.store_id&&<span className="pill">{t('Current','हालको','Ahile')}</span>}</div>
 <progress aria-label={s.name} value={s.sales} max={Math.max(1,...stores.map(x=>x.sales))}/><Metrics data={[s]}/>
 <small>{t('Highest demand','बढी माग','Dherai maag')} · {s.top||'—'}</small>
 <button className="solid gap" onClick={()=>s.id===me.store_id?returnToShop():select({id:s.id})}>{t('Open store','पसल खोल्नुहोस्','Pasal kholnu')} →</button></article>)}</div></>
}
function Staff({stores,team,refresh}){
 const [code,setCode]=useState('')
 const issue=async id=>{
  if(!confirm(t('Sign this employee out and replace their password and Google link with a one-time reset code?','कर्मचारीलाई साइन आउट गरी पुरानो पासवर्ड र गुगल लिंक हटाएर कोड बनाउने?','Purano password ra Google link hataera reset code banaune?')))return
  try{setCode((await api('access',{action:'reset',id})).code)}catch(e){alert(e.message)}
 }
 return <><p className="policy">{t('Only owners can change prices, discount sales, void receipts or manage staff.','मूल्य परिवर्तन, छुट, बिल रद्द र कर्मचारी व्यवस्थापन धनीले मात्र गर्न सक्छन्।','Mulya badalne, chhut, bill radda ra staff herne adhikar dhanilai matra chha.')}</p><details><summary>＋ {t('Add staff','कर्मचारी थप्नुहोस्','Staff thapnu')}</summary>
 <Form submit={async(f,form)=>{await api('team',f);form.reset();await refresh()}}>
 <Role/>
 {['display_name','username','password'].map((k,i)=><label key={k}>{[t('Full name','पूरा नाम','Pura naam'),username,newPass][i]}<input required name={k} type={i===2?'password':'text'} minLength={[1,3,12][i]} maxLength={[80,64,256][i]} autoComplete={i===2?'new-password':'off'}/></label>)}</Form></details>
 {code&&<div className="notice" role="status">{t('Share privately once','निजी रूपमा दिनुहोस्','Niji rupma dinu')} <code>{code}</code> <button onClick={()=>setCode('')}>×</button></div>}
 {!team.length&&<section>{empty}</section>}<div className="grid">{team.map(x=><article key={x.id+x.store_id+x.enabled+x.can_sell+x.can_stock}>
 <div className="line"><h3>{x.display_name}</h3><small>@{x.username}</small></div><div className="gap"/>
 <Form submit={async f=>{await api('access',{id:x.id,store_id:f.store_id,enabled:!!f.enabled,can_sell:f.preset!=='stock',can_stock:f.preset!=='cashier'});await refresh()}}>
 <label>{t('Assigned store','तोकिएको पसल','Pasal')}<select name="store_id" defaultValue={x.store_id}>{stores.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
 <Role value={x.can_stock?(x.can_sell?'manager':'stock'):'cashier'}/>
 <label className="check"><input type="checkbox" name="enabled" defaultChecked={x.enabled}/>{t('Account enabled','खाता सक्रिय','Khata sakriya')}</label></Form>
 {x.enabled&&<button className="gap" onClick={()=>issue(x.id)}>{reset}</button>}</article>)}</div></>
}
function Stock({items,revision,history,stores,refresh}){
 const [q,search]=useState(''),[kind,setKind]=useState('receive'),[selected,choose]=useState(null)
 const branches=stores.filter(s=>s.id!==me.store_id)
 const shown=items.filter(x=>[x.name,x.sku,x.shelf].some(v=>v?.toLowerCase().includes(q.trim().toLowerCase())))
 return <><section><div className="line"><h2>{labels[1]} · {shown.length}</h2><input type="search" aria-label="Search inventory" placeholder={t('Name, SKU or shelf','नाम, कोड वा स्थान','Naam, SKU wa shelf')} value={q} onChange={e=>search(e.target.value)}/></div>
 {selected&&<div className="notice gap" key={selected.id}><div className="line"><h3>{selected.name} · {selected.stock} {selected.unit}</h3><button onClick={()=>choose(null)} aria-label="Close">×</button></div>
 <Form submit={async f=>{await api('move',{...f,id:selected.id,revision,kind,quantity:Number(f.quantity)});choose(null);await refresh()}}>
 <label>{t('Action','कार्य','Kaam')}<select value={kind} onChange={e=>setKind(e.target.value)}><option value="receive">{t('Receive stock','मौज्दात थप','Stock thapnu')}</option><option value="remove">{t('Remove stock','मौज्दात घटाउ','Stock ghataunu')}</option>{branches.length>0&&<option value="transfer">{t('Transfer','स्थानान्तरण','Transfer')}</option>}</select></label>
 {kind==='transfer'&&<label>{t('Destination · same SKU and unit required','गन्तव्य · उही कोड र एकाइ चाहिन्छ','Arko pasal · ustai SKU ra unit')}<select name="destination" required>{branches.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label>}
 <label>{t('Quantity','परिमाण','Pariman')}<input name="quantity" required type="number" min="1" max={kind==='receive'?undefined:selected.stock} step="1"/></label>
 <label>{t('Reason or reference','कारण वा सन्दर्भ','Karan')}<input name="reason" required maxLength="80"/></label></Form></div>}
 <div className="scroll gap"><table><thead><tr>{[t('Product','सामान','Saman'),labels[1],t('Shelf','स्थान','Thau'),t('Price','मूल्य','Mulya')].map(v=><th key={v}>{v}</th>)}</tr></thead>
 <tbody>{shown.map(x=><tr key={x.id}><td><button onClick={()=>{choose(x);setKind('receive');window.scrollTo(0,0)}}>{x.name}</button><small>{x.sku}</small></td><td className={x.stock<=(x.minimum||0)?'bad':''}>{x.stock} {x.unit}</td><td>{x.shelf}</td><td>{money(Math.round(x.price*100))}</td></tr>)}</tbody></table></div>
 {!shown.length&&<p>{empty}</p>}</section>
 <section><h2>{t('Recent stock movements','मौज्दात थपघट','Stock thapghat')}</h2>
 {!history.length&&<p>{empty}</p>}
 {history.map((h,i)=><div key={i} className="line gap"><div><b>{h.item} · {h.delta>0?'+':''}{h.delta}</b> {h.peer&&' · '+h.peer}<small>{h.reason} · {h.actor}</small></div><div>{t('Balance','बाँकी','Baki')} {h.balance}<small>{new Date(h.time).toLocaleString(undefined,{timeZone:'Asia/Kathmandu'})}</small></div></div>)}</section></>
}
function App(){
 const [data,load]=useState(null),[team,setTeam]=useState([]),[tab,open]=useState(null),[days,period]=useState(7),[error,fail]=useState(''),[busy,set]=useState(false)
 const owner=me?.role==='owner'
 async function refresh(n=days){
  if(busy)return
  set(true);fail('')
  try{
   const current=embedded?parent.shopSession():await api('session')
   if(me&&current.context!==me.context){returnToShop();return}
   me=current
   const [result,staff]=await Promise.all([api('stores?days='+n),me.role==='owner'?api('access'):[]])
   setTeam(staff)
   period(n);load(result);open(old=>old??(me.role==='owner'?([1,2].includes(requestedTab)?requestedTab:0):me.can_stock?1:3))
  }catch(e){fail(e.message)}finally{set(false)}
 }
 useEffect(()=>{refresh()},[])
 if(!data)return <section>{error||'Pasal Sathi…'} {error&&<a target="_top" href="/account">{t('Account','खाता','Khata')}</a>}</section>
 const active=data.stores.find(s=>s.id===me.store_id)
 return <>{!embedded&&<header><div><small>Pasal Sathi / {me.display_name}</small><h1>{active.name}</h1></div><div className="tools">
 {(owner||me.can_sell)&&<a href="/">{t('Open store','पसल खोल्नुहोस्','Pasal kholnu')} →</a>}<a target="_top" href="/account">{t('My account','मेरो खाता','Mero khata')}</a></div></header>}
 <nav>{labels.map((l,i)=>(i===3?!me.google_only:owner||i===1&&me.can_stock)&&<button key={i} aria-current={tab===i?'page':undefined} onClick={()=>open(i)}>{l}</button>)}
 <button disabled={busy} onClick={()=>refresh()}>{busy?'…':'↻ '+t('Refresh','ताजा','Refresh')}</button></nav>
 {error&&<p role="alert" className="notice bad">{error}</p>}
 <main key={tab}>{tab===0&&owner&&<Stores stores={data.stores} period={days} refresh={refresh}/>}
 {tab===1&&<Stock key={data.revision} {...data} refresh={refresh}/>}
 {tab===2&&owner&&<Staff stores={data.stores} team={team} refresh={refresh}/>}
 {tab===3&&!me.google_only&&<Password/>}</main></>
}
createRoot(document.getElementById('root')).render(location.pathname==='/reset'?<Password recover/>:<App/>)
