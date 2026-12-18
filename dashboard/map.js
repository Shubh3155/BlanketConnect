import {headers} from './login.js'

const L=window.L
const west=new Set(['Borivali','Goregaon','Andheri','Bandra','Thane'])
const color={urgent:'#c13932', watch:'#ae6204', ready:'#087765'}
const cache=new Map()

export function mount(root,{areas,entries,jobs,zones,simulation,planned,mapSession}){
  if(!L) throw Error('Leaflet unavailable')
  const host=root.querySelector('.street'), note=root.querySelector('.map-note')
  const picker=root.querySelector('select'), expand=root.querySelector('.expand-map')
  const map=L.map(host,{zoomSnap:0.25,zoomDelta:0.75,minZoom:9,maxZoom:18,
    scrollWheelZoom:false,zoomControl:false,attributionControl:true})
  const values=Object.values(areas)
  let request=0, expanded=false, loaded=0, manual=false
  const lines=L.layerGroup().addTo(map)
  const legend=root.querySelector('.line-key')
  const labels=()=>host.classList.toggle('compact-pins',map.getZoom()<10.75)
  map.on('zoomend',labels)
  const tiles=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{
    maxZoom:18,referrerPolicy:'strict-origin-when-cross-origin',
    attribution:'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> · <a href="https://www.openstreetmap.org/fixthemap">Fix map</a>'
  })
  tiles.on('tileload',()=>{loaded++;root.querySelector('.tile-warning').hidden=true})
  tiles.on('load',()=>{root.querySelector('.tile-warning').hidden=loaded>0})
  tiles.addTo(map)
  L.control.zoom({position:'topright'}).addTo(map)
  map.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>')
  const fit=()=>map.fitBounds(values,{paddingTopLeft:[71,35],paddingBottomRight:[64,43],maxZoom:12,animate:false})
  fit()
  labels()
  const initial=()=>simulation?(planned?'Proposed trips · Select a route to see roads':'Select an area to inspect projected need'):'Select a trip to see its driving route'
  function overview(){
    request++
    manual=false
    legend.hidden=!jobs.length
    legend.classList.remove('driving')
    legend.textContent='Endpoints'
    picker.value=''
    lines.clearLayers()
    map.closePopup()
    for(const j of jobs){
      if(j.pickup===j.dropoff) continue
      const line=L.polyline([areas[j.pickup],areas[j.dropoff]],{color:'#125c75',weight:3,dashArray:'5 6',opacity:.8})
      line.bindTooltip(j.pickup+' → '+j.dropoff+' · '+j.count+' blankets')
      line.on('click',()=>{picker.value=String(jobs.indexOf(j)); selectTrip()})
      line.addTo(lines)
    }
    note.textContent=initial()
    fit()
  }
  for(const [area,point] of Object.entries(areas)){
    const z=zones.find(v=>v.area===area)
    const local=entries.filter(e=>e.area===area)
    const total=kind=>local.filter(e=>e.kind===kind).reduce((t,e)=>t+e.left,0)
    const gap=simulation?(planned?z.gap:z.need):total('request')
    const urgent=simulation?gap>=20:local.some(e=>e.kind==='request'&&e.left&&e.urgency==='urgent')
    const hue=color[urgent?'urgent':gap?'watch':'ready']
    const icon=L.divIcon({className:'district',iconSize:[16,16],iconAnchor:[8,8],
      html:`<span style="--pin:${hue}" class="district-tag ${west.has(area)?'west':''}"><i></i>${area}<b>${gap}</b></span>`})
    const marker=L.marker(point,{icon,keyboard:true,title:area,riseOnHover:true}).addTo(map)
    marker.getElement().setAttribute('aria-label',area+', '+gap+' blankets needed')
    const rows=simulation?[['Open requests',z.confirmed],['Estimated extra',z.extra],['Proposed coverage',planned?z.covered:0],['Remaining need',gap]]:
      [['Available stock',total('donate')],['Open demand',gap],['Active trips',jobs.filter(j=>[j.pickup,j.dropoff].includes(area)).length]]
    marker.bindPopup(`<div class="district-details"><strong>${area}</strong>${rows.map(([key,value])=>`<div>${key}<b>${value}</b></div>`).join('')}<small>Area center · Synthetic records</small></div>`,
      {offset:[0,-7],autoPanPadding:[28,30]})
  }
  async function selectTrip(){
    if(picker.value==='') return overview()
    const trip=jobs[Number(picker.value)]
    const id=++request
    legend.hidden=true
    const {pickup:a,dropoff:b,count}=trip
    const pair=[areas[a],areas[b]]
    const summary=count+' blankets · '
    map.closePopup()
    lines.clearLayers()
    if(a===b){
      map.setView(pair[0],14)
      note.textContent=summary+'Local transfer within '+a+' · No street addresses'
      return
    }
    const fitTrip=path=>map.fitBounds(path,{padding:[75,64],maxZoom:14,animate:false})
    fitTrip(pair)
    L.polyline(pair,{color:'#155877',dashArray:'6 7'}).addTo(lines)
    note.textContent='Finding a driving route…'
    const key=new URLSearchParams({from:a,to:b}).toString()
    try{
      if(!cache.has(key)){
        const res=await fetch('/route?'+key,{headers:headers(),signal:AbortSignal.timeout(14000)})
        if(!res.ok) throw Error()
        cache.set(key,await res.json())
      }
      if(id!==request||!root.isConnected) return
      const route=cache.get(key)
      lines.clearLayers()
      legend.hidden=false
      legend.classList.add('driving')
      legend.textContent='Driving route'
      L.polyline(route.path,{color:'#fff',weight:8,opacity:.95}).addTo(lines)
      L.polyline(route.path,{color:'#205bd0',weight:5}).addTo(lines)
      fitTrip(route.path)
      note.textContent=summary+route.km+' km · ~'+route.minutes+' min by car · OSRM, no traffic'
    }catch{
      if(id===request){
        legend.hidden=false
        legend.classList.remove('driving')
        legend.textContent='Endpoints'
        note.textContent=summary+'Road data unavailable · Dashed line shows endpoints only'
      }
    }
  }
  picker.add(new Option(jobs.length?'All areas · '+jobs.length+' trips':'All areas',''))
  jobs.forEach((j,index)=>picker.add(new Option(j.pickup+' → '+j.dropoff+' · '+j.count+' blankets',String(index))))
  picker.disabled=!jobs.length
  picker.onchange=selectTrip
  root.querySelector('.fit-map').onclick=overview
  function toggle(){
    expanded=!expanded
    root.classList.toggle('map-wide',expanded)
    document.body.classList.toggle('wide-open',expanded)
    expand.textContent=expanded?'Close map':'Expand'
    expand.setAttribute('aria-expanded',String(expanded))
    if(expanded) map.scrollWheelZoom.enable()
    else map.scrollWheelZoom.disable()
    map.invalidateSize({animate:false})
    if(!picker.value) fit()
    else selectTrip()
  }
  expand.onclick=toggle
  const escape=e=>{if(e.key==='Escape'&&expanded) toggle()}
  document.addEventListener('keydown',escape)
  map.on('dragstart',()=>{manual=true})
  const observer=new ResizeObserver(()=>{
    map.invalidateSize({animate:false})
    if(!manual&&!picker.value&&!host.querySelector('.leaflet-popup')) fit()
  })
  observer.observe(host)
  overview()
  const stopTracking=observePositions(root,map,mapSession)
  return ()=>{
    stopTracking()
    observer.disconnect()
    document.removeEventListener('keydown',escape)
    document.body.classList.remove('wide-open')
    map.remove()
  }
}

