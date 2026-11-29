import {getStatus} from './api.js';
import {renderDashboard} from './dashboard.js';
import {renderMonitor} from './monitor.js';
import {renderLibrary} from './library.js';
import {renderBriefings} from './briefings.js';
import {renderSafety} from './safety.js';
import {renderSettings} from './settings.js';
import {renderProfile} from './profile.js';
import {renderDiscoveries} from './serendipity.js';
import {renderBridges} from './knowledge_bridge.js';
import {renderLenses} from './interdisciplinary.js';
import {text} from './utils.js';
const content=document.querySelector('#page-content');
const renderers={overview:renderDashboard,monitor:renderMonitor,library:renderLibrary,briefings:renderBriefings,profile:renderProfile,discoveries:renderDiscoveries,bridges:renderBridges,lenses:renderLenses,safety:renderSafety,settings:renderSettings};
let token=0, cleanup=null, statusBusy=false;
function mode(s){const i=document.querySelector('#mode-indicator');i.replaceChildren(text('span', '', 'mode-dot'),text('span',s?`${s.mode.toUpperCase()} MODE`:'DISCONNECTED'),text('span',s?(s.mode==='fixture'?'Synthetic research · real local execution':'Real provider calls'):'No backend connection','mode-detail'));i.dataset.connected=String(!!s);document.querySelector('.sidebar-note strong').textContent=s?`${s.worker_state} · ${s.scheduler_state}`:'unavailable';}
async function refreshMode(){if(statusBusy)return;statusBusy=true;try{mode(await getStatus());}catch{mode(null);}finally{statusBusy=false;}}
async function navigate(name,update=true){if(!renderers[name])name='overview';const my=++token;cleanup?.();cleanup=null;document.querySelectorAll('.nav-link').forEach(a=>{a.classList.toggle('active',a.dataset.page===name);if(a.dataset.page===name)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');});document.querySelector('#breadcrumb-page').textContent=name.toUpperCase();document.title=`ResearchRadar — ${name}`;if(update&&location.hash!==`#${name}`)history.pushState({},'',`#${name}`);content.setAttribute('aria-busy','true');const root=text('div','');content.replaceChildren(root);root.append(text('div',`Loading ${name}…`,'screen-loading'));try{const fn=await renderers[name](root);if(my!==token){if(typeof fn==='function')fn();return;}cleanup=typeof fn==='function'?fn:null;}catch(e){if(my!==token)return;root.replaceChildren(text('section',`View unavailable: ${e.message}. Retry using navigation. No sample results are substituted.`,'empty-state error-state'));}finally{if(my===token)content.removeAttribute('aria-busy');}refreshMode();}
document.addEventListener('click',e=>{const a=e.target.closest('[data-page]');if(a){e.preventDefault();navigate(a.dataset.page);}});window.addEventListener('popstate',()=>navigate(location.hash.slice(1)||'overview',false));window.addEventListener('pagehide',()=>cleanup?.());setInterval(refreshMode,2500);refreshMode();navigate(location.hash.slice(1)||'overview',false);
