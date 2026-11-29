// Same-origin API only. Never substitute samples for missing backend data.
export async function request(path, method = 'GET', body, signal) {
  const options = {method, cache:'no-store', signal:signal || AbortSignal.timeout(12000), credentials:'same-origin'};
  if (body !== undefined) { options.headers={'Content-Type':'application/json'}; options.body=JSON.stringify(body); }
  const res = await fetch(`/api/${path}`, options);
  if (!res.headers.get('content-type')?.includes('application/json')) throw new Error('Backend did not return JSON. Launch with python -m researchradar.');
  const data = await res.json();
  if (!res.ok) throw new Error(data.error?.message ? `${data.error.code}: ${data.error.message}` : `HTTP ${res.status}`);
  return data;
}
export const getStatus = () => request('status');
export const getDashboard = () => request('dashboard');
export const getProfile = () => request('profile');
export const saveProfile = data => request('profile','PUT',data);
export const getSettings = () => request('settings');
export const getRun = id => request(`runs/${encodeURIComponent(id)}`);
export const getAudit = () => request('audit?limit=100');
export const startRun = () => request('runs/start','POST');
export const stopRun = () => request('agent/stop','POST');
export const resumeRun = () => request('agent/resume','POST');
export async function records(name) {
  const items=[]; let offset=0;
  do { const page=await request(`${name}?limit=100&offset=${offset}`); items.push(...page.items); offset+=page.items.length; if (!page.items.length || offset>=page.total) break; } while(true);
  return items;
}
export const getPapers = () => records('papers');
export const getBriefings = () => records('briefings');
export const getDiscoveries = () => records('discoveries');
export const getLenses = () => records('lenses');
export const detail = (type,id) => request(`${type}/${encodeURIComponent(id)}`);
export const getPaper = id => detail('papers',id);
export const getBriefing = id => detail('briefings',id);
