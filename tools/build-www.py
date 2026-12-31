#!/usr/bin/env python3
"""Builds www/index.html (desktop app) from the browser edition of Agrotrades.
Usage: python3 tools/build-www.py tools/fixtures/browser-edition-v15.html www/index.html
Every replacement asserts that its anchor exists exactly once, so a changed source fails loudly."""
import re, sys
src, dst = sys.argv[1], sys.argv[2]
s = open(src, encoding='utf-8').read()

def rep(a, b, n=1):
    global s
    c = s.count(a)
    assert c == n, (c, a[:90])
    s = s.replace(a, b)

# ---- 0. scripts ----
rep("<script>\n'use strict';\n/* ================= core ================= */",
    "<script src=\"sqlite-adapter.js\"></script>\n<script src=\"tauri-integration.js\"></script>\n<script>\n'use strict';\n/* ================= core ================= */")
rep("const KEY='manokshmi_mandibook_v1';\n", "")
rep("<small>Manokshmi Technologies</small>", "<small>Product of Manokshmi Technologies</small>")

# ---- 1. persistence: SQLite file (agrotrades.db) through sqlite-adapter.js ----
CORE = r"""function load(){return fresh()}
let db=load();
/* ============ Storage: SQLite file (agrotrades.db) through sqlite-adapter.js ============
   Every record (party, purchase, sale ...) is one row; settings is a 'meta' row.
   save() compares the data with what is already stored and writes only what changed (puts first, deletes after).
   Nothing is written until the database has been read successfully (READY) - a failed load can never wipe data. */
const ARRS=['commodities','parties','purchases','sales','adats','payments','expenses','rates','wastage','cheques'],METAK=['settings'];
let DBH=null,READY=false,PERS={},PMETA={},saveWarn=false,dirtyT=null;
function showSaveWarn(e){
 saveWarn=true;let b=document.getElementById('saveWarn');
 if(!b){b=document.createElement('div');b.id='saveWarn';b.style.cssText='position:fixed;left:0;right:0;top:0;z-index:99998;background:#b3261e;color:#fff;padding:10px 14px;font:700 14px Arial,sans-serif;text-align:center';document.body.appendChild(b)}
 b.style.display='block';b.textContent='The last change could NOT be saved to the database ('+String(e&&e.message||e).slice(0,120)+'). The app keeps retrying. Do not switch the computer off - take a backup now (Settings > Security & data).';
 try{window.agrotradesPlog&&window.agrotradesPlog('SAVE FAILED: '+String(e&&e.message||e))}catch(_){}
}
function hideSaveWarn(){if(saveWarn){saveWarn=false;const b=document.getElementById('saveWarn');if(b)b.style.display='none'}}
async function openDB(){
 const T=window.__TAURI__;
 if(!(T&&T.sql&&window.AgrotradesSql))throw new Error('This program must be opened as the Manokshmi Agrotrades desktop app, not as a web page.');
 const d=await T.sql.load('sqlite:agrotrades.db');
 DBH=AgrotradesSql.create({execute:(q,p)=>d.execute(q,p),select:(q,p)=>d.select(q,p),close:()=>d.close()},{onError:showSaveWarn,onOk:hideSaveWarn});
 window.AgrotradesDB=DBH;await DBH.init();return DBH;
}
async function loadAll(){
 await openDB();let bad=0,total=0;const o=fresh();PERS={};PMETA={};const got={};
 for(const st of ARRS){const r=await DBH.getStore(st);got[st]=r.rows;bad+=r.bad;total+=r.rows.length}
 const m=await DBH.getStore('meta');bad+=m.bad;total+=m.rows.length;
 if(total>0){ARRS.forEach(st=>{o[st]=got[st];got[st].forEach(x=>{PERS[st+'\u0001'+x.id]=JSON.stringify(x)})});
  m.rows.forEach(r=>{if(METAK.includes(r.id)&&r.v!==undefined){o[r.id]=r.v;PMETA[r.id]=JSON.stringify(r.v)}})}
 db=migrate(o);
 if(bad)setTimeout(()=>toast('Warning: '+bad+' damaged record(s) could not be read and were skipped. Restore a backup if something is missing.'),800);
}
function persistDiff(){
 if(!READY||!DBH)return;
 const seen={};
 ARRS.forEach(st=>{if(!Array.isArray(db[st]))db[st]=[];db[st].forEach(r=>{if(!r||typeof r!=='object')return;if(!r.id)r.id=uid();const k=st+'\u0001'+r.id,j=JSON.stringify(r);seen[k]=1;if(PERS[k]!==j){PERS[k]=j;DBH.put(st,r.id,r)}})});
 Object.keys(PERS).forEach(k=>{if(!seen[k]){const i=k.indexOf('\u0001');delete PERS[k];DBH.del(k.slice(0,i),k.slice(i+1))}});
 METAK.forEach(m=>{if(db[m]===undefined)return;const j=JSON.stringify(db[m]);if(PMETA[m]!==j){PMETA[m]=j;DBH.put('meta',m,{id:m,v:db[m]})}});
}
function save(){bumpDb();try{persistDiff()}catch(e){showSaveWarn(e)}
 clearTimeout(dirtyT);dirtyT=setTimeout(()=>{window.agrotradesBackupSoon&&window.agrotradesBackupSoon()},10*60000)}
window.__agrotradesFlush=()=>{try{persistDiff()}catch(e){}};
"""
a = s.index("function load(){")
b = s.index("let db=load();")
c = s.index("function save(){")
d = s.index("\n", c)
assert a < b < c
s = s[:a] + CORE + s[d + 1:]
# the old "let db=load();" sat between load() and save(); make sure it is gone exactly once
assert s.count("let db=load();") == 1

