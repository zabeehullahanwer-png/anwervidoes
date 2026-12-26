// node render_poster.js out.png ["price=150&contact=0300 0000000"]   (1080x1350 at 2x)
const {chromium}=require('playwright'),path=require('path');
(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:1080,height:1350},deviceScaleFactor:2});
await p.goto('file://'+path.resolve(__dirname,'poster_thania.html')+(process.argv[3]?'?'+process.argv[3]:''));await p.evaluate(()=>document.fonts.ready);
// anything wider than its card or outside the page is an error
console.log(await p.evaluate(()=>[...document.querySelectorAll('.p span,.p b,#pill,#h0,#h1,#h2,#hb,#h3,#ft,#fw')].map(e=>{const r=e.getBoundingClientRect(),g=document.createRange();g.selectNodeContents(e);const t=g.getBoundingClientRect(),c=(e.closest('.p')||document.body).getBoundingClientRect();return t.left<c.left+10||t.right>c.right-10?e.textContent+' overflows':''}).filter(Boolean).join('\n')||'fits'));
await p.screenshot({path:process.argv[2]});await b.close()})();
