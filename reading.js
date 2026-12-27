(()=>{
const modal=$('#reading'),body=$('#readingBody'),picker=$('#readingTemplate'),page=$('#readingPage');
const name=$('#readingName'),face=$('#readingFace'),gamma=$('#readingGamma'),align=$('#readingAlign');
const auto=$('#readingAuto'),resume=$('#readingResume'),apply=$('#readingApply'),scan=$('#readingScan');
const message=$('#readingMessage'),remove=$('#readingDelete'),restore=$('#readingRestore');
const words={
 zh:['清早，河边的书店刚开门，老板就把一张藤椅搬到了阳光里。','我在窗边翻开书，旧车票滑了出来。','车票背面有一行很浅的铅笔字，要斜着对准光才能看清。'],
 en:['The bookseller carried a wicker chair out into the morning sun.','I sat by the window and opened my book. An old train ticket slipped out.','On the back, in faint pencil, someone had written a single line.']
};
let data,draft,lang='zh',busy=false;
const ranges=[
 ['size','字号',16,36,1],['line','行高',1.2,2.2,.01],['gap','段距',0,1.5,.05],
 ['indent','首行缩进',0,3,.1],['tracking','字距',0,.1,.01],['rule','分隔留白',.3,2,.1],['word','词距',80,140,1]
];
for(const [key,label,min,max,step] of ranges){
 const row=el('label',label),input=el('input'),out=el('output');
 Object.assign(input,{type:'range',min,max,step,id:'reading-'+key});
 out.htmlFor.add(input.id);input.setAttribute('aria-label',label);
 input.oninput=()=>{draft[lang][key]=input.valueAsNumber;edit()};
 row.append(input,out);$('#readingRanges').append(row)
}
for(const n of [1,1.1,1.2,1.25,1.3,1.35,1.4,1.45,1.5,1.6,1.7,1.8,1.9,2,2.1])gamma.add(new Option(n.toFixed(2),n));
for(const [node,key] of [[face,'font'],[gamma,'gamma'],[align,'align']]){
 node.onchange=()=>{draft[lang][key]=key==='gamma'?Number(node.value):node.value;edit();if(node===face)loadFont()}
}
const faceName=fontName=>fontName==='LXGW Neo ZhiSong Plus'?'霞鹜新致宋＋':fontName||'保留设备字体';
const loaded=new Map();
let nextFont=0;
async function loadFont(){
 const current=lang,f=draft[lang].font;
 page.style.fontFamily=lang==='zh'?'SimSun,serif':'Georgia,serif';
 const hint=$('#readingFaceHint');hint.textContent='预览使用浏览器替代字体，实际墨色以墨水屏为准。';
 if(!f)return;
 if(!loaded.has(f))loaded.set(f,(async()=>{
   if(f===data.defaults[current].font){
    try{await font(current);return 'One'+current}catch{}
   }
   const family='ReadingFace'+(++nextFont);
   try{
    document.fonts.add(await new FontFace(family,'local("'+f+'")').load())
   }catch{
    if(!data.device?.fonts.includes(f))throw Error();
    const r=await fetch('/reading/font',{method:'POST',headers:{'X-Folio':'1'},body:JSON.stringify({font:f})});
    if(!r.ok)throw Error();
    document.fonts.add(await new FontFace(family,await r.arrayBuffer()).load())
   }
   return family
 })());
 try{
  const family=await loaded.get(f);
  if(current!==lang||draft[lang].font!==f)return;
  page.style.fontFamily=family+', serif';
  hint.textContent=faceName(f)+' · 行距和墨色以墨水屏实机为准。'
 }catch{
  loaded.delete(f);
  if(f===data.defaults[current].font)delete fontLoads[current]
 }
}
function preview(){
 const p=draft[lang];
 for(const [key,,min,max,step] of ranges){
  const field=$('#reading-'+key);
  field.value=p[key];field.parentElement.hidden=key==='word'&&lang==='zh';
  field.nextElementSibling.textContent=step===1?p[key]+(key==='word'?'%':''):p[key].toFixed(2)
 }
 Object.assign(page.style,{fontSize:p.size+'px',lineHeight:p.line,letterSpacing:p.tracking+'em',
  wordSpacing:(p.word-100)/400+'em',textIndent:p.indent+'em',textAlign:p.align});
 page.style.setProperty('--gap',p.gap+'em');page.style.setProperty('--rule',p.rule+'em');
 for(const c of modal.querySelectorAll('feComponentTransfer > *'))c.setAttribute('exponent',p.gamma)
}
function selectLang(value){
 lang=value;
 modal.querySelectorAll('[data-lang]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.lang===lang));
 const cn=lang==='zh',p=draft[lang];
 $('#readingReset').textContent=cn?'恢复中文默认':'恢复英文默认';
 face.replaceChildren(...[...new Set([...data.fonts[lang],p.font])].map(f=>new Option(faceName(f),f)));
 face.value=p.font;gamma.value=p.gamma;align.value=p.align;
 page.lang=lang;page.replaceChildren(...words[lang].map(t=>el('p',t)));
 page.lastChild.before(el('hr'));page.parentElement.scrollTop=0;
 preview();loadFont()
}
modal.querySelectorAll('[data-lang]').forEach(b=>b.onclick=()=>selectLang(b.dataset.lang));
function say(text,error=false){
 message.classList.toggle('danger',error);message.textContent=text
}
function edit(){
 picker.value='editing';remove.hidden=true;say('预览中 · 尚未写入 Kindle');preview()
}
function templates(selected){
 picker.replaceChildren(new Option('页间 · 宋体微松 / Bookerly 舒展','default'));
 if(data.device?.current)picker.add(new Option('Kindle · 当前排版','current'));
 for(const [i,t] of data.favorites.entries())picker.add(new Option('★ '+t.name,i));
 const changed=new Option('正在编辑 · 自定义排版','editing');changed.disabled=true;picker.add(changed);
 picker.value=selected==='-1'?'editing':selected;remove.hidden=!data.favorites[selected]
}
function choose(selected){
 const favorite=data.favorites[selected];
 const source=favorite||(selected==='current'?data.device.current:data.defaults);
 draft={zh:{...source.zh},en:{...source.en}};name.value=favorite?.name||'';
 templates(selected);selectLang(lang)
}
picker.onchange=()=>{choose(picker.value);say('已载入中英文排版 · USB 选项单独设置')};
$('#readingReset').onclick=()=>{draft[lang]={...data.defaults[lang]};selectLang(lang);edit()};
function syncUsb(){
 const supported=!!data.device?.usbSupported;
 auto.disabled=!supported;
 if(!supported)auto.checked=false;
 resume.disabled=!auto.checked;
 if(resume.disabled)resume.checked=false;
 $('#readingUsbHint').textContent=supported?
  '插线时保存并退出 KOReader，无法识别电脑时会询问。实验性续读会在安全弹出并拔线后尝试重开原书。':
  '自动连接与续读仅供兼容的 Kindle 使用。连接后点击「重新检测」。'
}
auto.onchange=resume.onchange=()=>{syncUsb();say('USB 选项已更改 · 应用后生效')};
async function run(path,params,onDone){
 if(busy)return;
 busy=true;body.inert=true;apply.disabled=scan.disabled=true;say('处理中…');
 try{
  const previous=data?.device?.id;
  data=await api('reading'+path,params);
  const device=data.device;
  if(device?.id!==previous||path==='/restore'||path==='/apply'){
   auto.checked=!!device?.current?.usbAuto;resume.checked=!!device?.current?.resume
  }
  syncUsb();restore.hidden=!device?.canRestore;
  $('#readingDevice').textContent=device?[device.model,device.drive,data.message].filter(Boolean).join(' · '):data.message||'请用数据线连接 Kindle，再重新检测。';
  body.hidden=false;say('');onDone()
 }catch(e){say(e.message,true)}
 finally{busy=false;body.inert=false;apply.disabled=!data?.device;scan.disabled=false}
}
function reload(){
 const selected=picker.value,previous=data?.favorites[selected]?.name;
 run('',{},()=>{
  if(!draft)return choose(data.device?.current?'current':'default');
  if(previous)templates(String(data.favorites.findIndex(t=>t.name===previous)));
  else templates(selected==='current'?'editing':selected);
  loadFont()
 })
}
$('#openReading').onclick=()=>{modal.showModal();modal.scrollTop=0;reload()};
$('#closeReading').onclick=()=>modal.close();
scan.onclick=reload;
name.maxLength=36;
$('#readingSave').onsubmit=e=>{
 e.preventDefault();
 const title=name.value.trim();
 if(!title){say('请填写模板名称。',true);name.focus();return}
 if(data.favorites.some(t=>t.name===title)&&!confirm('替换已收藏的「'+title+'」中英文排版？'))return;
 run('/save',{name:title,...draft},()=>{
  templates(String(data.favorites.findIndex(t=>t.name===title)));
  say('已在本机收藏「'+title+'」· 不包含 USB 选项')
 })
};
remove.onclick=()=>{
 const title=data.favorites[picker.value]?.name;
 if(title&&confirm('删除本机收藏「'+title+'」？Kindle 中的排版会保留。')){
  run('/delete',{name:title},()=>{templates('editing');name.value='';say('已删除收藏，保留当前预览。')})
 }
};
function describe(label,p){
 return label+' · '+faceName(p.font)+' '+p.size+'　行高 '+p.line+'　段距 '+p.gap+'　墨色 '+p.gamma
}
apply.onclick=()=>{
 const device=data.device;
 if(!device)return;
 const missing=[draft.zh.font,draft.en.font].filter(f=>f&&!device.fonts.includes(f));
 const review=['应用到 '+device.model+' '+device.drive+'？','',describe('中文',draft.zh),describe('英文',draft.en),
  '插线自动连接 '+(auto.checked?'开':'关')+'　拔线自动续读 '+(resume.checked?'开':'关')];
 if(missing.length)review.push('设备未检测到 '+missing.map(faceName).join('、')+'，实际可能使用替代字体。');
 review.push('','将更新 KOReader 补丁。写入期间请勿拔线。');
 if(confirm(review.join('\n')))run('/apply',{id:device.id,...draft,usbAuto:auto.checked,resume:resume.checked},()=>{
  if(data.device?.current)choose('current');say('已写入 · 请安全弹出 Kindle，拔线后重启 KOReader。')
 })
};
restore.onclick=()=>{
 if(confirm('恢复 '+data.device.drive+' 上一次备份的补丁？当前排版和 USB 设置可能被替换。')){
  run('/restore',{id:data.device.id},()=>{choose(data.device?.current?'current':'default');say('备份已恢复，请安全弹出后重启 KOReader。')})
 }
}
})();
