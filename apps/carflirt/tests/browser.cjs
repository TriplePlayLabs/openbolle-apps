/* Actual settings component + USB chunk codec + broker/vault + actual LVGL WASM.
 * Localhost only. Serial accessor throws before any page script and must stay unused. */
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),assert=require('node:assert/strict'),{spawn}=require('node:child_process');
const app=path.resolve(__dirname,'..'),bolle=path.resolve(process.env.BOLLE_REPO||path.join(app,'../bolle')),site=path.join(bolle,'site');
const {chromium}=require(path.join(bolle,'firmware/sim/tests/node_modules/playwright-core'));
const webpack=require(require.resolve('webpack',{paths:[site]}));
(async()=>{
 const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'carflirt-browser-'));let context,backend;
 try{
  try{context=await chromium.launchPersistentContext(path.join(tmp,'profile'),{channel:'chrome',headless:true,permissions:[],args:['--disable-background-networking']});}
  catch(e){if(/executable.*(exist|found)|channel.*not found|distribution.*not found/i.test(e.message)){console.log('SKIP: system Chrome missing; no browser download');return;}throw e;}
  if(process.argv.includes('--preflight'))return;
  await context.addInitScript(()=>{window.serialAccesses=0;Object.defineProperty(Navigator.prototype,'serial',{configurable:false,get(){window.serialAccesses++;throw Error('Web Serial forbidden');}});});
  const entry=path.join(tmp,'entry.js'),loader=path.join(tmp,'css.cjs');fs.writeFileSync(loader,'module.exports=function(){return "module.exports={}"}');
  fs.writeFileSync(entry,`import React from 'react';import {createRoot} from 'react-dom/client';
import App from ${JSON.stringify(path.join(site,'src/components/AppInstellingen.js'))};
import {maakAppInstellingenUsb} from ${JSON.stringify(path.join(site,'src/components/appInstellingenUsb.mjs'))};
const id='carflirt';let io,uploaded=[];const emit=v=>{const b=new TextEncoder().encode(JSON.stringify(v));io.regel('APPINST BEGIN '+id+' '+b.length);for(let i=0;i<b.length;i+=48)io.regel('APPINST DEEL '+btoa(String.fromCharCode(...b.subarray(i,i+48))));io.regel('APPINST EINDE '+id);};
async function api(method,suffix,body){const r=await fetch('/v1/apps/installaties/'+id+suffix,{method,headers:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});if(!r.ok)throw Error('Opslaan mislukt '+r.status);return r.json();}
io=maakAppInstellingenUsb(async line=>{
 if(line==='APPINST '+id)emit(await api('GET','/instellingen'));
 else if(line.startsWith('APPINST BEGIN ')){uploaded=[];io.regel('APPINST ok');}
 else if(line.startsWith('APPINST DEEL ')){uploaded.push(...Uint8Array.from(atob(line.slice(13)),c=>c.charCodeAt(0)));io.regel('APPINST ok');}
 else if(line==='APPINST EINDE'){window.uploadBytes=uploaded.length;emit(await api('PUT','/instellingen',JSON.parse(new TextDecoder().decode(Uint8Array.from(uploaded)))));uploaded.fill(0);}
 else if(line==='ONTKOPPEL '+id){await api('DELETE','/koppeling');io.regel('APPINST ONTKOPPELD '+id);}
 else if(line==='APPINST STOP')io.regel('APPINST ok');
});
createRoot(document.getElementById('root')).render(<App id={id} client={{current:io}} verbonden={true} bezig={false} onChanged={()=>{}}/>);
window.startSim=async()=>{
 const {default:BolleSim}=await import(/* webpackIgnore: true */ '/bollesim.js');window.logoRequests=[];
 window.S=await BolleSim({print:()=>{},printErr:()=>{},opPluginsVraag:()=>{},opLogoVraag:(id,v,px)=>logoRequests.push({id,v,px})});
 window.fixtures=await(await fetch('/fixtures')).json();
 S.ccall('bs_opdracht',null,['string'],['driving=0']);S.ccall('bs_opdracht',null,['string'],['wait=2000']);
 window.loadState=async(kind)=>{
  const block=fixtures[kind];S.ccall('bs_plugins','string',['string'],[JSON.stringify({lijst:[{id:'carflirt',naam:'CarFlirt',picto:'hart',meter:-1,stilstaand:true,verversen_s:5}],blok:{id:'carflirt',...block}})]);
  S.ccall('bs_opdracht',null,['string'],['cmd=open plugin carflirt']);S.ccall('bs_tick',null,['number'],[500]);
  const image=new Image();image.src='/portrait.png';await image.decode();for(let attempt=0;attempt<6;attempt++){const requests=logoRequests.splice(0);
  for(const q of requests){const c=document.createElement('canvas');c.width=c.height=q.px;const g=c.getContext('2d');g.drawImage(image,0,0,q.px,q.px);S.ccall('bs_logo','string',['string','string','number','array','number'],[q.id,q.v,q.px,g.getImageData(0,0,q.px,q.px).data,q.px*q.px*4]);}
  S.ccall('bs_tick',null,['number'],[200]);}
  window.paint();return S.ccall('cf_labels','string',[],[]);
 };
 window.paint=()=>{const ptr=S.ccall('bs_fb','number',[],[]);document.getElementById('bolle').getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(S.HEAPU8.slice(ptr,ptr+466*466*4)),466,466),0,0);};
};`);
  await new Promise((resolve,reject)=>webpack({mode:'development',devtool:false,entry,output:{path:tmp,filename:'bundle.js'},resolve:{modules:[path.join(site,'node_modules')]},module:{rules:[{test:/\.css$/,use:[loader]},{test:/\.js$/,exclude:/node_modules/,use:[{loader:require.resolve('babel-loader',{paths:[site]}),options:{babelrc:false,configFile:false,plugins:[[require.resolve('@babel/plugin-transform-react-jsx',{paths:[site]}),{runtime:'automatic'}]]}}]}]}},(err,stats)=>err||stats.hasErrors()?reject(err||Error(stats.toString({all:false,errors:true}))):resolve()));
  backend=spawn('python3',[path.join(__dirname,'browser_fixture.py'),'--bolle',bolle,'--bundle',path.join(tmp,'bundle.js'),'--wasm',path.join(bolle,'firmware/sim/build_carflirt/web')],{stdio:['ignore','pipe','pipe']});
  let output='',error='';backend.stderr.on('data',b=>error+=b);
  const port=await new Promise((resolve,reject)=>{backend.stdout.on('data',b=>{output+=b;if(output.includes('\n'))resolve(JSON.parse(output.split('\n')[0]).port);});backend.once('error',reject);backend.once('exit',()=>reject(Error(error)));});
  const origin='http://127.0.0.1:'+port;let external=0;
  await context.route('**/*',route=>{if(new URL(route.request().url()).origin!==origin){external++;return route.abort();}return route.continue();});
  const page=await context.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));await page.goto(origin);
  await page.getByRole('button',{name:'Instellen',exact:true}).click();
  for(const key of ['aan','volwassen','delen','bijnaam','kenteken','nummer','foto'])await page.locator('#app-carflirt-'+key).waitFor();
  await page.locator('#app-carflirt-aan').check();await page.locator('#app-carflirt-volwassen').check();await page.locator('#app-carflirt-delen').check();
  await page.locator('#app-carflirt-bijnaam').fill('TestVos');await page.locator('#app-carflirt-kenteken').fill('DEMO01');await page.locator('#app-carflirt-nummer').fill('0600000000');
  await page.locator('#app-carflirt-foto').setInputFiles(path.join(__dirname,'portrait.png'));await page.getByText('Foto klaar om op te slaan.').waitFor();
  await page.getByRole('button',{name:'Opslaan',exact:true}).click();await page.getByText('Opgeslagen.',{exact:true}).waitFor();
  assert.ok(await page.evaluate(()=>uploadBytes>500&&uploadBytes<=16384));for(const key of ['kenteken','nummer','foto'])assert.equal(await page.locator('#app-carflirt-'+key).inputValue(),'');
  let saved=await(await fetch(origin+'/check')).json();assert.ok(saved.geheim_ingesteld.foto);assert.equal(saved.plaintext_secret,false);assert.ok(!JSON.stringify(saved).includes('0600000000'));console.log('PASS photo: real manifest/form, re-encode, USB chunks <=16 KiB, encrypted vault, no secret readback');
  await page.getByRole('button',{name:'Ontkoppelen',exact:true}).click();await page.getByText('Alle gegevens van deze app zijn gewist.').waitFor();saved=await(await fetch(origin+'/check')).json();assert.equal(saved.waarden.aan,false);assert.equal(saved.waarden.bijnaam,undefined);assert.ok(Object.values(saved.geheim_ingesteld).every(x=>!x));console.log('PASS unlink: photo, plate, phone and nickname wiped');
  await page.evaluate(()=>startSim());let labels=await page.evaluate(()=>loadState('ontmoeten'));assert.ok(labels.includes('Zwaai'));assert.ok(labels.includes('Flirt'));assert.ok(labels.includes('TestVos'));assert.ok(labels.includes('DEMO01'));assert.ok(!labels.includes('0600000000'));await page.locator('#bolle').screenshot({path:path.join(app,'afbeeldingen/ontmoeten.png')});
  labels=await page.evaluate(()=>loadState('verbonden'));assert.ok(labels.includes('0600000000'));assert.ok(!labels.includes('Zwaai'));await page.locator('#bolle').screenshot({path:path.join(app,'afbeeldingen/verbonden.png')});console.log('PASS WASM: actual app blocks render profile and mutual connection');
  for(const uncertain of ['fix=0','speed=5']) {
    const hidden=await page.evaluate(command=>{S.ccall('bs_opdracht',null,['string'],[command]);S.ccall('bs_tick',null,['number'],[200]);S.ccall('bs_tick',null,['number'],[200]);return S.ccall('cf_labels','string',[],[]);},uncertain);
    assert.ok(hidden.includes('Kijk als je stilstaat'));assert.ok(!hidden.includes('0600000000'));assert.ok(!hidden.includes('TestVos'));
    await page.evaluate(()=>{S.ccall('bs_opdracht',null,['string'],['fix=1']);S.ccall('bs_opdracht',null,['string'],['speed=0']);S.ccall('bs_tick',null,['number'],[200]);S.ccall('bs_tick',null,['number'],[200]);});
  }
  console.log('PASS uncertain motion: GPS loss and creeping speed hide cached personal data');
  labels=await page.evaluate(()=>{S.ccall('bs_opdracht',null,['string'],['driving=1']);S.ccall('bs_tick',null,['number'],[500]);paint();return S.ccall('cf_labels','string',[],[]);});
  assert.ok(labels.includes('Kijk als je stilstaat'),'Driving labels: '+labels);assert.ok(!labels.includes('0600000000'));assert.ok(!labels.includes('TestVos'));await page.locator('#bolle').screenshot({path:path.join(app,'afbeeldingen/rijden.png')});assert.equal(await page.evaluate(()=>serialAccesses),0);assert.equal(external,0);assert.deepEqual(errors,[]);console.log('PASS driving: cached number/profile immediately hidden; navigator.serial accesses=0; external requests=0');
  await page.evaluate(()=>{S.ccall('bs_opdracht',null,['string'],['driving=0']);S.ccall('bs_tick',null,['number'],[500]);});
  const extra=process.env.CARFLIRT_SHOTS;if(extra){ // optional review shots (night theme, wave-only, incoming flirt); not part of the repo images
    for(const night of [0,1]){await page.evaluate(n=>{S.ccall('bs_opdracht',null,['string'],['night='+n]);S.ccall('bs_opdracht',null,['string'],['hour='+(n?23:12)]);S.ccall('bs_tick',null,['number'],[1500]);},night);
      for(const kind of ['ontmoeten','verbonden','zwaaien','flirt','vergelijk']){await page.evaluate(k=>loadState(k),kind);await page.evaluate(()=>{S.ccall('bs_tick',null,['number'],[1200]);paint();});await page.locator('#bolle').screenshot({path:path.join(extra,kind+(night?'-nacht':'-dag')+'.png')});}}
    await page.evaluate(()=>{S.ccall('bs_opdracht',null,['string'],['night=0']);S.ccall('bs_tick',null,['number'],[1500]);});
  }
  console.log('CarFlirt browser: 5 passed, 0 failed');
 }finally{if(context)await context.close();if(backend&&backend.exitCode===null){backend.kill();await new Promise(r=>backend.once('exit',r));}fs.rmSync(tmp,{recursive:true,force:true});}
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
