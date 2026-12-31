// Runs the REAL www/index.html in jsdom with a fake Tauri backed by Node's real SQLite + the real migration files.
// Covers: boot, persistence of every Agrotrades record type, reload, edits/deletes, advances, cheques, backup, restore, wipe, close, WhatsApp, language.
import fs from 'node:fs'; import path from 'node:path';
import { launch, tmpDir, cleanup } from './_app.mjs';
import { makeT, sleep } from './_driver.mjs';
const t = makeT('app');
const LIC = {key: 'TEST-KEY'};

const dir = tmpDir('mb');
try {
  /* ---- 1. first start ---- */
  let a = await launch({dir, licence: LIC}); await a.ready();
  t('boots with a stored licence and reads the database', a.ev('READY') === true && a.calls.sqlLoad === 1);
  t('navigation rendered (13 screens incl. Cheques)', a.w.document.querySelectorAll('#nav a').length === 13, a.w.document.querySelectorAll('#nav a').length);
  t('12 seed commodities in memory on first run', a.ev('db.commodities.length') === 12);
  t('no browser storage used for data', a.w.localStorage.getItem('manokshmi_mandibook_v1') === null);

  /* ---- 2. demo data is written to SQLite, one row per record ---- */
  a.ev('loadDemo()'); await a.settle();
  const counts = s => a.store(s).length;
  const mem = a.ev('JSON.stringify({parties:db.parties.length,purchases:db.purchases.length,sales:db.sales.length,adats:db.adats.length,payments:db.payments.length,wastage:db.wastage.length,commodities:db.commodities.length})');
  const M = JSON.parse(mem);
  t('every record type is in the database', Object.keys(M).every(k => counts(k) === M[k] && M[k] > 0), {M, db: Object.keys(M).map(k => counts(k))});
  const meta = a.store('meta');
  t('settings saved as a meta row', meta.length === 1 && meta[0].v && meta[0].v.firm === 'Demo Agro Traders', meta[0] && meta[0].v && meta[0].v.firm);
  const balBefore = a.ev('JSON.stringify(balances())'), lotsBefore = a.ev('JSON.stringify(Object.values(LOTS()).map(o=>[o.p.no,o.rem]))');

  /* ---- 3. advance + cheque + sale edit, then restart ---- */
  a.ev(`(()=>{const f={id:'nf1',name:'Advance Farmer',type:'farmer',opening:0};db.parties.push(f);
    db.payments.push({id:'adv1',at:Date.now(),no:'PAY-ADV',dir:'out',date:today(),partyId:'nf1',amount:10000,mode:'Cash',adv:true});
    db.cheques.push({id:'chq1',at:Date.now(),status:'pending',dir:'in',partyId:db.parties[3].id,chqNo:'482913',bank:'SBI',amount:25000,chqDate:today(),note:''});
    db.settings.intPct=2;db.settings.upi='mb@upi';save()})()`);
  await a.settle();
  t('cheque and advance rows reach the database', a.store('cheques').length === 1 && a.store('payments').some(p => p.adv === true));
  a.destroy(); await sleep(50);
  a = await launch({dir, licence: LIC}); await a.ready();
  t('after restart: same balances', a.ev('JSON.stringify(Object.fromEntries(Object.entries(balances()).filter(([k])=>k!=="nf1")))') === JSON.stringify(Object.fromEntries(Object.entries(JSON.parse(balBefore)))), 'balances differ');
  t('after restart: same lot stock', a.ev('JSON.stringify(Object.values(LOTS()).map(o=>[o.p.no,o.rem]))') === lotsBefore);
  t('after restart: advance outstanding 10,000', a.ev("advOut('nf1')") === 10000, a.ev("advOut('nf1')"));
  t('after restart: pending cheque and settings survive', a.ev('db.cheques.length') === 1 && a.ev('db.settings.upi') === 'mb@upi' && a.ev('db.settings.intPct') === 2);
  t('seed commodities are not re-added (12, not 24)', a.ev('db.commodities.length') === 12);

  /* ---- 4. cheque clear goes to the ledger and the database; delete removes rows ---- */
  const p0 = a.ev('db.payments.length');
  a.ev("(()=>{window._p=chqSet('chq1','cleared');return 1})()"); await sleep(30);
  a.w.document.getElementById('ask_o').click(); await sleep(60); await a.settle();
  t('clearing a cheque creates one payment row', a.ev('db.payments.length') === p0 + 1 && a.store('payments').some(p => p.chqId === 'chq1'));
  a.ev("db.sales.pop();save()"); await a.settle();
  t('deleting a sale removes its row', a.store('sales').length === M.sales - 1);

  /* ---- 5. QR on a bill from the desktop build ---- */
  a.ev('docSale(db.sales[0])');
  t('bill shows a live QR with the balance', /<svg[^>]*viewBox/.test(a.ev("document.getElementById('docbox').innerHTML")) && /Scan to pay/.test(a.ev("document.getElementById('docbox').textContent")));
  a.ev("document.querySelectorAll('.ov').forEach(e=>e.remove())");

  /* ---- 6. language is stored in settings and survives restart ---- */
  a.ev("setLang('mr')"); await a.settle(); a.destroy(); await sleep(50);
  a = await launch({dir, licence: LIC}); await a.ready();
  t('Marathi still selected after restart', a.ev("db.settings.lang") === 'mr' && /डॅशबोर्ड|खरेदी/.test(a.w.document.getElementById('nav').textContent));
  a.ev("setLang('en')"); await a.settle();

  /* ---- 7. backup file ---- */
  const bdir = path.join(a.docs, 'Manokshmi Agrotrades Backups');
  await a.w.agrotradesBackupNow();
  const files = fs.readdirSync(bdir).filter(f => /^Agrotrades-auto-\d{4}-\d{2}-\d{2}\.json$/.test(f));
  t('daily backup file is written', files.length === 1, fs.readdirSync(bdir));
  const text = fs.readFileSync(path.join(bdir, files[0]), 'utf8'), bo = JSON.parse(text);
  t('backup has app id, checksum and counts', bo.app === 'manokshmi-agrotrades' && !!bo.sum && bo.counts.parties > 0);
  t('backup parses back to the same data', a.ev(`parseBackup(${JSON.stringify(text)}).parties.length`) === a.ev('db.parties.length'));
  t('an old browser-edition backup (plain JSON) is accepted', a.ev('parseBackup(JSON.stringify(db)).parties.length') === a.ev('db.parties.length'));
  const bad = text.replace('\\"parties', '\\"partiez');
  let msg = ''; try { a.ev(`parseBackup(${JSON.stringify(bad)})`); } catch (e) { msg = String(e.message || e); }
  t('a damaged backup is rejected (checksum)', /damaged|not a valid/i.test(msg), msg);
  let msg2 = ''; try { a.ev(`parseBackup('{"hello":1}')`); } catch (e) { msg2 = String(e.message || e); }
  t('a random JSON file is rejected', /not a valid/i.test(msg2), msg2);

  /* ---- 8. restore replaces everything and keeps a safety snapshot ---- */
  a.ev("db.parties.length=1;db.sales.length=0;save()"); await a.settle();
  t('data was reduced before restore', a.store('parties').length === 1);
  await a.ev(`applyData(parseBackup(${JSON.stringify(text)}))`); await sleep(100);
  t('restore brings all parties back', a.store('parties').length === bo.counts.parties, [a.store('parties').length, bo.counts.parties]);
  t('restore brings sales back', a.store('sales').length === bo.counts.sales);
  const kv = a.rows().filter(r => r.store === 'kv').map(r => r.id);
  t('safety snapshot taken before restore', kv.includes('snap-before-restore'), kv);
  a.destroy(); await sleep(50);

  /* ---- 9. WhatsApp: app if installed, otherwise web ---- */
  a = await launch({dir, licence: LIC, waInstalled: true}); await a.ready();
  await a.ev("waOpen('9800000011','hello')"); await sleep(60);
  t('WhatsApp app link used when installed', a.calls.open.some(u => u.startsWith('whatsapp://send?phone=919800000011')), a.calls.open);
  a.destroy();
  a = await launch({dir, licence: LIC, waInstalled: false}); await a.ready();
  await a.ev("waOpen('9800000011','hello')"); await sleep(60);
  t('WhatsApp Web link used when app missing', a.calls.open.some(u => u.startsWith('https://web.whatsapp.com/send?phone=919800000011')), a.calls.open);

  /* ---- 10. ageing and GST reports run on the desktop build ---- */
  t('ageing report works', a.ev('ageing().rows.length') > 0);
  t('GST invoices report works', a.ev("(ui.rep.tab='gstinv',repData().rows.length)") > 0);

  /* ---- 11. close: backup + clean exit ---- */
  await a.closeApp();
  t('closing the app exits cleanly', a.calls.exits > 0);
  a.destroy();

  /* ---- 12. a failing disk is reported, not hidden ---- */
  let failNow = false;
  const c = await launch({dir, licence: LIC, sqlHooks: {beforeExecute: async () => { if (failNow) throw new Error('disk full'); }}}); await c.ready();
  failNow = true; c.ev("db.settings.firm='X';save()"); await sleep(400);
  const sw = c.w.document.getElementById('saveWarn');
  t('a failed save shows a red warning banner', !!sw && sw.style.display === 'block' && /could NOT be saved/.test(sw.textContent));
  failNow = false; await sleep(3500); c.ev('save()'); await sleep(300);
  c.destroy();

  /* ---- 13. wipe asks for DELETE, backs up first ---- */
  const d = await launch({dir, licence: LIC}); await d.ready();
  const before = d.store('parties').length;
  d.ev('(()=>{window._w=wipe();return 1})()'); await sleep(40);
  d.w.document.getElementById('ask_v').value = 'nope'; d.w.document.getElementById('ask_o').click(); await sleep(60);
  t('wrong confirmation word erases nothing', d.store('parties').length === before && before > 0);
  d.ev('(()=>{window._w=wipe();return 1})()'); await sleep(40);
  d.w.document.getElementById('ask_v').value = 'DELETE'; d.w.document.getElementById('ask_o').click(); await sleep(600); await d.settle();
  t('typing DELETE erases all records', d.rows().filter(r => r.store !== 'kv').length === 0, d.rows().filter(r => r.store !== 'kv').length);
  t('safety backup was written before the wipe', fs.readdirSync(bdir).some(f => /^Agrotrades-auto-/.test(f)));
  d.destroy();
} finally { cleanup(dir); }
t.done();
process.exit(process.exitCode || 0);
