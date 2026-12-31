// Optional. Keep the browser offline. Supply CHROME_PATH for a system Chromium.
const {chromium}=require('playwright');
const {resolve,join}=require('node:path');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');

async function exportReport(dir) {
  const browser=await chromium.launch({
    executablePath:process.env.CHROME_PATH||undefined,
    headless:true,
    args:['--disable-background-networking','--disable-extensions']
  });
  try {
    const page=await browser.newPage({viewport:{width:1600,height:960},deviceScaleFactor:2,offline:true});
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    await page.goto(pathToFileURL(join(dir,'report.html')).href);
    await page.evaluate(()=>document.fonts.ready);
    await page.addStyleTag({content:'@media screen{.canvas{width:1600px!important;box-shadow:none}main{overflow:visible;padding:0}header{display:none}g[tabindex]{pointer-events:none}}'});
    const tabs=page.locator('.tab');
    const count=await tabs.count();
    assert(count>0,'Missing flow-report tabs');
    for (let i=0;i<count;i++) {
      await tabs.nth(i).evaluate(b=>b.click());
      const sheet=page.locator('.sheet:visible');
      assert.equal(await sheet.count(),1);
      const svg=sheet.locator('svg');
      const issues=await svg.evaluate(root=>{
        const problems=[];
        const labels=Array.from(root.querySelectorAll('text')).map(e=>[e,e.getBBox()]);
        for(const [el,b] of labels){
          const cap=Number(el.dataset.limit);
          if((cap && b.width>cap+4)||b.x<0||b.y<0||b.x+b.width>1600||b.y+b.height>root.viewBox.baseVal.height){
            problems.push('label outside bounds '+el.textContent);
          }
          for(const [other,r] of labels){
            if(other===el)break;
            if(Math.min(b.x+b.width,r.x+r.width)-Math.max(b.x,r.x)>1 &&
              Math.min(b.y+b.height,r.y+r.height)-Math.max(b.y,r.y)>3){
              problems.push('overlap '+el.textContent+' / '+other.textContent);
            }
          }
        }
        return problems;
      });
      errors.push(...issues.map(s=>'Chart '+(i+1)+' '+s));
      const name=await sheet.getAttribute('data-file');
      assert(/^flow-\d+\.svg$/.test(name));
      await svg.screenshot({path:join(dir,name.replace('.svg','.png'))});
      console.log(name,await svg.locator('[data-node]').count(),'nodes');
    }
    await page.pdf({path:join(dir,'flows.pdf'),printBackground:true,preferCSSPageSize:true});
    if(await page.locator('#report section').count()){
      await page.locator('#toggle').evaluate(el=>el.click());
      await page.pdf({path:join(dir,'report.pdf'),format:'A4',landscape:true,printBackground:true});
    }
    assert.deepEqual(errors,[],'Review layout before delivery: '+errors.join(', '));
  } finally {await browser.close()}
}
if(!process.argv[2])throw Error('Usage: node scripts/export.cjs OUTPUT_DIRECTORY');
exportReport(resolve(process.argv[2])).catch(e=>{console.error(e);process.exitCode=1});
