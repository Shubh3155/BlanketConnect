import {login,headers} from './login.js'
const $ = selector => document.querySelector(selector)
const paths = {
 Overview:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 Donations:'M3 8h18v13H3zM2 4h20v4H2zM9 12h6',
 Requests:'M6 4h12a2 2 0 0 1 2 2v15H4V6a2 2 0 0 1 2-2M9 2h6v5H9zM8 12h8M8 16h5',
 Deliveries:'M2 17V5h12v12H8m6-9h4l4 5v4h-2m-6 0h2M8 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0m12 0a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
 Volunteers:'M15 21v-2a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v2M12 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M16 4q6 3 0 7M18 14q5 1 4 7',
 Impact:'M4 20V10m8 10V4m8 16v-7',Alerts:'M4 17h16l-2-4V9a6 6 0 0 0-12 0v4zM10 21h4',
 add:'M12 5v14M5 12h14',done:'M4 12l5 5L20 6',arrow:'M4 12h16m-6-6 6 6-6 6'
}
const icon = name => `<svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`
paths['Cold wave']='M12 2v20M3 7l18 10M3 17 21 7M9 4l3 3 3-3M9 20l3-3 3 3M3 11l4-2-1-4M18 19l-1-4 4-2M3 13l4 2-1 4M18 5l-1 4 4 2'
const pages = Object.keys(paths).slice(0,7)
pages.splice(1,0,'Cold wave')
const labels = {offered:'Offer sent',assigned:'Assigned',in_transit:'In transit',awaiting_receipt:'At shelter',verified:'Verified',cancelled:'Cancelled',escalated:'Escalated',urgent:'Urgent',today:'Today',normal:'Normal',available:'Available',offline:'Offline',busy:'Busy'}
const colors = {offered:'amber',assigned:'purple',in_transit:'blue',awaiting_receipt:'amber',verified:'green',escalated:'red',urgent:'red',today:'amber',available:'green',busy:'blue'}
const badge = s => `<span class="pill ${colors[s]||'gray'}">${labels[s]||s}</span>`
const link = name => `<button class="link" data-page="${name}">View all ${icon('arrow')}</button>`
const sum = (rows,key) => rows.reduce((n,r)=>n+r[key],0)
const table = (names,rows) => rows.length ? `<div class="scroll"><table><thead><tr>${names.map(n=>`<th>${n}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table></div>` : '<p class="empty">No matching records</p>'
const card = (name,body,action='')=>`<article><div class="row"><h2>${name}</h2>${action}</div>${body}</article>`
let state, page='Overview', filter='All', saving=false, timer, dialogRevision
const modal=$('dialog')
function show(title,body){
  dialogRevision=state.revision
  $('#modal').innerHTML=`<div class="row"><h2>${title}</h2><button data-close aria-label="Close">×</button></div>${body}<p id="error" role="alert"></p>`
  if(!modal.open) modal.showModal()
}
function notify(message){
  $('#toast').textContent=message
  clearTimeout(timer)
  timer=setTimeout(()=>$('#toast').textContent='',4000)
}
function routes(jobs,urgent,simulation=false){
  const points=state.areas
  const xy=area=>[points[area][0]*3.6+27,points[area][1]*2.62+10]
  const lines=jobs.map(j=>{
    const [x,y]=xy(j.pickup),[u,v]=xy(j.dropoff)
    return `<path d="M${x} ${y} Q${(x+u)/2+17} ${(y+v)/2-14} ${u} ${v}" stroke="#007e6d" stroke-width="3" stroke-dasharray="6 3" fill="none"/>`
  }).join('')
  const marks=Object.keys(points).map(area=>{
    const [x,y]=xy(area),hot=urgent.some(r=>r.area===area)
    const zone=urgent.find(r=>r.area===area)
    const gap=simulation&&zone?(allocated?zone.gap:zone.need):0
    const color=!hot?'#087965':simulation&&gap<20?'#c78116':'#da5845'
    const left=['Malad','Bandra','Andheri','Dadar','Goregaon'].includes(area)
    return `<g transform="translate(${x} ${y})"><circle r="${10+Math.min(9,gap/5)}" fill="${color}" opacity=".2"/><circle r="5.5" fill="${color}" stroke="white" stroke-width="2"/><text y="4" x="${left?-12:12}" text-anchor="${left?'end':'start'}" fill="#294752" stroke="#f6f9f7" stroke-width="3" paint-order="stroke" font-size="12" font-weight="600">${area}${simulation?' '+gap:''}</text></g>`
  }).join('')
  return card(simulation?'Shortage map':'Mumbai routes',`<svg class="map" role="img" aria-label="Schematic of Mumbai areas and routes" viewBox="0 0 400 270">
    <defs><pattern id="roads" width="33" height="29" patternUnits="userSpaceOnUse" patternTransform="rotate(24)"><rect width="33" height="29" fill="#edf0ea"/><path d="M0 2H33M8 0V29M22 15H33" stroke="white" stroke-width="2" fill="none"/></pattern></defs>
    <path d="M98 -40L114 18 84 65 102 110 92 139 113 178 100 206 134 253 149 320 440 320V-40Z" fill="url(#roads)"/>
    <path d="M160 10L217 -12 275 34 232 78 197 103 155 64Z M291 147L340 117 393 144 360 181Z" fill="#cfe5cd"/>
    <path d="M298 -5Q280 74 320 104T305 199T258 290M92 196Q139 165 220 200T280 230" fill="none" stroke="#d6e9f3" stroke-width="13"/>
    <path d="M148 -5L135 78 142 136 134 184 166 230 203 280M136 133L249 117 323 45M138 184L219 171 258 122" fill="none" stroke="#fff" stroke-width="6"/>
    <text x="13" y="116" fill="#618fa2" font-size="11" font-style="italic">Arabian Sea</text>
    ${lines}${marks}</svg><div class="legend">${simulation?'<b>┄ Plan</b><span style="color:#935b03">● 1–19</span><em>● 20+ needed</em>':'<b>┄ Active route</b><em>● Urgent need</em>Area level'}</div>`,'<span class="pill gray">Schematic</span>')
}
function deliveries(rows){
  return table(['Delivery','Route','Blankets','Volunteer','Status'],rows.map(j=>`<tr data-job="${j.id}"><td><button class="link" data-job="${j.id}">${j.id}</button></td><td><b>${j.pickup}</b><small>→ ${j.dropoff}</small></td><td>${j.count}</td><td>${j.volunteer||'—'}</td><td>${badge(j.review?'escalated':j.status)}</td></tr>`))
}
function entries(rows,request){
  return table([request?'Shelter':'Donor','Area','Total blankets',request?'Still needed':'Available',request?'Priority':'Status'],rows.map(e=>`<tr><td><b>${e.id}</b></td><td>${e.area}</td><td>${e.count}</td><td>${e.left}</td><td>${e.left?(request?badge(e.urgency):badge('available')):badge('Allocated')}</td></tr>`))
}
const select=(choices)=>`<select id="filter" aria-label="Filter records">${choices.map(c=>`<option ${c===filter?'selected':''}>${c}</option>`).join('')}</select>`
function render(){
  const {jobs,entries:all,volunteers}=state
  const active=jobs.filter(j=>!['verified','cancelled'].includes(j.status))
  const verified=jobs.filter(j=>j.status==='verified')
  const needs=all.filter(e=>e.kind==='request'), stock=all.filter(e=>e.kind==='donate')
  const urgent=needs.filter(e=>e.left&&e.urgency==='urgent')
  const escalated=active.filter(j=>j.review||j.status==='escalated')
  const ready=volunteers.filter(v=>!v.offline&&!v.job)
  const n=urgent.length+escalated.length
  $('#alerts').innerHTML=icon('Alerts')+(n?'<i></i>':'')
  const supportsCold=state.outlookEnabled
  $('nav').innerHTML=pages.filter(name=>supportsCold||name!=='Cold wave').map(name=>`<button data-page="${name}" class="${page===name?'active':''}">${icon(name)}${name}${name==='Alerts'&&n?`<span class="spacer"></span> (${n})`:''}</button>`).join('')
  const heading=`<div class="heading"><div><h1>${page==='Overview'?'Operations overview':page}</h1><p>Mumbai · Synthetic data · Local sandbox</p></div><div class="spacer"></div><button data-add>${icon('add')} New record</button><button class="primary" data-match>Review match ${icon('arrow')}</button></div>`
  const metrics=`<div class="metrics">${[
    ['Donations','Available stock',sum(stock,'left'),'Blankets ready to match',''],
    ['Requests','Unmet demand',sum(needs,'left'),urgent.length+' urgent requests','amber'],
    ['Deliveries','Active deliveries',active.length,sum(active,'count')+' blankets allocated','blue'],
    ['done','Blankets delivered',sum(verified,'count'),verified.length+' verified deliveries','purple']
  ].map(([ic,title,num,note,c])=>`<article class="metric"><div><span class="ic ${c}">${icon(ic)}</span>${title}</div><strong>${num}</strong><p>${note}</p></article>`).join('')}</div>`
  let body
  if(page==='Cold wave'){
    renderCold()
    return
  }
  if(page==='Overview'){
    body=metrics+`<div class="split">${card('Active deliveries',deliveries(active.slice(0,5)),link('Deliveries'))}${routes(active,urgent)}</div>`+card('Urgent shelter requests',entries(urgent,true),link('Requests'))
  }else if(page==='Deliveries'){
    const list=filter==='All'?jobs:jobs.filter(j=>filter==='Active'?active.includes(j):labels[j.status]===filter)
    body=card('Delivery queue',deliveries(list),select(['All','Active','Offer sent','Assigned','In transit','At shelter','Verified','Cancelled','Escalated']))
      +'<p>Open a delivery ID to inspect its history or simulate a reply.</p>'
  }else if(page==='Donations'||page==='Requests'){
    const req=page==='Requests', rows=req?needs:stock
    body=card(req?'Shelter demand':'Donation ledger',entries(rows.filter(e=>filter==='All'||(filter==='Open'?e.left:filter==='Allocated'?!e.left:e.left&&e.urgency==='urgent')),req),select(req?['All','Open','Urgent','Allocated']:['All','Open','Allocated']))
  }else if(page==='Volunteers'){
    body=card(ready.length+' of '+volunteers.length+' available',table(['Volunteer','Area','Availability','Assignment','Action'],volunteers.map(v=>`<tr><td>${v.id}</td><td>${v.area}</td><td>${badge(v.job?'busy':v.offline?'offline':'available')}</td><td>${v.job||'—'}</td><td>${v.job?`<button data-job="${v.job}">View delivery</button>`:`<button data-vol="${v.id}">${v.offline?'Set available':'Set offline'}</button>`}</td></tr>`)))
  }else if(page==='Alerts'){
    body=card('Coordinator review',deliveries(escalated))+'<br>'+card('Urgent requests',entries(urgent,true))
  }else{
    const bars=(name,values)=>`<article class="pad"><h2>${name}</h2>${values.map(([area,v])=>`<div>${area} <b style="float:right">${v}</b></div><div class="bar"><i style="width:${v/Math.max(1,...values.map(x=>x[1]))*100}%"></i></div>`).join('')}</article>`
    const byArea=(list,field)=>Object.keys(state.areas).map(a=>[a,sum(list.filter(r=>(r.dropoff||r.area)===a),field)]).sort((a,b)=>b[1]-a[1])
    body=metrics+'<div class="split">'+bars('Verified blankets by destination',byArea(verified,'count'))+bars('Remaining demand by area',byArea(needs,'left'))+'</div>'
  }
  const banner = '<div class="winter"><div><h2>Cold-wave planning</h2><p>Test a colder night against open requests and available stock.</p></div><button data-simulate>Simulate cold wave</button></div>'
  $('#page').innerHTML=heading+(page==='Overview'&&supportsCold?banner:'')+body
}
function reviewMatch(){
  if(!('proposal' in state)){
    return show('Older sandbox','<p>This session runs without Cedar. Open the updated sandbox to preview matches, or continue with the old matching flow.</p><button data-approve>Run legacy match</button>')
  }
  const p=state.proposal
  if(!p) return show('No eligible route','<p>Add available stock and an open shelter request to compare matches.</p>')
  const closest=p.nearest
  const reason=closest.area===p.dropoff && closest.urgency===p.urgency
    ? 'The closest available route also meets the highest current priority.'
    : `Choosing by distance alone would send ${closest.count} to ${closest.area} (${labels[closest.urgency]||'Routine'}). This request has higher priority.`
  show('Review match',`
    <section class="plan">
      <div class="row">${badge(p.urgency||'normal')}<span>${p.alternatives} eligible pairs</span></div>
      <h2>${p.pickup} → ${p.dropoff}</h2>
      <p>${p.donor} · ${p.stock} available &nbsp; / &nbsp; ${p.shelter} · ${p.need} needed</p>
      <strong>${p.count} of ${p.need} blankets</strong>
      <div class="bar"><i style="width:${100*p.count/p.need}%"></i></div>
      <b>${p.need-p.count} still needed · ${p.stock-p.count} left at pickup</b>
    </section>
    <h3>Why this route?</h3><p>${reason}</p>
    <div class="row"><b>Cedar · Local AWS open source</b><span class="pill ${p.allowed?'green':'red'}">${p.allowed?'Allow':'Deny'}</span></div>
    <p>${p.allowed?`Quantity fits stock and demand. Volunteers available: ${p.available}. Approval reserves stock and starts a timed offer.`:'No volunteers available. Make a volunteer available before reserving stock.'}</p>
    <div class="row"><button data-close>Back</button><button class="primary" data-approve ${p.allowed?'':'disabled'}>Approve &amp; offer</button></div>`)
}
function newRecord(){
  show('New record',`<form><label>Record type<select name="action"><option value="donate">Donation</option><option value="request" ${page==='Requests'?'selected':''}>Shelter request</option></select></label>
    <label>Area<select name="area">${Object.keys(state.areas).map(a=>'<option>'+a+'</option>').join('')}</select></label>
    <label>Blankets<input type="number" required name="quantity" min="1" max="999999" value="10"></label>
    <label id="urgency">Priority<select name="urgency"><option value="normal">Normal</option><option value="today">Today</option><option value="urgent">Urgent</option></select></label>
    <button class="primary">Save record</button></form>`)
  const form=$('form')
  form.onchange=()=>$('#urgency').style.display=form.elements.action.value==='request'?'grid':'none'
  form.onchange()
  form.onsubmit=e=>{
    e.preventDefault()
    const data=Object.fromEntries(new FormData(form))
    save({...data,quantity:Number(data.quantity)},data.action==='request'?'Requests':'Donations')
  }
}
function inspect(id){
  const job=state.jobs.find(j=>j.id===id)
  const actions={offered:['accept','decline','cancel'],assigned:['pickup','decline','cancel'],in_transit:['deliver'],awaiting_receipt:['verify','verify_volunteer'],escalated:['cancel']}
  const titles={accept:'Accept',decline:'Decline',cancel:'Cancel job',pickup:'Pick up',deliver:'Mark delivered',verify:'Verify as shelter',verify_volunteer:'Try as volunteer'}
  const clock=t=>new Date(t*1000).toLocaleTimeString('en-IN',{timeZone:'Asia/Kolkata'})
  show(id,`<h2>${job.pickup} → ${job.dropoff}</h2><p>${job.count} blankets · ${job.volunteer||'Unassigned'} · ${labels[job.status]}</p>
    <p>${job.review?'Coordinator review required':job.deadline?'Deadline '+clock(job.deadline)+' IST':''}</p>
    <hr><h3>Workflow history · IST</h3>
    ${job.history.map(([time,status,why,actor])=>`<p>${clock(time)} · ${actor||'System'} · ${why.replaceAll('_',' ')}</p>`).join('')}
    <br><p>Simulate a reply in the local sandbox</p><div class="row">${(actions[job.status]||[]).map((a,i)=>`<button class="${i?'':'primary'}" data-action="${a}" data-id="${id}">${titles[a]}</button>`).join('')}</div>`)
}
async function refresh(command){
  const res=await fetch('/api', {headers:{...headers(),'Content-Type':'application/json'},method:command?'POST':'GET',body:command?JSON.stringify(command):undefined})
  if(res.status===401) throw Error('Coordinator access required. Reload to sign in.')
  const next=await res.json()
  if(!res.ok) throw Error(next.error||'Could not update')
  $('#sync').textContent='Synced '+new Date().toLocaleTimeString()
  if(!state||next.revision>state.revision){
    state=next
    render()
  }
}
async function save(data,destination){
  if(saving) return
  saving=true
  try{
    await refresh({...data,id:crypto.randomUUID(),revision:modal.open?dialogRevision:state.revision})
    modal.close()
    if(destination) navigate(destination)
    notify(data.action==='match'?'Delivery created. Open it to review the offer.':data.action==='verify'?'Cedar allowed shelter verification. Impact updated.':'Records updated')
  }catch(e){
    if(modal.open) $('#error').textContent=e.message
    else notify(e.message)
  }finally{saving=false}
}
function navigate(name){
  page=name
  filter='All'
  render()
  window.scrollTo(0,0)
}
document.addEventListener('click',e=>{
  if(!state) return
  const el=e.target.closest('button,tr[data-job]')
  if(!el) return
  const d=el.dataset
  if('simulate' in d){drop=8; allocated=false; navigate('Cold wave')}
  if('weather' in d){source=d.weather; drop=0; allocated=false; renderCold()}
  if('reset' in d){drop=0; allocated=false; renderCold()}
  if('allocate' in d){allocated=!allocated; drawCold()}
  if(el.id==='alerts') navigate('Alerts')
  if(d.page) navigate(d.page)
  if('close' in d) modal.close()
  if('add' in d) newRecord()
  if('match' in d) reviewMatch()
  if('approve' in d) save({action:'match'},'Deliveries')
  if(d.job) inspect(d.job)
  if(d.vol) save({action:'availability',actor:d.vol})
  if(d.action && (d.action!=='cancel'||confirm('Cancel this delivery and restore stock and demand?'))) save({action:d.action,job:d.id})
})
document.addEventListener('change',e=>{
  if(e.target.id==='filter'){filter=e.target.value;render()}
  if(e.target.id==='drop'){drop=Number(e.target.value); allocated=false; renderCold()}
})
let source='demo', drop=0, allocated=false, outlook, ticket=0
async function renderCold(){
  const id=++ticket
  $('#page').innerHTML='<h1>Cold-wave planning</h1><p>Checking weather and available blankets…</p>'
  try{
    const res=await fetch('/outlook?source='+source+'&drop='+drop,{headers:headers()})
    if(!res.ok) throw Error('unavailable')
    const data=await res.json()
    if(page!=='Cold wave'||ticket!==id) return
    if(outlook && data.revision!==outlook.revision) allocated=false
    outlook=data
    drawCold()
  }catch{
    if(page==='Cold wave'&&ticket===id) $('#page').innerHTML='<h1>Forecast unavailable</h1><p>Use the updated sandbox on port 8878. If the weather service is unavailable, select demo weather.</p><br><button data-weather="demo">Use demo weather</button>'
  }
}
function curve(a,b){
  const low=Math.floor(Math.min(...b,18))-1, high=Math.ceil(Math.max(...a,18))+1
  const x=i=>28+i*18, y=t=>12+(high-t)*106/(high-low)
  const line=values=>values.map((v,i)=>x(i)+','+y(v)).join(' ')
  const at=b.indexOf(Math.min(...b))
  return `<svg viewBox="0 0 477 151" class="curve" role="img" aria-label="24 hourly temperatures, low ${b[at]} degrees Celsius">
    <defs><linearGradient id="frost" x2="0" y2="1"><stop stop-color="#1694a4" stop-opacity=".24"/><stop offset="1" stop-color="#1694a4" stop-opacity="0"/></linearGradient></defs>
    <path d="M28 12H442M28 118H442" stroke="#e5edef"/>
    <polygon points="28,118 ${line(b)} 442,118" fill="url(#frost)"/>
    <path d="M28 ${y(18)}H442" stroke="#cc7c47" stroke-dasharray="4 4"/>
    ${[high,18,low].map(t=>`<text x="1" y="${y(t)+3}">${t}°</text>`).join('')}
    <polyline points="${line(a)}" fill="none" stroke="#849aa7" stroke-width="2" stroke-dasharray="5 4"/>
    <polyline points="${line(b)}" fill="none" stroke="#087b83" stroke-width="3" stroke-linejoin="round"/>
    <circle cx="${x(at)}" cy="${y(b[at])}" r="4" fill="#087b83" stroke="white"/>
    ${[0,6,12,18,23].map(i=>`<text x="${x(i)}" y="138" text-anchor="middle">+${i}h</text>`).join('')}</svg>`
}
function drawCold(){
  const {weather:w,baseline:b,scenario:s}=outlook
  const missing=allocated?s.unassigned:s.demand
  const when=w.start?new Date(w.start*1000).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'numeric',month:'short',hour:'numeric',minute:'2-digit'})+' IST':'Illustrative 24 hours'
  const rows=s.zones.map(z=>`<tr><td><b>${z.area}</b></td><td>${z.confirmed}</td><td>+${z.extra}</td><td>${allocated?z.covered:0}</td><td><span class="pill ${(allocated?z.gap:z.need)?'red':'green'}">${allocated?z.gap:z.need}</span></td></tr>`)
  const moves=s.moves.map(m=>`<tr><td>${m.pickup} → ${m.dropoff}</td><td>${m.count}</td><td>${m.volunteer}</td><td>${m.reason}</td></tr>`)
  const metrics=[
    ['24-hour low',s.low+'°C',s.hours+' hours below 18°C'],
    ['Projected need',s.demand,s.confirmed+' open + '+s.extra+' estimated'],
    ['Stock shortfall',s.supplyGap,s.stock+' available blankets'],
    [allocated?'After response':'Before response',missing,allocated?(s.demand-missing)+' provisionally covered':'Blankets unassigned']
  ]
  $('#page').innerHTML=`
    <div class="heading"><div><h1>Cold-wave planning</h1><p>Mumbai · Synthetic shelters · Read-only scenario</p></div>
    <div class="spacer"></div><button data-weather="${w.source==='demo'?'forecast':'demo'}">${w.source==='demo'?'Load Mumbai forecast':'Use demo weather'}</button></div>
    <div class="winter"><div><h2>${drop?'Simulated drop of '+drop+'°C':'Baseline conditions'}</h2>
    <p>${w.source==='demo'?'Demo weather':'Open-Meteo forecast'} · ${when}</p></div>
    <label class="slide">Temperature drop <output id="delta">${drop}°C</output>
    <input id="drop" aria-label="Temperature drop in degrees Celsius" type="range" min="0" max="15" value="${drop}"></label>
    ${drop?'<button data-reset>Reset</button>':'<button data-simulate>Simulate cold wave</button>'}</div>
    <div class="metrics">${metrics.map(([name,value,note])=>`<article class="metric"><div>${name}</div><strong>${value}</strong><p>${note}</p></article>`).join('')}</div>
    <div class="split">
      <article class="pad"><h2>Next 24 hours</h2>${curve(b.temps,s.temps)}
      <p>Dashed baseline · Teal scenario · Orange planning threshold</p>
      <h3 class="forecastNote">${s.demand-b.demand} more blankets than baseline</h3>
      <p>${allocated?'Previewing '+s.moves.length+' routes. '+(s.unassigned-s.supplyGap)+' additional blankets remain unassigned due to route or volunteer limits.':'Prioritize confirmed requests, then set aside any remaining capacity for projected needs.'} No records change.</p>
      <button class="primary" data-allocate>${allocated?'Undo simulation plan':'Preview response plan'}</button></article>
      ${routes(allocated?s.moves:[],s.zones.filter(z=>allocated?z.gap:z.need),true)}
    </div>
    ${allocated?card('Proposed trips · simulation only',table(['Route','Blankets','Volunteer','Reason'],moves))+'<br>':''}
    ${card('Shelter areas',table(['Area','Confirmed','Estimated extra','Planned','Remaining'],rows))}
    <article class="pad model"><h3>How this estimate works</h3><p>Each degree below 18°C at the coldest hour adds 2% of each area's synthetic exposure pool, capped at 50% and rounded up locally. Current scenario: ${Math.round(s.rate*100)}%. The same city forecast applies to every area. This planning rule has no historical calibration or official warning status.</p>
    <p>Weather data via <a href="https://open-meteo.com/" target="_blank" rel="noreferrer">Open-Meteo</a> when selected. Temperature changes are simulated. <button class="link" data-page="Overview">Return to operations</button></p></article>`
  $('#drop').oninput=e=>$('#delta').textContent=e.target.value+'°C'
}
async function poll(){
  try{if(!saving&&!document.hidden) await refresh()}
  catch(e){$('#sync').textContent='Offline · retrying'}
  setTimeout(poll,10000)
}
try{
  if(await login()){
    await refresh()
    setTimeout(poll,10000)
  }
}catch(e){$('#page').textContent=e.message;$('#sync').textContent='Disconnected'}
