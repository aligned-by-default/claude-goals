// renders each caption as a 1440x120 PNG band
const {chromium}=require(process.env.PWC);const fs=require('fs');
const {texts}=JSON.parse(fs.readFileSync(__dirname+'/captimeline.json'));
(async()=>{const b=await chromium.launch({executablePath:process.env.CHROME,args:['--no-sandbox']});
const p=await b.newPage({viewport:{width:1440,height:120}});fs.mkdirSync(__dirname+'/caps',{recursive:true});
for(let i=0;i<texts.length;i++){
 await p.setContent(`<html><body style="margin:0;width:1440px;height:120px;background:#141413;display:flex;align-items:center;justify-content:center"><div style="font:500 30px/1.3 Inter,ui-sans-serif,system-ui,sans-serif;color:#f5f4ef;text-align:center;max-width:1300px">${texts[i].replace(/&/g,'&amp;').replace(/</g,'&lt;')}</div></body></html>`);
 await p.screenshot({path:`${__dirname}/caps/c${i}.png`});}
await b.close();})();