# ---- 2. WhatsApp: desktop launcher (app if installed, else WhatsApp Web) ----
rep("function waOpen(phone,text){window.open('https://wa.me/'+waNum(phone)+'?text='+encodeURIComponent(text),'_blank')}",
    """async function waOpen(phone,text){const n=waNum(phone),q=encodeURIComponent(text),app='whatsapp://send?'+(n?'phone='+n+'&':'')+'text='+q,web='https://web.whatsapp.com/send?'+(n?'phone='+n+'&':'')+'text='+q;
 let has=false;try{has=await window.agrotradesCheckWa()}catch(e){}
 if(has)window.openExternal(app);else{toast('WhatsApp app not found - opening WhatsApp Web');window.openExternal(web)}}""")

# ---- 3. daily snapshots, backup / restore / wipe ----
SNAP = r"""/* ============ Data safety: daily snapshots (inside the database) + backup files ============ */
const cyrb=s=>{let h1=0xdeadbeef,h2=0x41c6ce57;for(let i=0;i<s.length;i++){const c=s.charCodeAt(i);h1=Math.imul(h1^c,2654435761);h2=Math.imul(h2^c,1597334677)}h1=Math.imul(h1^(h1>>>16),2246822507)^Math.imul(h2^(h2>>>13),3266489909);h2=Math.imul(h2^(h2>>>16),2246822507)^Math.imul(h1^(h1>>>13),3266489909);return(4294967296*(2097151&h2)+(h1>>>0)).toString(36)};
const cnts=o=>({sales:(o.sales||[]).length,purchases:(o.purchases||[]).length,adats:(o.adats||[]).length,parties:(o.parties||[]).length});
const hasData=o=>(o.sales||[]).length+(o.purchases||[]).length+(o.adats||[]).length+(o.parties||[]).length+(o.payments||[]).length>0;
const SNAPRE=/^snap-\d{4}-\d{2}-\d{2}$/;
async function snapNow(id){if(!hasData(db))return;await DBH.put('kv','snap-info-'+id.slice(5),{id:'snap-info-'+id.slice(5),at:new Date().toISOString(),counts:cnts(db)});await DBH.put('kv',id,{id,at:new Date().toISOString(),data:JSON.stringify(db)})}
async function dailySnap(){try{const id='snap-'+today();let ids=(await DBH.getIds('kv')).map(x=>x.id);if(!ids.includes(id))await snapNow(id);ids=(await DBH.getIds('kv')).map(x=>x.id).filter(x=>SNAPRE.test(x)).sort();
  for(const k of ids.slice(0,Math.max(0,ids.length-10))){await DBH.del('kv','snap-info-'+k.slice(5));await DBH.del('kv',k)}}catch(e){try{window.agrotradesPlog('daily snapshot failed: '+(e&&e.message||e))}catch(_){}}}
async function listSnaps(){const el=$('#snaps');if(!el)return;try{const ids=(await DBH.getIds('kv')).map(x=>x.id).filter(x=>SNAPRE.test(x)||x==='snap-before-restore').sort().reverse();
  const rows=[];for(const k of ids){const inf=await DBH.getOne('kv','snap-info-'+k.slice(5)),c=(inf&&inf.counts)||{};rows.push(`<tr><td>${k==='snap-before-restore'?'Before the last restore':dmy(k.slice(5))}</td><td>${c.sales!=null?c.sales+' sales, '+c.purchases+' purchases, '+(c.adats||0)+' adat, '+c.parties+' parties':'-'}</td><td><button class="btn sm" onclick="restoreSnap('${k}')">Restore</button></td></tr>`)}
  el.innerHTML=rows.length?`<div class="tw"><table><tbody>${rows.join('')}</tbody></table></div>`:'<div class="sub">No daily snapshots yet (one is taken each day you open the app).</div>'}catch(e){el.innerHTML='<div class="sub">Snapshots could not be read: '+esc(e&&e.message||e)+'</div>'}}
async function applyData(o){
 const d=migrate(Object.assign(fresh(),o));
 await snapNow('snap-before-restore');await DBH.idle();READY=false;
 const E=[];ARRS.forEach(st=>(d[st]||[]).forEach(r=>{if(r&&typeof r==='object'){if(!r.id)r.id=uid();E.push({store:st,id:r.id,obj:r})}}));
 METAK.forEach(m=>{if(d[m]!==undefined)E.push({store:'meta',id:m,obj:{id:m,v:d[m]}})});
 try{await DBH.replaceAll(E)}catch(e){READY=true;throw e}
 toast('Restored - reloading...');setTimeout(()=>location.reload(),900)}
async function restoreSnap(k){if(!confirm('Replace ALL current data with the snapshot of '+(k==='snap-before-restore'?'before the last restore':dmy(k.slice(5)))+'? Current data is saved as a snapshot first.'))return;
  try{const x=await DBH.getOne('kv',k);if(!x||!x.data)throw new Error('snapshot not found');await applyData(JSON.parse(x.data))}catch(e){alert('Could not restore: '+(e&&e.message||e))}}
function backupObj(){const payload=JSON.stringify(db);return JSON.stringify({app:'manokshmi-agrotrades',v:1,at:new Date().toISOString(),counts:cnts(db),sum:cyrb(payload),payload})}
function parseBackup(text){let o;try{o=JSON.parse(text)}catch(e){throw new Error('This file is not a valid Agrotrades backup.')}
 if(o&&o.app==='manokshmi-agrotrades'&&typeof o.payload==='string'){if(cyrb(o.payload)!==o.sum)throw new Error('Backup file is damaged (checksum does not match). Do not use it - try another backup.');o=JSON.parse(o.payload)}
 if(!(o&&o.settings&&Array.isArray(o.parties)&&Array.isArray(o.purchases)))throw new Error('This file is not a valid Agrotrades backup.');return o}
async function exportBackup(){const name='Agrotrades-backup-'+today()+'.json';
 try{const full=await window.agrotradesSaveFile(new Blob([backupObj()],{type:'application/json'}),name);db.settings.lastBackup=today();save();render();toast('Backup saved: '+full+' - copy it to a pen drive')}catch(e){toast('Could not save the backup: '+(e&&e.message||e))}}
function restoreFile(inp){const fl=inp.files[0];if(!fl)return;const fr=new FileReader();fr.onload=async()=>{let o;try{o=parseBackup(fr.result)}catch(e){alert(e.message||'This file is not a valid Agrotrades backup.');inp.value='';return}
  if(!confirm('This will REPLACE all current data with the backup ('+(o.sales||[]).length+' sales, '+(o.parties||[]).length+' parties). A safety snapshot of the current data is kept. Continue?')){inp.value='';return}
  try{await applyData(o)}catch(e){alert('Restore failed, nothing was changed: '+(e&&e.message||e))}};fr.readAsText(fl)}
async function wipe(){if((await askText('Erase all data','This erases ALL data on this computer. A safety backup is saved first. Type DELETE to confirm.',''))!=='DELETE')return;
 if(hasData(db)){try{await window.agrotradesBackupNow()}catch(e){alert('Erase cancelled: could not save a safety backup first ('+(e&&e.message||e)+')');return}}
 try{await snapNow('snap-before-restore');await DBH.idle();READY=false;await DBH.replaceAll([]);toast('Erased - reloading...');setTimeout(()=>location.reload(),900)}catch(e){READY=true;alert('Erase failed: '+(e&&e.message||e))}}
window.__agrotradesBackupText=()=>Promise.resolve(backupObj());
window.__agrotradesStats=()=>({records:ARRS.filter(x=>x!=='commodities').reduce((n,x)=>n+(db[x]||[]).length,0)});
window.__agrotradesBackupDone=()=>{db.settings.lastAuto=new Date().toISOString();db.settings.lastBackup=today();save();if($('#snaps'))listSnaps()};
window.__agrotradesToast=m=>toast(m);
"""
a = s.index("function exportBackup(){")
e = s.index("\n", s.index("function wipe(){")) + 1
s = s[:a] + SNAP + s[e:]

