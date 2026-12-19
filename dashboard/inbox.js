let selected='kurla', mode='inbound', search='', sending=false
const drafts=new Map()
const time=at=>new Date(at*1000).toLocaleTimeString('en-IN',{hour:'2-digit',minute:'2-digit',timeZone:'Asia/Kolkata'})
const escape=value=>String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const examples={
  kurla:'हमें कुर्ला में तुरंत १२ कंबल चाहिए',
  andheri:'Main 20 kambal donate karna chahta hoon Andheri mein',
  powai:'I can donate 15 blankets in Powai'
}
const badge=thread=>`<span class="wa-avatar ${thread.role}">${thread.name.split(' ').slice(0,2).map(w=>w[0]).join('')}</span>`

export function inbox(root,state,submit){
  const threads=state.inbox
  const thread=threads.find(t=>t.id===selected)
  const redraw=()=>inbox(root,state,submit)
  const job=state.jobs.find(j=>j.volunteer==='V-105'&&!['verified','cancelled'].includes(j.status))
  const next=job&&({offered:'ACCEPT',assigned:'PICKUP',in_transit:'DELIVER'})[job.status]
  const example=examples[selected]||(next?next+' '+job.id:'Any active pickups?')
  const draftKey=selected+mode
  function reference(record){
    if(!record)return ''
    const entry=state.entries.find(e=>e.id===record)
    const jobs=state.jobs.filter(j=>[j.id,j.shelter,j.donor].includes(record))
    const ledger=entry?`<button class="wa-ref" data-page="${entry.kind==='donate'?'Donations':'Requests'}">${entry.id} · ${entry.left}/${entry.count} ${entry.kind==='donate'?'available':'needed'} ↗</button>`:''
    return ledger+jobs.map(j=>`<button class="wa-ref" data-job="${j.id}">${j.id} · ${j.status.replaceAll('_',' ')} ↗</button>`).join('')
  }
  const message=m=>`<div class="wa-bubble ${m.kind}">
    <div>${escape(m.body)}</div>${reference(m.record)}
    <small>${{incoming:'Incoming',auto:'Auto-reply',coordinator:'Coordinator'}[m.kind]} · ${time(m.at)} IST</small></div>`
  root.innerHTML=`<div class="heading"><div><h1>WhatsApp inbox</h1><p>Simulation · Updates local records only. No messages leave this device.</p></div>
    <div class="spacer"></div><button data-match class="primary">Review match →</button></div>
    <article class="wa-layout">
    <section class="wa-contacts"><h2>Conversations</h2><input id="wa-search" type="search" placeholder="Search conversations" aria-label="Search conversations">
    <div id="wa-list"></div></section>
    <section class="wa-thread">
      <div class="wa-person">${badge(thread)}<div><h2>${thread.name}</h2><small>${thread.role} · Demo contact</small></div></div>
      <div id="wa-history" role="log" aria-label="Conversation">${thread.messages.map(message).join('')}</div>
      <form id="wa-form">
        <div class="wa-mode"><button type="button" data-mode="inbound" aria-pressed="${mode==='inbound'}">Simulate incoming</button>
        <button type="button" data-mode="reply" aria-pressed="${mode==='reply'}">Coordinator reply</button></div>
        <p>${mode==='reply'?'Replies stay in this thread and never change inventory.':thread.role==='volunteer'?'Try the suggested command for this volunteer’s current trip.':'Use one quantity and a supported area. Clear messages update inventory.'}</p>
        ${mode==='inbound'?`<button id="wa-example" type="button">Try · ${example}</button>`:''}
        <div class="wa-composer"><textarea maxlength="400" required aria-label="Message" placeholder="${mode==='inbound'?'Type as '+thread.name:'Write a simulated reply'}" rows="2"></textarea>
        <button class="primary" type="submit">${mode==='inbound'?'Receive':'Add reply'}</button></div>
      </form></section></article>`
  const $=s=>root.querySelector(s)
  const area=$('textarea')
  area.value=drafts.get(draftKey)||''
  area.oninput=()=>drafts.set(draftKey,area.value)
  const history=$('#wa-history')
  history.scrollTop=history.scrollHeight
  function list(){
    const contacts=threads.filter(t=>[t.role,t.name,...t.messages.map(m=>m.body)].some(v=>v.toLowerCase().includes(search.toLowerCase())))
    $('#wa-list').innerHTML=contacts.map(t=>`<button class="wa-contact" data-contact="${t.id}" aria-pressed="${t.id===selected}">
      ${badge(t)}<span><b>${t.name}</b><small>${escape(t.messages.at(-1)?.body||'Start a conversation')}</small></span></button>`).join('')||'<p>No matches</p>'
  }
  list()
  $('#wa-search').value=search
  $('#wa-search').oninput=e=>{search=e.target.value;list()}
  $('#wa-list').onclick=e=>{
    const item=e.target.closest('[data-contact]')
    if(item){selected=item.dataset.contact; mode='inbound';redraw()}
  }
  for(const b of root.querySelectorAll('[data-mode]')) b.onclick=()=>{mode=b.dataset.mode;redraw()}
  if($('#wa-example')) $('#wa-example').onclick=()=>{area.value=example;area.oninput();area.focus()}
  area.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('#wa-form').requestSubmit()}}
  $('#wa-form').onsubmit=async e=>{
    e.preventDefault()
    if(sending||!area.value.trim())return
    sending=true
    const body=area.value.trim()
    const form=e.currentTarget
    const send=form.querySelector('[type=submit]')
    area.disabled=send.disabled=true
    drafts.delete(draftKey)
    try{
      await submit({action:mode,contact:thread.id,body})
    }catch(error){
      drafts.set(draftKey,body)
      if(root.contains(form)) area.value=body
    }finally{sending=false;area.disabled=send.disabled=false}
  }
}
