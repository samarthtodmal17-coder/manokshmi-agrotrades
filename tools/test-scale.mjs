// 3 years of heavy daily use in the REAL desktop build: save speed, restart/load speed, year-close persistence.
import { launch, tmpDir, cleanup } from './_app.mjs';
import { makeT, sleep } from './_driver.mjs';
const t = makeT('scale'); const LIC = {key: 'TEST-KEY'}; const dir = tmpDir('scale');
try {
  let a = await launch({dir, licence: LIC}); await a.ready();
  a.ev(`(()=>{let seed=11;const R=()=>{seed=(seed*1664525+1013904223)>>>0;return seed/4294967296};const ri=(x,y)=>Math.floor(R()*(y-x+1))+x;
   for(let i=0;i<400;i++)db.parties.push({id:'f'+i,name:'Farmer '+i,type:'farmer',village:'V'+(i%30),phone:'98'+ri(10000000,99999999),opening:0});
   for(let i=0;i<100;i++)db.parties.push({id:'b'+i,name:'Buyer '+i,type:'buyer',phone:'97'+ri(10000000,99999999),opening:0});
   const com=db.commodities;let at=1;const lots=[];
   for(let d=1095;d>=0;d--){const ds=addDays(today(),-d);
    for(let k=0;k<ri(6,10);k++){const c=com[ri(0,com.length-1)];const o=calcPurchase({commId:c.id,unit:c.unit,gross:ri(800,6000),tare:5,dedPct:0,rate:ri(800,9000),hamali:50,tolai:10,otherDed:0,freight:0});const id='p'+at;db.purchases.push({id,at:at++,no:'P'+at,date:ds,partyId:'f'+ri(0,399),paid:Math.round(o.payable*R()),mode:'Cash',...o});lots.push({id,rem:o.net,p:db.purchases[db.purchases.length-1]})}
    for(let k=0;k<ri(6,10);k++){const lo=lots.filter(x=>x.rem>100).slice(0,40);if(!lo.length)break;const l=lo[ri(0,lo.length-1)];const q=Math.min(l.rem,ri(100,1500));const ln={lotId:l.id,commId:l.p.commId,unit:l.p.unit,qty:q,rate:ri(900,10000),costKg:l.p.costKg,gst:0,bags:0,grade:''};const s=calcSale({lines:[ln],freight:0,hamali:0,otherCh:0,received:0,supply:'intra'});s.received=Math.round(s.total*R());db.sales.push({id:'s'+at,at:at++,no:'S'+at,date:ds,partyId:'b'+ri(0,99),mode:'UPI',...s});l.rem-=q}
    for(let k=0;k<4;k++){const inn=R()<.5;db.payments.push({id:'y'+at,at:at++,no:'V'+at,dir:inn?'in':'out',date:ds,partyId:inn?'b'+ri(0,99):'f'+ri(0,399),amount:ri(500,30000),mode:'Cash'})}}
  })()`);
  const N = a.ev('db.purchases.length+db.sales.length+db.payments.length');
  let t0 = Date.now(); a.ev('save()'); await a.settle(); const bulk = Date.now() - t0;
  t('bulk write of ' + N + ' records into SQLite finishes', a.store('purchases').length === a.ev('db.purchases.length'), bulk + ' ms');
  console.log('  bulk save ms', bulk);
  // single-edit save time (the everyday case)
  t0 = Date.now(); a.ev("db.payments.push({id:'one',at:9e12,no:'V-1',dir:'in',date:today(),partyId:'b1',amount:100,mode:'Cash'});save()"); const one = Date.now() - t0; await a.settle();
  console.log('  one-edit save() blocking ms', one); t('a single save does not block the screen for more than 1.5 s', one < 1500, one);
  const bal = a.ev('JSON.stringify(balances())'), cash = a.ev('cashInHand()');
  a.destroy(); await sleep(50);
  t0 = Date.now(); a = await launch({dir, licence: LIC}); await a.ready(); const boot = Date.now() - t0; console.log('  restart ms', boot);
  t('restart loads all records and balances match', a.ev('JSON.stringify(balances())') === bal && a.ev('cashInHand()') === cash);
  t('restart takes under 15 s', boot < 15000, boot);
  // year close persists
  const keepBal = a.ev('JSON.stringify(balances())'), keepCash = a.ev('cashInHand()'), keepLots = a.ev('JSON.stringify(Object.values(LOTS()).filter(o=>o.rem>0.001).map(o=>Math.round(o.rem)).sort((x,y)=>x-y).reduce((q,x)=>q+x,0))');
  a.ev("window.askText=async()=>addDays(today(),-400);window.agrotradesBackupNow=async()=>{}");
  a.ev("(()=>{window._p=closeYear();return 1})()");
  await sleep(300); try { a.w.document.getElementById('ask_o') && a.w.document.getElementById('ask_o').click(); } catch (e) {}
  await sleep(2500); await a.settle();
  const after = a.ev('db.purchases.length+db.sales.length+db.payments.length');
  t('year close removed old records in memory', after < N * 0.7, after + ' of ' + N);
  t('database rows match memory after close', a.store('purchases').length === a.ev('db.purchases.length') && a.store('sales').length === a.ev('db.sales.length') && a.store('payments').length === a.ev('db.payments.length'));
  const bal2 = a.ev('JSON.stringify(balances())');
  t('balances unchanged by close', bal2 === keepBal);
  t('cash unchanged by close', a.ev('cashInHand()') === keepCash, [a.ev('cashInHand()'), keepCash]);
  t('unsold stock unchanged by close', a.ev('JSON.stringify(Object.values(LOTS()).filter(o=>o.rem>0.001).map(o=>Math.round(o.rem)).sort((x,y)=>x-y).reduce((q,x)=>q+x,0))') === keepLots);
  a.destroy(); await sleep(50);
  a = await launch({dir, licence: LIC}); await a.ready();
  t('after restart the closed year stays closed and balances match', a.ev('JSON.stringify(balances())') === keepBal && a.ev('db.settings.closes.length') === 1 && a.ev('db.purchases.length+db.sales.length+db.payments.length') === after);
  a.destroy();
} finally { cleanup(dir); }
t.done();
process.exit(process.exitCode || 0);
