const {chromium}=require('playwright'),fs=require('fs');const V=__dirname,FPS=30;
(async()=>{const b=await chromium.launch();const open=async()=>{const p=await b.newPage({viewport:{width:1080,height:1920}});p.on('pageerror',e=>console.log('ERR',e.message));await p.goto('file://'+V+'/index.html');
await p.evaluate(async()=>{const s=S.toString()+[...document.scripts].map(x=>x.textContent).join('');await document.fonts.load('80px Jua',window.__txt||'토');for(let t=0;t<END;t+=.25){frame(t);await document.fonts.load('80px Jua',document.getElementById('v').textContent||'토')}await document.fonts.ready});return p};
if(process.argv[2]=='still'){const p=await open();fs.mkdirSync(V+'/stills',{recursive:true});for(const t of [0,1,5,7.2,10.2,12.6,15.8,20.2,22.6,27.5,30.2]){await p.evaluate(t=>frame(t),t);await p.screenshot({path:`${V}/stills/${String(t*10).padStart(4,'0')}.png`})}
console.log('font ok',await p.evaluate(()=>document.fonts.check('80px Jua','토마토냉장고')))}
else{fs.mkdirSync(V+'/frames',{recursive:true});const n=await(await open()).evaluate(()=>Math.round(END*30));let k=0;await Promise.all([1,2,3,4].map(async()=>{const p=await open();while(k<n){const i=k++;await p.evaluate(t=>frame(t),i/FPS);await p.screenshot({path:`${V}/frames/${String(i).padStart(5,'0')}.jpg`,type:'jpeg',quality:92})}}));console.log('frames',n)}
await b.close()})()
