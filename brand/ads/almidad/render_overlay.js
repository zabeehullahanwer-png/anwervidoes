// node render_overlay.js cfg.json outdir shard shards [t1,t2,...]  -> transparent PNG per frame (identical frames are linked)
const {chromium}=require('playwright'),fs=require('fs'),path=require('path');
(async()=>{const[,,cf,od,k,n,ts]=process.argv,c=JSON.parse(fs.readFileSync(cf));fs.mkdirSync(od,{recursive:true});
const b=await chromium.launch(),p=await b.newPage({viewport:{width:1080,height:1920}});
await p.goto('file://'+path.resolve(__dirname,'overlay.html')+(c.contact?'?contact='+encodeURIComponent(c.contact):''));await p.evaluate(()=>document.fonts.ready);await p.evaluate(c=>cfg(c),c);
const snap=async(t,f)=>p.screenshot({path:f,omitBackground:true});
if(ts){for(const t of ts.split(',')){await p.evaluate(t=>seek(t),+t);await snap(+t,`${od}/t_${t}.png`)}}
else{const N=c.frames,a=Math.floor(N*k/n),z=Math.floor(N*(+k+1)/n);let last='',lf='';
for(let i=a;i<z;i++){const f=`${od}/${String(i).padStart(4,'0')}.png`,key=await p.evaluate(t=>seek(t),i/24);if(key===last)fs.copyFileSync(lf,f);else await snap(0,f);last=key;lf=f}}
await b.close()})();