# ---- 4. dashboard backup alert: backups are automatic on the desktop ----
rex = re.compile(r" \(bkOld\?`<div class=\"alert\">.*?`:''\)\+\n", re.S)
assert len(rex.findall(s)) == 1
s = rex.sub(" (bkOld&&!db.settings.lastAuto?`<div class=\"alert\">No automatic backup has completed yet. It is taken when you open the app and when you close it.</div>`:'')+\n", s)

# ---- 5. Settings > Security & data: desktop backup cards ----
a = s.index("cardH('Backup and restore',")
b = s.index("cardH('Danger zone',")
NEW = ("cardH('Backup and restore',`<div class=\"bar\" style=\"margin:0\">"
       "<button class=\"btn p\" onclick=\"window.agrotradesBackupNow().then(f=>toast('Backup saved in Documents\\\\Manokshmi Agrotrades Backups')).catch(e=>toast('Backup failed: '+(e&&e.message||e)))\">Backup now</button>"
       "<button class=\"btn\" onclick=\"window.agrotradesRevealBackups().catch(e=>toast('Could not open the folder: '+(e&&e.message||e)))\">Open backup folder</button>"
       "<button class=\"btn\" onclick=\"exportBackup()\">Save backup file...</button>"
       "<label class=\"btn\">Restore from backup file<input type=\"file\" accept=\".json,application/json\" style=\"display:none\" onchange=\"restoreFile(this)\"></label></div>"
       "<p class=\"sub\" style=\"margin-bottom:0\">Your data is in a database file on this computer. A backup file is saved automatically every day, when you close the app, and a few minutes after changes, in Documents\\\\Manokshmi Agrotrades Backups (last 14 days kept). Copy that folder to a pen drive or Google Drive now and then - a backup on the same computer cannot save you from a dead disk. Last automatic backup: ${s.lastAuto?new Date(s.lastAuto).toLocaleString('en-IN'):'-'}</p>`)+"
       "cardH('Daily snapshots',`<p class=\"sub\" style=\"margin-top:0\">One snapshot per day is kept inside the database (last 10 days). Restoring one replaces all current data, after saving the current data as a snapshot.</p><div id=\"snaps\"></div>`)+"
       "cardH('This app',`<p class=\"sub\" style=\"margin-top:0\">Version ${esc(window.MANDIBOOK_VERSION||'')} - Licensed to: ${esc(((window.agrotradesLicenseInfo&&window.agrotradesLicenseInfo())||{}).customerName||'-')} - Support: 7030600711</p><div class=\"bar\" style=\"margin:0\"><button class=\"btn\" onclick=\"window.agrotradesCheckUpdate&&window.agrotradesCheckUpdate(true)\">Check for updates</button><button class=\"btn\" onclick=\"window.agrotradesCheckWa().then(ok=>toast(ok?'WhatsApp app found':'WhatsApp app not found - WhatsApp Web will be used'))\">Check WhatsApp app</button></div>`)+")
