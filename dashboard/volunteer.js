import {sharing} from './sharing.mjs'
const token=location.hash.slice(1)
history.replaceState(null,'',location.pathname)
const $=id=>document.getElementById(id)
async function send(data){
  const res=await fetch('/gps',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({...data,token}),keepalive:data.action==='stop',signal:AbortSignal.timeout(10000)})
  if(!res.ok) throw Error('Inactive')
  return res.json()
}
const tracker=sharing(navigator.geolocation,send,(message,phase)=>{
  $('status').textContent=message
  $('start').disabled=true
  $('stop').disabled=phase==='done'
})
try{
  if(!token) throw Error('Missing')
  const info=await send({action:'info'})
  $('trip').textContent=info.job+' · '+info.volunteer
  $('start').disabled=false
  $('start').onclick=tracker.start
  $('stop').onclick=()=>tracker.stop()
  window.addEventListener('pagehide',()=>tracker.stop(),{once:true})
}catch{
  $('trip').textContent='This link is invalid or expired. Ask the coordinator for a new one.'
}
