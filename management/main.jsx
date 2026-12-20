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
 ['manager',t('Manager','प्रबन्धक','Manager')]
]
const rights=[
 ['can_sell',t('Use POS','बिक्री गर्न','POS chalaune')],
 ['can_stock',t('Manage stock & transfers','मौज्दात र स्थानान्तरण','Stock ra transfer')],
 ['price',t('Change prices','मूल्य बदल्न','Mulya badalne')],
 ['discount',t('Apply preset discounts','तोकिएको छुट दिन','Chhut dine')],
 ['rates',t('Set discount rates','छुट निर्धारण गर्न','Chhut tokne')],
 ['void',t('Void paid bills','बिल रद्द गर्न','Bill radda garne')]
]
const presets={cashier:['can_sell'],stock:['can_stock'],manager:['can_sell','can_stock','price','discount','rates']}
function Role({person,stores}){
 const [grants,set]=useState(()=>person?rights.filter(([k])=>person[k]||person.permissions[k]).map(([k])=>k):presets.cashier)
 const [home,assign]=useState(person?.store_id||me.store_id)
 const preset=Object.keys(presets).find(k=>grants.length===presets[k].length&&presets[k].every(x=>grants.includes(x)))||''
 function toggle(k){
  let next=grants.includes(k)?grants.filter(x=>x!==k):[...grants,k]
  if(!next.includes('can_sell'))next=next.filter(x=>x!=='discount'&&x!=='void')
  set(next)
 }
 return <><label>{t('Access template','पहुँचको प्रकार','Pahunch')}<select name="preset" value={preset} onChange={e=>set(presets[e.target.value])}>
 <option value="" disabled>{t('Custom','आफ्नै','Custom')}</option>{roles.map(([id,title])=><option key={id} value={id}>{title}</option>)}</select></label>
 <div className="rights">{rights.map(([k,title])=><label key={k} className="check"><input type="checkbox" name={k} checked={grants.includes(k)} onChange={()=>toggle(k)} disabled={['discount','void'].includes(k)&&!grants.includes('can_sell')}/>{title}</label>)}</div>
 {person&&<label>{t('Primary store','मुख्य पसल','Mukhya pasal')}<select name="store_id" value={home} onChange={e=>assign(e.target.value)}>{stores.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label>}
 {stores.length>1&&<fieldset><legend>{t('Additional stores','अन्य पसल','Aru pasal')}</legend>{stores.filter(s=>s.id!==home).map(s=><label className="check" key={s.id}><input name="branch" value={s.id} type="checkbox" defaultChecked={person?.branches.includes(s.id)}/>{s.name}</label>)}</fieldset>}</>
}
function access(f,form){
 return {can_sell:!!f.can_sell,can_stock:!!f.can_stock,branches:new FormData(form).getAll('branch'),
  permissions:Object.fromEntries(rights.slice(2).map(([k])=>[k,!!f[k]]))}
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
 const stats=[['Sales','बिक्री','Bikri','sales'],['Bills','बिल','Bill','bills'],['Units sold','बिकेको संख्या','Bike ko sankhya','units'],['Missed units','नपुगेको संख्या','Napugeko','missed'],['Retail value','बिक्री मूल्य','Bikri mulya','value'],['Products','सामान','Saman','products'],['Unspecified','नखुलेको','Nakhuleko','pending'],['Low stock','कम मौज्दात','Kam stock','low'],['Out of stock','सकिएको','Sakiyeko','out']]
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
 <details className="addStore"><summary>＋ {t('Add store','पसल थप्नुहोस्','Pasal thapnuhos')}</summary><Form title={t('Create and open','बनाएर खोल्नुहोस्','Banayera kholnu')} submit={f=>select({...f,action:'create'})}><label>{t('Store name','पसलको नाम','Pasal ko naam')}<input required maxLength={80} name="name"/></label></Form></details>
 {error&&<p role="alert">{error}</p>}
 <div className="grid">{stores.map(s=><article className={s.id===me.store_id?'active':''} key={s.id}><div className="line"><h3>{s.name}</h3>{s.id===me.store_id&&<span className="pill">{t('Current','हालको','Ahile')}</span>}</div>
 <progress aria-label={s.name} value={s.sales} max={Math.max(1,...stores.map(x=>x.sales))}/><Metrics data={[s]}/>
 <small>{t('Highest demand','बढी माग','Dherai maag')} · {s.top||'—'}</small>
 <button className="solid gap" onClick={()=>s.id===me.store_id?(embedded?parent.settings():returnToShop()):select({id:s.id})}>{s.id===me.store_id&&embedded?t('Edit business profile','पसल विवरण सम्पादन','Pasal bibaran'):t('Open store','पसल खोल्नुहोस्','Pasal kholnu')} →</button></article>)}</div></>
}
function Staff({stores,team,refresh}){
 const [store,choose]=useState(me.store_id)
 const shown=team.filter(x=>!store||x.store_id===store||x.branches.includes(store))
 const current=stores.find(x=>x.id===me.store_id)

 const [code,setCode]=useState(''),[entry,resetEntry]=useState(0),[saved,notice]=useState('')
 const issue=async id=>{
  if(!confirm(t('Sign this employee out and replace their password and Google link with a one-time reset code?','कर्मचारीलाई साइन आउट गरी पुरानो पासवर्ड र गुगल लिंक हटाएर कोड बनाउने?','Purano password ra Google link hataera reset code banaune?')))return
  try{setCode((await api('access',{action:'reset',id})).code)}catch(e){alert(e.message)}
 }
 return <><section className="line"><h2>{labels[2]} · {shown.length}</h2><label>{t('Filter by store','पसल छान्नुहोस्','Pasal chhannu')}<select value={store} onChange={e=>choose(e.target.value)}><option value="">{t('All stores','सबै पसल','Sabai pasal')}</option>{stores.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label></section><p className="policy">{t('Only owners manage staff. Saving access signs this employee out of all stores.','कर्मचारी व्यवस्थापन धनीले मात्र गर्न सक्छन्। परिवर्तनपछि फेरि लगइन गर्नुपर्छ।','Dhanile matra staff herna sakchhan. Save garepachi feri login garnuhos.')}</p><details className="addStore"><summary>＋ {t('Add staff','कर्मचारी थप्नुहोस्','Staff thapnu')} · {current.name}</summary>
 <Form key={entry} submit={async(f,form)=>{await api('team',{...f,preset:f.preset||'cashier',...access(f,form)});form.closest('details').open=false;resetEntry(entry+1);choose(me.store_id);notice(f.username);await refresh()}}>
 <Role stores={stores}/>
 {['display_name','username','password'].map((k,i)=><label key={k}>{[t('Full name','पूरा नाम','Pura naam'),username,newPass][i]}<input required name={k} type={i===2?'password':'text'} minLength={[1,3,12][i]} maxLength={[80,64,256][i]} autoComplete={i===2?'new-password':'off'}/></label>)}</Form></details>
 {saved&&<p className="notice" role="status">{t('Access saved','पहुँच सुरक्षित भयो','Pahunch save bhayo')} · {saved}</p>}
 {code&&<div className="notice" role="status">{t('Share privately once','निजी रूपमा दिनुहोस्','Niji rupma dinu')} <code>{code}</code> <button onClick={()=>setCode('')}>×</button></div>}
 {!shown.length&&<section>{empty}</section>}<div className="grid">{shown.map(x=><article key={JSON.stringify(x)}>
 <div className="line"><h3>{x.display_name}</h3><small>@{x.username}</small></div><small className="gap">{stores.filter(s=>s.id===x.store_id||x.branches.includes(s.id)).map(s=>s.name).join(' · ')}</small><div className="gap"/>
 <Form submit={async(f,form)=>{await api('access',{id:x.id,store_id:f.store_id,enabled:!!f.enabled,...access(f,form)});notice(x.username);await refresh()}}>
 <Role person={x} stores={stores}/>
 <label className="check"><input type="checkbox" name="enabled" defaultChecked={x.enabled}/>{t('Account enabled','खाता सक्रिय','Khata sakriya')}</label></Form>
 {x.enabled&&<button className="gap" onClick={()=>issue(x.id)}>{reset}</button>}</article>)}</div></>
}
function Stock({items,revision,history,stores,refresh,rates,receipts}){
 const owner=me.role==='owner',p=me.permissions
 const [status,message]=useState('')
 async function configure(body){
  await api('configure',{revision,...body})
  await refresh()
 }
 async function cancel(b){
  if(!confirm(t('Void this bill and return the items to stock?','बिल रद्द गरी मौज्दात फर्काउने?','Bill radda garne?')))return
  try{
   await api('register',{action:'void',index:b.index,billTime:b.time,requestId:crypto.randomUUID(),revision})
   await refresh()
  }catch(e){message(e.message)}
 }
 const [q,search]=useState(''),[kind,setKind]=useState('receive'),[selected,choose]=useState(null)
 const branches=stores.filter(s=>s.id!==me.store_id)
 const shown=items.filter(x=>[x.name,x.sku,x.shelf].some(v=>v?.toLowerCase().includes(q.trim().toLowerCase())))
 return <>
 {status&&<p role="alert">{status}</p>}
 {(owner||p.rates)&&<section><h2>{t('Discount presets','तोकिएको छुट','Chhut dar')}</h2>
 <Form submit={f=>configure({action:'rates',rates:f.values.trim()?f.values.split(',').map(v=>v.trim()):[]})}>
 <label>{t('Percentages separated by commas. Clear to disable staff discounts.','अल्पविरामले प्रतिशत छुट्याउनुहोस्। खाली राख्दा कर्मचारी छुट बन्द हुन्छ।','Comma le pratishat chhutyaunu. Khali rakhe staff chhut banda.')}
 <input name="values" defaultValue={rates.join(', ')} maxLength={175}/></label></Form></section>}
 {p.void&&<section><h2>{t('Recent paid bills','भुक्तानी भएका बिल','Tireka bill')}</h2>
 {!receipts.length&&<small>{empty}</small>}{receipts.map(b=><div className="line gap" key={b.time}><span>#{b.number} · {money(b.total)}<small>{new Date(b.time).toLocaleString()}</small></span><button className="bad" onClick={()=>cancel(b)}>{t('Void bill','बिल रद्द','Bill radda')}</button></div>)}</section>}
 {(owner||me.can_stock||p.price)&&<section><div className="line"><h2>{labels[1]} · {shown.length}</h2><input type="search" aria-label="Search inventory" placeholder={t('Name, SKU or shelf','नाम, कोड वा स्थान','Naam, SKU wa shelf')} value={q} onChange={e=>search(e.target.value)}/></div>
 {selected&&<div className="notice gap" key={selected.id}><div className="line"><h3>{selected.name} · {selected.stock} {selected.unit}</h3><button onClick={()=>choose(null)} aria-label="Close">×</button></div>
 {(owner||p.price)&&<Form submit={f=>configure({action:'price',id:selected.id,price:f.price})}>
 <label>{t('Selling price (NPR)','बिक्री मूल्य','Bikri mulya')}<input name="price" type="number" min="0" step="0.01" required defaultValue={selected.price}/></label></Form>}
 {(owner||me.can_stock)&&<Form submit={async f=>{await api('move',{...f,id:selected.id,revision,kind,quantity:Number(f.quantity)});choose(null);await refresh()}}>
 <label>{t('Action','कार्य','Kaam')}<select value={kind} onChange={e=>setKind(e.target.value)}><option value="receive">{t('Receive stock','मौज्दात थप','Stock thapnu')}</option><option value="remove">{t('Remove stock','मौज्दात घटाउ','Stock ghataunu')}</option>{branches.length>0&&<option value="transfer">{t('Transfer','स्थानान्तरण','Transfer')}</option>}</select></label>
 {kind==='transfer'&&<label>{t('Destination · same SKU and unit required','गन्तव्य · उही कोड र एकाइ चाहिन्छ','Arko pasal · ustai SKU ra unit')}<select name="destination" required>{branches.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label>}
 <label>{t('Quantity','परिमाण','Pariman')}<input name="quantity" required type="number" min="1" max={kind==='receive'?undefined:selected.stock} step="1"/></label>
 <label>{t('Reason or reference','कारण वा सन्दर्भ','Karan')}<input name="reason" required maxLength="80"/></label></Form>}</div>}
 <div className="scroll gap"><table><thead><tr>{[t('Product','सामान','Saman'),labels[1],t('Shelf','स्थान','Thau'),t('Price','मूल्य','Mulya')].map(v=><th key={v}>{v}</th>)}</tr></thead>
 <tbody>{shown.map(x=><tr key={x.id}><td><button onClick={()=>{choose(x);setKind('receive');window.scrollTo(0,0)}}>{x.name}</button><small>{x.sku}</small></td><td className={x.stock<=(x.minimum||0)?'bad':''}>{x.stockPending?t('Unspecified','खुलेको छैन','Khuleko chhaina'):x.stock} {x.unit}</td><td>{x.shelf}</td><td>{money(Math.round(x.price*100))}</td></tr>)}</tbody></table></div>
 {!shown.length&&<p>{empty}</p>}</section>}
 {(owner||me.can_stock)&&<section><h2>{t('Recent stock movements','मौज्दात थपघट','Stock thapghat')}</h2>
 {!history.length&&<p>{empty}</p>}
 {history.map((h,i)=><div key={i} className="line gap"><div><b>{h.item} · {h.delta>0?'+':''}{h.delta}</b> {h.peer&&' · '+h.peer}<small>{h.reason} · {h.actor}</small></div><div>{t('Balance','बाँकी','Baki')} {h.balance}<small>{new Date(h.time).toLocaleString(undefined,{timeZone:'Asia/Kathmandu'})}</small></div></div>)}</section>}</>
}
const tools=()=>me.can_stock||me.permissions.price||me.permissions.rates||me.permissions.void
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
   const initial=window.frameElement?.initialData
   if(initial)delete window.frameElement.initialData
   const [result,staff]=(await initial)??await Promise.all([api('stores?days='+n),me.role==='owner'?api('access'):[]])
   setTeam(staff)
   period(n);load(result);open(old=>old??(me.role==='owner'?([1,2].includes(requestedTab)?requestedTab:0):tools()?1:me.branches.length?0:3))
  }catch(e){fail(e.message)}finally{set(false)}
 }
 useEffect(()=>{refresh()},[])
 if(!data)return <section>{error||'Pasal Sathi…'} {error&&<a target="_top" href="/account">{t('Account','खाता','Khata')}</a>}</section>
 const active=data.stores.find(s=>s.id===me.store_id)
 async function switchStore(id){
  if(id===me.store_id||busy)return
  set(true)
  try{await api('stores',{id});returnToShop()}catch(e){fail(e.message);set(false)}
 }
 return <>{!embedded&&<header><div><small>Pasal Sathi / {me.display_name}</small><h1>{active.name}</h1></div><div className="tools">
 {(owner||me.can_sell)&&<a href="/">{t('Open store','पसल खोल्नुहोस्','Pasal kholnu')} →</a>}<a target="_top" href="/account">{t('My account','मेरो खाता','Mero khata')}</a></div></header>}
 {!embedded&&data.stores.length>1&&<label className="switcher">{t('Active store','हालको पसल','Ahile ko pasal')}<select disabled={busy} value={me.store_id} onChange={e=>switchStore(e.target.value)}>{data.stores.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label>}
 <nav>{labels.map((l,i)=>(i===3?!me.google_only:owner||i===1&&tools()||i===0&&me.branches.length>0)&&<button key={i} aria-current={tab===i?'page':undefined} onClick={()=>{if(embedded&&owner&&i<3)parent.manageShop(i);else open(i)}}>{l}</button>)}
 <button disabled={busy} onClick={()=>refresh()}>{busy?'…':'↻ '+t('Refresh','ताजा','Refresh')}</button></nav>
 {error&&<p role="alert" className="notice bad">{error}</p>}
 <main key={tab}>{tab===0&&owner&&<Stores stores={data.stores} period={days} refresh={refresh}/>}
 {tab===0&&!owner&&<section>{data.stores.map(s=><button key={s.id} disabled={s.id===me.store_id} onClick={async()=>{try{await api('stores',{id:s.id});returnToShop()}catch(e){fail(e.message)}}}>{s.name}</button>)}</section>}
 {tab===1&&<Stock key={data.revision} {...data} refresh={refresh}/>}
 {tab===2&&owner&&<Staff stores={data.stores} team={team} refresh={refresh}/>}
 {tab===3&&!me.google_only&&<Password/>}</main></>
}
createRoot(document.getElementById('root')).render(location.pathname==='/reset'?<Password recover/>:<App/>)