s = s[:a] + NEW + "closeYearCard(cardH)+usersCard(cardH)+" + s[b:]
rep("function v_set(){const s=db.settings,T=ui.setTab||'biz';",
    "function v_set(){const s=db.settings,T=ui.setTab||'biz';ui.after=()=>{listSnaps()};")

# ---- 6. Marathi for the desktop-only strings ----
D = {
 "Backup now": "आता बॅकअप घ्या", "Open backup folder": "बॅकअप फोल्डर उघडा", "Save backup file...": "बॅकअप फाइल जतन करा...",
 "Restore from backup file": "बॅकअप फाइलमधून परत आणा", "Daily snapshots": "दैनंदिन स्नॅपशॉट",
 "This app": "हे अ‍ॅप", "Check for updates": "अपडेट तपासा", "Check WhatsApp app": "व्हॉट्सअ‍ॅप अ‍ॅप तपासा",
 "Restore": "परत आणा", "No daily snapshots yet (one is taken each day you open the app).": "अजून दैनंदिन स्नॅपशॉट नाहीत (अ‍ॅप उघडलेल्या प्रत्येक दिवशी एक घेतला जातो).",
 "One snapshot per day is kept inside the database (last 10 days). Restoring one replaces all current data, after saving the current data as a snapshot.": "डेटाबेसमध्ये दररोज एक स्नॅपशॉट ठेवला जातो (शेवटचे 10 दिवस). एक परत आणल्यास सध्याचा सर्व डेटा बदलला जातो, त्याआधी सध्याचा डेटा स्नॅपशॉट म्हणून जतन होतो.",
 "No automatic backup has completed yet. It is taken when you open the app and when you close it.": "अजून स्वयंचलित बॅकअप पूर्ण झालेला नाही. अ‍ॅप उघडताना व बंद करताना तो घेतला जातो.",
 "WhatsApp app not found - opening WhatsApp Web": "व्हॉट्सअ‍ॅप अ‍ॅप सापडले नाही - व्हॉट्सअ‍ॅप वेब उघडत आहे",
 "WhatsApp app found": "व्हॉट्सअ‍ॅप अ‍ॅप सापडले", "WhatsApp app not found - WhatsApp Web will be used": "व्हॉट्सअ‍ॅप अ‍ॅप सापडले नाही - व्हॉट्सअ‍ॅप वेब वापरले जाईल",
 "Before the last restore": "मागील रिस्टोअरपूर्वी",
}
def q(x): return "'" + x.replace("\\", "\\\\").replace("'", "\\'") + "'"
add = "".join(q(k) + ":" + q(v) + "," for k, v in D.items())
rep("'Enter PIN to open':", add + "'Enter PIN to open':")
rep(" [/^Over credit limit: (.*)$/,",
    " [/^Backup saved in Documents.*$/,m=>'बॅकअप Documents मधील Manokshmi Agrotrades Backups फोल्डरमध्ये जतन केला'],\n [/^Backup saved: (.*) - copy it to a pen drive$/,m=>`बॅकअप जतन केला: ${m[1]} - तो पेन ड्राइव्हवर कॉपी करा`],\n [/^Over credit limit: (.*)$/,")

# ---- 7. boot: licence -> database -> render ----
BOOT = r"""async function startApp(){
 try{
  if(window.ensureLicensed)await window.ensureLicensed();
  await loadAll();READY=true;
 }catch(e){
  const d=document.createElement('div');d.style.cssText='position:fixed;inset:0;z-index:99997;background:#fff;color:#b3261e;display:flex;align-items:center;justify-content:center;padding:30px;font:700 16px Arial,sans-serif;text-align:center';
  d.textContent='Agrotrades could not open its database: '+String(e&&e.message||e)+'. Your data has not been changed. Close the app and open it again; if this repeats call support on 7030600711.';document.body.appendChild(d);
  try{window.agrotradesPlog&&window.agrotradesPlog('STARTUP FAILED: '+String(e&&e.message||e))}catch(_){}
  return}
 initPerms();render();showLock();
 dailySnap().then(()=>{if(ui.view==='set')listSnaps()});
 window.agrotradesStartDesktopServices&&window.agrotradesStartDesktopServices();
}
startApp();"""
rep("initPerms();render();showLock();", BOOT)

open(dst, 'w', encoding='utf-8').write(s)
print('built', dst, len(s), 'bytes')