function observePositions(root,map,session){
  const list=root.querySelector('#gps-list')
  if(!list) return ()=>{}
  const layer=L.layerGroup().addTo(map)
  const markers=new Map()
  let closed=false,timer
  function remove(job){
    const item=markers.get(job)
    layer.removeLayer(item.pin)
    layer.removeLayer(item.ring)
    item.button.remove()
    markers.delete(job)
  }
  function display(rows){
    for(const job of markers.keys()) if(!rows.some(p=>p.job===job)) remove(job)
    if(!rows.length){list.textContent='No volunteers sharing';return}
    if(!markers.size) list.replaceChildren()
    for(const row of rows){
      const {job,volunteer,lat,lon,age,accuracy}=row
      const point=[lat,lon]
      const stale=age>=30
      const color=stale?'#626d7d':'#5635bc'
      if(!markers.has(job)){
        const pin=L.marker(point,{icon:L.divIcon({className:'gps-marker',iconSize:[24,24],
          html:'<span></span>'}),title:volunteer,zIndexOffset:1100}).addTo(layer)
        const ring=L.circle(point,{radius:accuracy,weight:1,fillOpacity:.10}).addTo(layer)
        const button=document.createElement('button')
        button.onclick=()=>{map.setView(pin.getLatLng(),15);pin.openPopup()}
        list.append(button)
        markers.set(job,{pin,ring,button})
        pin.bindPopup('Location')
      }
      const {pin,ring,button}=markers.get(job)
      pin.setLatLng(point)
      pin.getElement().style.setProperty('--gps',color)
      ring.setLatLng(point).setRadius(accuracy).setStyle({color})
      const label=volunteer+' · '+(stale?'Stale':'Live')+' · '+age+'s ago'
      pin.setPopupContent('<b>'+label+'</b><br>'+job+' · Approx. ±'+accuracy+' m')
      button.textContent=label
      button.style.color=color
    }
  }
  async function tick(){
    try{
      const res=await fetch('/positions',{headers:{...headers(),'X-Map-Session':session},signal:AbortSignal.timeout(5000)})
      if(!res.ok) throw Error()
      const rows=await res.json()
      if(!closed) display(rows)
    }catch{
      if(!closed){display([]);list.textContent='Location feed disconnected'}
    }finally{if(!closed) timer=setTimeout(tick,5000)}
  }
  tick()
  return ()=>{closed=true;clearTimeout(timer);layer.clearLayers()}
}
