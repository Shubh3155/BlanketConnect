const config = await (await fetch('/config')).json()
const origin = location.origin + '/'
const encode = bytes => btoa(String.fromCharCode(...new Uint8Array(bytes))).replaceAll('+','-').replaceAll('/','_').replaceAll('=','')
let token
export const headers = () => token ? {Authorization: 'Bearer '+token} : {}

export async function login(){
  if(!config.client) return true
  const query = new URLSearchParams(location.search)
  history.replaceState(null,'','/')
  if(query.has('code')){
    const verifier = sessionStorage.verifier
    const state = sessionStorage.state
    sessionStorage.removeItem('verifier')
    sessionStorage.removeItem('state')
    if(!state || state !== query.get('state') || !verifier) throw Error('Sign-in state mismatch')
    const res = await fetch(config.domain+'/oauth2/token',{method:'POST',body:new URLSearchParams({
      grant_type:'authorization_code',client_id:config.client, code:query.get('code'),
      code_verifier:verifier,redirect_uri:origin
    })})
    if(!res.ok) throw Error('Sign-in failed')
    token = (await res.json()).access_token
    const logout = document.querySelector('#logout')
    logout.hidden = false
    logout.onclick = () => location.assign(config.domain+'/logout?'+new URLSearchParams({client_id:config.client,logout_uri:origin}))
    return true
  }
  document.querySelector('#page').innerHTML = '<h1>Coordinator access</h1><button id="signin" class="primary">Sign in with Cognito</button>'
  document.querySelector('#signin').onclick = async () => {
    const verifier = sessionStorage.verifier = encode(crypto.getRandomValues(new Uint8Array(48)))
    const state = sessionStorage.state = crypto.randomUUID()
    const challenge = encode(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(verifier)))
    location.assign(config.domain+'/oauth2/authorize?'+new URLSearchParams({
      response_type:'code',client_id:config.client,redirect_uri:origin,scope:'openid',
      code_challenge_method:'S256',code_challenge:challenge,state
    }))
  }
  return false
}
