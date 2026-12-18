import test from 'node:test'
import assert from 'node:assert/strict'
import {sharing} from './dashboard/sharing.mjs'

function setup(){
  const sent=[], cleared=[], states=[]
  const geo={watchPosition(ok,bad){this.ok=ok;this.bad=bad;return 0},clearWatch(id){cleared.push(id)}}
  const tracker=sharing(geo,async data=>sent.push(data),(msg,state)=>states.push(state),()=>50000)
  return {geo,tracker,states,cleared,sent}
}
test('voluntary start, rounded GPS, no sends after stop',async()=>{
  const {geo,tracker,sent,cleared}=setup()
  assert.equal(geo.ok,undefined)
  tracker.start()
  const position={timestamp:50000,coords:{latitude:19.12341,longitude:72.92368,accuracy:5}}
  await geo.ok({...position,timestamp:0})
  assert.equal(sent.length,0)
  await geo.ok(position)
  assert.equal(sent[0].lat,19.123)
  assert.equal(sent[0].lon,72.924)
  await tracker.stop()
  await geo.ok(position)
  assert.deepEqual(sent.map(d=>d.action),['position','stop'])
  assert.deepEqual(cleared,[0])
})
test('permission denied closes without sending coordinates',()=>{
  const {geo,tracker,sent,states,cleared}=setup()
  tracker.start()
  geo.bad({code:1})
  assert.deepEqual(sent,[{action:'stop'}])
  assert.deepEqual(cleared,[0])
  assert.equal(states.at(-1),'done')
})
