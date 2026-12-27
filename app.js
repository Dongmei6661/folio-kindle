const $=s=>document.querySelector(s);
const entry=location.hash.slice(1);
history.replaceState(null,'','/');
let tab='home',state={queue:[]},seq=0,timer,items=[],installer;
function drawPages(){
 let art='<g fill="none" stroke="currentColor" stroke-width="1.2" stroke-linejoin="round">';
 for(let side of [-1,1]){
  art+='<g transform="translate(230,0) scale('+side+',1)">';
  art+='<path stroke-width="3" d="M0 204Q92 174 212 184L183 63"/>';
  for(let i=0;i<=30;i++){
   let t=i/30, x=204-82*t*t,y=179-65*t,b=171-47*t;
   art+='<path d="M0 197 C54 '+b+' '+(110-40*t)+' '+(143-103*t)+' '+x+' '+y+
    ' L'+(x-29+20*t)+' '+(y-108+13*t)+
    ' C'+(114-42*t)+' '+(47-86*t)+' 47 '+(63-53*t)+' 0 92"/>';
  }
  art+='</g>';
 }
 art+='<path d="M230 92V201" stroke-width="2"/></g>';
 for(const [x,y,r] of [[33,27,10],[397,6,5],[420,34,9]]){
  art+='<path fill="currentColor" transform="translate('+x+' '+y+') scale('+r/10+')" d="M0 -12Q1 0 10 0Q1 0 0 12Q-1 0-10 0Q-1 0 0-12"/>';
 }
 $('#pages').innerHTML=art;
}
drawPages();
function switchTab(name){
 tab=name;seq++;
 const area=['local','more','compare'].includes(tab)?'discover':tab==='queue'?'device':tab;
 document.body.dataset.page=area;
 for(const b of document.querySelectorAll('.tabs button,.modes button')){
  b.classList.toggle('active',b.id===area||b.id===tab);
  if(b.classList.contains('active'))b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');
 }
 for(const [id,scope] of Object.entries({room:'home',equipment:'device',shelf:'library',sync:'journal',bookTools:'discover'}))$('#'+id).hidden=area!==scope;
 $('#finder').hidden=!['local','more'].includes(name);
 $('#results').hidden=area!=='discover'&&tab!=='queue';
 $('#q').placeholder=name==='more'?'在 Open Library 搜索书名':'搜索书名或作者';
 $('#intro').hidden=name==='more';
 if(name!=='queue')window.scrollTo(0,0);
 if(area==='device')devices();
 if(area==='library')refreshInbox();
}
function bookCover(b){
 const han=/[一-鿿]/.test(b.title),cover=el('div','','book'+(han?' zh':''));
 cover.dataset.tone=String([...b.title].reduce((a,c)=>a+c.codePointAt(0),0)%4);
 cover.setAttribute('aria-hidden','true');
 cover.append(el('span',han?b.title.split(/[（(：:]/)[0].slice(0,5):b.title.split(/\s+/).slice(0,3).join(' ').slice(0,21)));
 return cover;
}
function bookInfo(b){
 const copy=el('div','','description');
 copy.append(el('h3',b.title),el('div',b.author,'meta'));
 if(b.percent!==null){
  const track=el('progress');track.value=b.percent;track.max=100;
  copy.append(track,el('small','阅读进度　'+b.percent+'%'));
 }else copy.append(el('small','暂无进度记录'));
 return copy
}
let inboxData={rows:[]},inboxMode='allBooks';
const arrival={review:'待确认',queued:'等待收书',delivered:'已送达',error:'无法导入',duplicate:'重复已跳过',ignored:'已忽略',cancelled:'已取消'};
const pendingReview=r=>r.status==='review'||r.status==='error';
function shelfView(mode){
 inboxMode=mode;
 for(const b of document.querySelectorAll('#shelfModes button')){
  b.classList.toggle('active',b.id===mode);b.setAttribute('aria-pressed',String(b.id===mode))
 }
 $('#bookList').hidden=mode!=='allBooks';$('#inbox').hidden=mode==='allBooks';
 if(mode!=='allBooks'){drawInbox();refreshInbox()}
}
for(const id of ['allBooks','incoming','needsReview'])$('#'+id).onclick=()=>shelfView(id);
$('#openInbox').onclick=()=>api('inbox/open').catch(e=>toast(e.message));
$('#copyInbox').onclick=async()=>{
 try{await navigator.clipboard.writeText(inboxData.folder);toast('已复制收件箱路径')}
 catch{toast('请选中下方路径复制')}
};
async function refreshInbox(){
 try{
  const data=await api('inbox');
  if(JSON.stringify(data)===JSON.stringify(inboxData)&&$('#inboxError').hidden)return;
  inboxData=data;
  const count=data.rows.filter(pendingReview).length;
  $('#inboxCount').textContent=count;$('#inboxCount').hidden=!count;
  $('#library').toggleAttribute('data-alert',!!count||!!data.error);
  $('#library').setAttribute('aria-label',data.error?'书架，收件箱异常':count?'书架，'+count+' 本待查看':'书架');
  $('#booksTotal').textContent=items.length+' 本'+(count?' · '+count+' 待查看':'');
  if(inboxMode!=='allBooks')drawInbox()
 }catch(e){$('#inboxError').hidden=false;$('#inboxError').textContent=e.message}
}
function drawInbox(){
 const {folder,rows,waiting,error}=inboxData,box=$('#inboxRows');
 $('#openInbox').hidden=$('#copyInbox').hidden=!folder;
 $('#inboxPath').textContent=folder||'';
 $('#inboxError').textContent=error||'';$('#inboxError').hidden=!error;
 const count=rows.filter(pendingReview).length;
 $('#inboxSummary').textContent=waiting?'正在等待 '+waiting+' 个文件写入完成':count?count+' 本需要你查看':rows.length?'已处理 '+rows.length+' 个文件':'等待第一本书';
 const shown=inboxMode==='needsReview'?rows.filter(pendingReview):rows;
 box.replaceChildren();
 if(!shown.length){box.append(el('p',inboxMode==='needsReview'?'没有待确认的书。':'页间运行时会自动检查新文件，无需手动导入。','empty'));return}
 for(const row of shown){
  const entry=el('article','','arrival'),head=el('div','','row'),ops=el('div','','actions'),detail=el('div','','info');
  const status=el('strong',arrival[row.status],pendingReview(row)?'danger':'badge');
  head.append(el('h3',row.title||row.name),status);entry.append(head);
  const fields=[row.author,row.translator?'译者 '+row.translator:'',row.publisher,row.score!=null?row.score+' 分':'',row.title?row.name:''];
  entry.append(el('div',fields.filter(Boolean).join(' · '),'meta'));
  if(pendingReview(row)||row.status==='duplicate')entry.append(el('p',row.reasons.join(' · '),'reason'));
  if(row.id&&row.status!=='duplicate'){
   if(['review','cancelled','ignored'].includes(row.status))ops.append(btn('确认发送',async()=>{
    if(!confirm('将「'+row.name+'」加入 Kindle 队列？\n'+row.reasons.join(' · ')))return;
    const out=await api('send',{id:row.id});toast(out.sent?'此版本已送达':'已加入传书队列');await refreshInbox();await refresh()
   },'primary'));
   if(row.status==='queued')ops.append(btn('取消排队',async()=>{
    await api('cancel',{id:row.digest});await refreshInbox();await refresh()
   }));
   ops.append(btn('质检与试读',async b=>{
    if(detail.childElementCount){detail.hidden=!detail.hidden}
    else{const info=await inspectBook(row);renderInfo(info,detail);detail.hidden=false}
    b.textContent=detail.hidden?'质检与试读':'收起详情'
   }));
   const same=rows.filter(r=>r.id&&r.work===row.work&&r.status!=='duplicate'&&r.status!=='ignored');
   if(row.status==='review'&&same.length>1)ops.append(btn('对比同名版本',async()=>{
    if(picked.size&&[...picked.values()].some(b=>b.work!==row.work)&&!confirm('用这些同名版本替换当前选版列表？'))return;
    const versions=await Promise.all(same.slice(0,6).map(inspectBook));
    picked.clear();versions.forEach(pick);compare();
    if(same.length>6)toast('已列出最近的六个同名版本')
   }))
  }
  if(pendingReview(row))ops.append(btn('忽略',async()=>{
   await api('inbox/ignore',{id:row.key});await refreshInbox();toast('已忽略，保留原文件')
  },'chip'));
  entry.append(ops,detail);box.append(entry)
 }
}
function renderShelf(){
 const term=$('#filter').value.trim().toLowerCase(),category=$('#category').value;
 const grid=$('#volumes');grid.replaceChildren();
 const filtered=items.filter(b=>(b.title+' '+b.author).toLowerCase().includes(term)&&
  (category==='all'||(b.percent===null?'new':b.percent>=100?'finished':'reading')===category));
 if(!filtered.length)grid.append(el('p',items.length?'没有匹配的书籍':'通过 USB 连接 Kindle 后读取书架。','hint'));
 for(const b of filtered){
  const tile=el('article');tile.append(bookCover(b),bookInfo(b));
  const action=btn('查找其他版本',()=>{$('#q').value=b.title.slice(0,90);show('local')},'chip');
  tile.lastChild.append(action);grid.append(tile)
 }
}
async function library(){
 const data=await api('shelf');
 items=data.items;
 const count=inboxData.rows.filter(pendingReview).length;
 $('#booksTotal').textContent=items.length+' 本'+(count?' · '+count+' 待查看':'');
 const last=$('#last');last.replaceChildren();
 const b=items.find(x=>x.percent!==null);
 if(b)last.append(bookCover(b),bookInfo(b));
 else last.append(el('p','暂无阅读进度。用 USB 连接 Kindle 可更新书架。','hint'));
 const info=items.length+' 本 · '+(data.usb?'USB 已连接':'最近 USB 快照');
 $('#shelfInfo').textContent=info;
 $('#lastScan').textContent='书架　'+info+'。书架和进度由 USB 更新，传书与划线也可通过家庭 Wi-Fi 同步。';
 renderShelf()
}
async function devices(){
 $('#paired').replaceChildren();
 $('#logout').hidden=state.desktop;
 $('#pairHint').textContent=state.desktop&&!state.wifi?'请先在电脑端开启家庭网络。':state.desktop?'点右上角「手机扫码」，用手机相机扫描一次即可配对。':'此浏览器已配对，有效期 180 天。';
 if(!state.desktop)return;
 const rows=await api('devices');
 for(const d of rows){
  const row=el('div','','row pairedDevice');
  row.append(el('span',d.name+' · '+new Date(d.until*1000).toLocaleDateString()+' 到期'),btn('撤销',async()=>{
   if(confirm('解除这台设备的配对？')){await api('revoke',{id:d.id});await devices()}
  }));$('#paired').append(row)
 }
 if(!rows.length)$('#paired').append(el('small','尚无已配对的手机'))
}
function notice(s=''){$('#notice').hidden=!s;$('#notice').textContent=s}
function authFailure(){
 if(state.desktop!==undefined){location.reload();return}
 notice(location.hostname==='127.0.0.1'?'请从电脑重新启动页间以完成本机授权。':'请在电脑打开「手机扫码」，重新配对这个浏览器。');
}
$('#q').oninput=()=>{
 if(tab==='local'||tab==='more'){seq++;$('#results').replaceChildren()}
};
$('#filter').oninput=$('#category').onchange=renderShelf;
$('#home').onclick=()=>switchTab('home');
$('#library').onclick=$('#browse').onclick=()=>{switchTab('library');renderShelf()};
$('#discover').onclick=$('#seek').onclick=()=>show('local');
$('#jot').onclick=()=>{$('#journal').click();$('#reflection').focus()};
$('#device').onclick=()=>switchTab('device');
$('#settings').onclick=()=>api('settings').catch(e=>toast(e.message));
$('#toUpload').onclick=()=>$('#file').click();
$('#logout').onclick=async()=>{if(confirm('解除这台设备的配对？')){await api('logout');location.reload()}};
window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();installer=e});
$('#install').onclick=async()=>{
 if(installer){await installer.prompt();installer=null;return}
 $('#installInfo').textContent=window.matchMedia('(display-mode: standalone)').matches?'页间已在独立窗口中运行。':isSecureContext?'在 Chrome 或 Edge 的浏览器菜单中选择安装此应用。':'家庭 HTTP 入口可从浏览器菜单添加到主屏幕或收藏。完整 PWA 需要 HTTPS 或电脑本机地址。';
};
if('serviceWorker' in navigator&&isSecureContext)navigator.serviceWorker.register('/sw.js').catch(()=>notice('离线界面安装失败，仍可联网使用。'));
function dailyView(d){
 $('#thought').dataset.day=d.day;
 $('#tot').textContent=String(d.total).padStart(2,'0');
 $('#receipt').textContent=d.day+'　·　今日已归档 '+d.total+' 条划线';
 $('#syncState').textContent=!d.ready?'未找到本机 Daily 目录，请检查笔记库。':d.last?
   '最近写入　'+d.last.at+'　/　'+d.last.via+'　/　归档至 '+d.last.day:
   '本次启动后暂无新划线写入。';
 $('#today').hidden=!d.exists||!state.desktop;
 $('#today').href='obsidian://open?path='+encodeURIComponent(d.file||'');
}
$('#thought').onsubmit=async e=>{
 e.preventDefault();
 const field=$('#reflection'),button=$('#thought button'),saved=$('#saved');
 if(!field.value.trim()){field.focus();return}
 field.readOnly=true;button.disabled=true;saved.textContent='正在写入…';
 try{
  const res=await api('reflection',{text:field.value,day:$('#thought').dataset.day});
  saved.textContent=(res.duplicate?'相同内容已经记录在 ':'已写入电脑端 ')+res.day+' · 阅读感想';
  field.value='';await refresh();
 }catch(err){saved.textContent=err.message+'。文字已保留，请核对后重试。'}
 finally{field.readOnly=false;button.disabled=false}
};
$('#reflection').oninput=()=>$('#saved').textContent='';
$('#dailyGo').onclick=$('#journal').onclick=()=>{switchTab('journal');refresh()};
$('#queueGo').onclick=()=>show('queue');
function toast(s){const t=$('#toast');t.textContent=s;t.hidden=false;clearTimeout(timer);timer=setTimeout(()=>t.hidden=true,4700)}
function el(tag,txt='',cl=''){let e=document.createElement(tag);e.className=cl;e.textContent=txt;return e}
function link(url,label){let a=el('a',label,'link');a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a}
function btn(label,fn,cl=''){const b=el('button',label,cl);b.onclick=async()=>{b.disabled=true;try{await fn(b)}catch(e){toast(e.message)}finally{b.disabled=false}};return b}
async function api(path,body={},launch=''){
 let r=await fetch('/'+path,{method:'POST',headers:{'X-Folio':'1',...(launch?{Authorization:'Bearer '+launch}:{})},body:body instanceof File?body:JSON.stringify(body)});
 if(path==='qr'&&r.ok)return r.text();
 let data=await r.json();if(r.status===403)authFailure();if(!r.ok)throw Error(data.error||'服务连接失败');return data
}
function fmt(b){return [b.lang==='zh'?'新致宋＋ · C2':b.lang==='en'?'Bookerly · E1':'按原书语言',b.parts+' 个正文分节',b.size+' MB',b.toc?'有目录':'目录待查',b.cover?'检测到封面':'封面待查',b.note].filter(Boolean).join('　')}
function card(b,mode){
 let root=el('div','','item'),copy=el('div','','copy'),right=el('div','','right'),note=el('div','','info');
 let src=mode==='more'?'Open Library':b.id.startsWith('g')?'Project Gutenberg':'个人导入';
 root.append(bookCover(b),copy,right);
 copy.append(el('span',src+'　'+(mode==='more'?'书目信息':'EPUB'),'badge'),el('h3',b.title),el('div',[b.author,b.year,b.editions?b.editions+' 个版本':''].filter(Boolean).join(' · '),'meta'));
 if(b.kind)copy.append(el('small',b.kind+'　',risky(b)?'danger':'muted'));if(b.site)copy.append(link(b.site,'查看来源'));
 copy.append(note);
 if(mode==='queue'){
  note.textContent=fmt(b);right.append(el('strong',b.sent?'已送达':'等待收书',b.sent?'paired':'badge'));
  if(!b.sent)right.append(btn('取消',async()=>{await api('cancel',{id:b.digest});await refresh()}));
 }else if(mode==='more')right.append(link(b.site,'查看版本与借阅 ↗'));
 else {
  const go=async(button,shouldSend)=>{
   const label=button.textContent;button.textContent='检查中…';
   try{const info=await inspectBook(b);renderInfo(info,note);if(shouldSend)await send(info)}
   catch(e){note.textContent=e.message;throw e}finally{button.textContent=label}
  };
  right.append(btn('检查版本',b=>go(b,false)),btn('发送到 Kindle',b=>go(b,true),'primary'));
 }
 return root
}
function viewQueue(){
 let r=$('#results');r.replaceChildren(el('p','保持电脑服务开启，Kindle 连入同一 Wi-Fi 并打开 KOReader。收到设备回执才会显示已送达。','hint'));
 if(!state.queue.length)r.append(el('p','还没有传书记录。','empty'));
 for(const b of state.queue)r.append(card(b,'queue'))
}
let tick=0;
async function refresh(){
 try{
  const old=JSON.stringify(state.queue),usb=state.usb;
  state=await api('status');notice();
  $('#status').textContent=state.online?'Kindle 在线':state.usb?'Kindle · USB':state.wifi?'等待 Kindle':'本机模式';
  $('#status').className=state.online||state.usb?'on':'';
  $('#settings').hidden=!state.desktop||!state.installed;
  $('#openReading').hidden=!state.desktop;
  $('#wireless').textContent=state.online?'已收到 KOReader 无线回执。':state.installed?'首次连接请在电脑的「页间设置」中启用家庭网络，复制插件后重启页间。':'等待 KOReader 无线回执。首次使用请按照 README 配置家庭网络。';
  $('#connection').textContent=$('#status').textContent;
  $('#evening').hidden=!state.desktop;
  $('#pair').hidden=!state.desktop||!state.wifi;$('#stoprow').hidden=!state.desktop;
  $('#intro').textContent=state.count?state.count.toLocaleString()+' 条中英文书目':state.installed?'可导入 EPUB，或在电脑「页间设置」中更新书目':'可导入 EPUB，或运行 python catalog.py 建立检索目录';
  $('#pending').textContent=String(state.queue.filter(x=>!x.sent).length).padStart(2,'0');
  dailyView(await api('daily'));
  if(tick++%6===0||state.usb!==usb)await library();
  if(tab==='library'||tab==='home'||tick%3===0)await refreshInbox();
  if(tab==='queue'&&old!==JSON.stringify(state.queue))viewQueue()
 }catch(e){
  $('#status').textContent='连接已断开';
  if($('#notice').hidden)notice('暂时无法连接。请确认电脑已启动页间，重连后会自动刷新。');
 }
}
async function show(name){
 switchTab(name);const run=seq;
 if(name==='queue'){viewQueue();$('#results').scrollIntoView();await refresh();return}
 const q=$('#q').value.trim(),r=$('#results');
 r.replaceChildren(el('p','正在查找…','hint'));
 try{
 if(name==='more'){
  if(!q){r.replaceChildren(el('p','输入书名后点「在线书目」，将通过 Open Library 查询版本。','empty'));return}
  const t=encodeURIComponent(q),a=el('div','','actions');
  a.append(link('https://archive.org/search?query='+encodeURIComponent('mediatype:texts AND title:"'+q+'"'),'Internet Archive ↗'),link('https://openlibrary.org/search?q='+t,'Open Library ↗'),link('https://standardebooks.org/ebooks?query='+t,'Standard Ebooks ↗'),link('https://search.worldcat.org/search?q='+t,'WorldCat ↗'));
  r.replaceChildren(a,el('p','借阅与购买请在原站完成。已有可用的 EPUB，可点「＋ EPUB」。','hint'));
  const docs=await api('online',{q});if(run!==seq)return;
  if(!docs.length)r.append(el('p','Open Library 未找到匹配，可试试上面的其他书目。','empty'));
  for(const b of docs)r.append(card(b,'more'));return
 }
 if(!q){r.replaceChildren();return}
 const list=await api('search',{q});if(run!==seq)return;
 r.replaceChildren(el('p',list.length?'匹配到 '+list.length+' 条候选':'本地目录没有匹配的 EPUB。','hint'));
 if(!list.length)r.append(btn('去在线书目查版本和借阅',()=>show('more'),'primary'));
 if(q&&list.length){
  const bar=el('div','','actions'),first=list[0];
  const group=list.filter(b=>b.work===first.work&&b.lang===first.lang&&!risky(b)).slice(0,3);
  bar.append(btn('对比候选',b=>autoCompare(list,b),'primary'));
  if(group.length&&!risky(first)){
   bar.append(btn('优选并发送到 Kindle',b=>bestEdition(group,b)));
   bar.append(el('small','《'+first.title+'》 · '+(first.lang==='en'?'英文':'中文')+' · 检查前 '+group.length+' 个可传版本。并列或有风险时暂停。'));
  }
  r.append(bar)
 }
 for(const b of list)r.append(card(b,'local'))
 }catch(e){if(run===seq)r.append(el('p',e.message,'hint danger'))}
}
$('.search').onsubmit=e=>{e.preventDefault();show(tab==='more'?'more':'local')};
for(const t of ['local','more','queue'])$('#'+t).onclick=()=>show(t);
$('#upload').onclick=()=>$('#file').click();
$('#pair').onclick=async()=>{$('#code').innerHTML=await api('qr');$('dialog').showModal()};
$('#close').onclick=()=>{$('dialog').close();devices()};
$('#stop').onclick=async()=>{if(confirm('关闭页间服务？收书和划线同步将暂停。')){await api('stop');location.hash='';document.querySelector('main').textContent='服务已关闭。下次启动页间即可重新打开。'}};

async function start(){
 switchTab('home');
 if(entry){
  try{
   if(entry.startsWith('pair='))await api('pair',{code:entry.slice(5)});
   else if(/^[0-9a-f]{48}$/.test(entry))await api('pair',{},entry);
  }catch(e){notice(e.message)}
 }
 await refresh();
 setInterval(()=>{if($('#status')&&!document.hidden)refresh()},8000);
 document.addEventListener('visibilitychange',()=>{if(!document.hidden&&$('#status'))refresh()})
}
