// Owner Dec 27: closed Booking properties are read too (after the open ones). node tests/month_closed_check.js
const assert=require('assert'),path=require('path');
const fs=require('fs');const src=fs.readFileSync(path.join(__dirname,'../chrome_extension/background.js'),'utf8');
const a=src.indexOf("if (msg?.type === 'month-hotels')"),b=src.indexOf("if (msg?.type === 'month-done')");
const D=src.match(/const DROPPED = .*?;/)[0];
let store={hpMonth:{tabId:1,hotels:['a'],i:0,rows:0,created:[],gone:[]}};
const chrome={storage:{local:{get:async()=>JSON.parse(JSON.stringify(store)),set:async o=>Object.assign(store,o)}}};
const f=new Function('chrome','msg','sender','sendResponse',D+src.slice(a,b));
const go=m=>new Promise(r=>f(chrome,m,{tab:{id:1}},r));
(async()=>{
 let r=await go({type:'month-hotels',open:['1','2'],closed:['16980252','17941312','2']});assert.equal(r.hotels.join(),'1,2,16980252');
 r=await go({type:'month-step',created:[],gone:[],rows:3});assert.deepEqual([r.i,r.rows],[1,3]);
 store.hpMonth.hotels=['17868176','17941312'];r=await go({type:'month-hotels',open:null,closed:[]});assert.equal(r.hotels.join(),'17868176');console.log('ALL OK');
})();
