// Browser location stays off until the volunteer deliberately starts sharing.
export function sharing(geo, send, status, now=Date.now){
  let watch=null, open=false, ended=false, last=0, seq=0, busy=false, check
  async function stop(message='Sharing stopped.'){
    if(ended) return
    ended=true
    open=false
    clearInterval(check)
    if(watch!==null) geo.clearWatch(watch)
    status(message,'done')
    try{await send({action:'stop'})}
    catch{status(message+' The last update expires within 90 seconds.','done')}
  }
  function fail(error){
    stop(error.code===1?'Location permission denied. Nothing more will be shared.':'Location unavailable. Sharing stopped.')
  }
  async function position(fix){
    if(!open||busy||now()-last<4000||now()-fix.timestamp>15000) return
    const {latitude,longitude,accuracy}=fix.coords
    last=now()
    busy=true
    try{
      await send({action:'position',consent:true,seq:++seq,lat:+latitude.toFixed(3),
        lon:+longitude.toFixed(3),accuracy:Math.ceil(accuracy)})
      if(open) status('Sharing · Last update '+new Date(last).toLocaleTimeString(),'live')
    }catch{stop('Delivery ended or connection lost. Sharing stopped.')}
    finally{busy=false}
  }
  function start(){
    if(ended||open) return
    if(!geo) return stop('Location is unavailable in this browser.')
    open=true
    status('Waiting for location permission…','waiting')
    const options={enableHighAccuracy:true,maximumAge:0,timeout:20000}
    try{
      watch=geo.watchPosition(position,fail,options)
      check=setInterval(()=>{
        if(!open||busy) return
        if(now()-last>=15000) geo.getCurrentPosition(position,fail,options)
      },15000)
    }catch{stop('Location is unavailable in this browser.')}
  }
  return {start,stop}
}
