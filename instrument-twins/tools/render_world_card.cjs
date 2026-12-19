// Serve the repository on localhost and pass the /twins/ URL as the first argument.
// Requires playwright-core and Chrome only when updating the share card.
const {chromium}=require('playwright-core');
const path=require('node:path');

async function render() {
  const url=new URL(process.argv[2] || 'http://127.0.0.1:8000/twins/');
  if(!['localhost','127.0.0.1','[::1]'].includes(url.hostname))throw Error('Use a local preview');
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--enable-unsafe-swiftshader']});
  try {
    const p=await browser.newPage({viewport:{width:1200,height:675},deviceScaleFactor:4/3});
    url.hash='gallery';
    await p.goto(url.href);
    await p.frameLocator('#room').locator('.tag').first().waitFor();
    const h=p.frame({name:'openrsi-embed'});
    await p.locator('#intro').waitFor();
    await h.waitForFunction(()=>window.hallReady==='3d');
    await p.addStyleTag({content:`
    body{display:block;overflow:hidden;background:#fff;letter-spacing:-.01em}
    body header{display:block;width:100%;position:absolute;left:0;top:0;padding:52px 56px;border:0}
    .brand{font-size:28px;gap:12px}.brand svg{width:39px;height:39px}
    nav,footer,#tourControls,#browse,#intro>*{display:none}
    #intro h1,#intro .lede{display:block}
    main{padding:0}#gallery{padding:0;display:block}#intro{position:absolute;left:56px;top:170px;width:350px;z-index:4}
    #intro h1{font-size:74px;line-height:.99;letter-spacing:-.052em;font-weight:300;color:#15181d}
    #intro .lede{margin-top:37px;line-height:1.45;font-size:25px;font-weight:350;color:#435568;letter-spacing:-.025em}
    #exhibit{position:absolute;left:373px;top:43px;width:817px;mask-image:linear-gradient(90deg,transparent,#000 10%,#000 92%,transparent)}
    .viewport{height:560px}
    footer{display:flex;position:absolute;bottom:0;gap:0;width:100%;padding:25px 56px 36px;border:0;font-size:18px;color:#4a5563}
    footer>a{display:none}
    footer span:last-of-type{font-size:17px;color:#536a80}
    `});
    await p.evaluate(()=>{document.querySelector('#intro h1').textContent='Digital twins';const stats=document.querySelectorAll('#proofList b');document.querySelector('#intro .lede').replaceChildren(stats[0].textContent+' catalog entries',document.createElement('br'),stats[1].textContent+' simulation classes');document.querySelector('footer span').textContent='di-omics.github.io/autonomous-lab-instruments/twins/';document.querySelector('footer span:last-of-type').textContent='Simulation only';});
    await h.addStyleTag({content:'#tags{display:none}'});
    await p.waitForTimeout(340);
    await p.screenshot({path:path.resolve(__dirname,'../../twins/card.png')});
  } finally { await browser.close(); }
}
render().catch(error=>{ console.error(error); process.exitCode=1; });
