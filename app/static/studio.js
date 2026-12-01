'use strict';
const el = id => document.getElementById(id);
const node = (tag, text) => Object.assign(document.createElement(tag), {textContent:text});
const json = data => ({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
let doc, session, library=[], cardIndex=0;
async function api(path, options={}) {
  let r;
  try{r=await fetch('/api/'+path, options);}
  catch{throw new Error('Cannot reach StudyForge. Start the app and refresh this tab.');}
  if(r.status===204)return;
  const result=await r.json();
  if(!r.ok)throw new Error(typeof result.detail==='string'?result.detail:'Please check your input.');
  return result;
}
function bind(id,event,fn){
  el(id).addEventListener(event,async e=>{
    e.preventDefault(); const control=e.submitter||e.currentTarget;
    control.disabled=true; el('status').textContent='Working…';
    try{await fn(e);el('status').textContent='';}
    catch(err){el('status').textContent=err.message;}
    finally{control.disabled=false;}
  });
}
function choices(id,items,label){el(id).replaceChildren(...items.map(x=>new Option(label(x),x.id)));}
function tab(practice){
  el('qa').hidden=practice;el('review').hidden=!practice;
  el('asktab').setAttribute('aria-pressed',String(!practice));
  el('practicetab').setAttribute('aria-pressed',String(practice));
}
async function enter(user){
  el('welcome').hidden=true;el('workspace').hidden=false;el('logout').hidden=false;
  el('identity').textContent=user.email;await loadLibrary();
}
async function loadLibrary(selected){
  library=await api('documents');choices('docs',library,x=>x.original_filename);
  doc=selected||library[0]?.id;
  if(doc)el('docs').value=doc;
  await openBook();
}
async function openBook(){
  const book=library.find(x=>x.id===doc);
  el('title').textContent=book?.original_filename||'Your reading room';
  el('book-meta').textContent=book?`${book.page_count} ${book.page_count===1?'page':'pages'} · Ready to explore`:'Add a PDF to start your notebook.';
  for(const id of ['compose','newchat','remove','practicetab','quick-summary','quick-quiz','quick-concepts'])el(id).hidden=!book;
  el('log').replaceChildren();el('sessions').replaceChildren();session=null;cardIndex=0;tab(false);
  if(!book)return;
  await loadSessions();
}
async function loadSessions(selected){
  const chats=await api('documents/'+doc+'/sessions');choices('sessions',chats,x=>x.title);
  session=selected||chats[0]?.id;
  if(session)el('sessions').value=session;
  await messages();
}
async function messages(){
  const log=el('log'); log.replaceChildren();
  const all=session?await api('sessions/'+session+'/messages'):[];
  if(!all.length)log.append(node('p','No questions yet. Start with whatever you are wondering about.'));
  for(const m of all){
    const block=node('article','');block.className=m.role==='user'?'user-message':'assistant-message';
    block.append(node('strong',m.role==='user'?'Your question':'From your notes'),node('p',m.content));
    if(m.role==='assistant'){const tools=node('div',''),copy=node('button','Copy answer');tools.className='message-tools';copy.className='copy-answer';copy.type='button';copy.onclick=async()=>{try{await navigator.clipboard.writeText(m.content);copy.textContent='Copied ✓';setTimeout(()=>copy.textContent='Copy answer',1800);}catch{el('status').textContent='Could not copy this answer.';}};tools.append(copy);block.append(tools);}
    for(const c of m.citations){
      const detail=node('details',''),link=node('a','Open original PDF at page '+c.page_number+' ↗');
      link.href='/api/documents/'+c.document_id+'/source#page='+c.page_number;link.target='_blank';link.rel='noopener';
      detail.append(node('summary',c.source_label+' · '+c.filename+' · p. '+c.page_number),node('p',c.excerpt),link);
      block.append(detail);
    }
    log.append(block);
  }
  log.scrollTop=log.scrollHeight;
}
async function upload(file){
  const form=new FormData();form.append('file',file);
  const result=await api('documents',{method:'POST',body:form});await loadLibrary(result.id);
}
async function sample(){
  const r=await fetch('/assets/retrieval-notes.pdf');if(!r.ok)throw Error('Sample unavailable.');
  await upload(new File([await r.blob()],'Retrieval field notes.pdf',{type:'application/pdf'}));
  el('question').value='What does recall measure?';updateQuestionCount();
}
bind('auth','submit',async e=>enter(await api('auth/'+e.submitter.value,json({email:el('email').value,password:el('password').value}))));
bind('demo','click',async()=>{const id=crypto.randomUUID();await enter(await api('auth/register',json({email:'demo-'+id+'@example.com',password:crypto.randomUUID()})));el('identity').textContent='Guest notebook';await sample();});
bind('logout','click',async()=>{await api('auth/logout',{method:'POST'});location.reload();});
bind('sample','click',sample);
bind('file','change',async()=>{if(el('file').files[0])await upload(el('file').files[0]);el('file').value='';});
bind('docs','change',async()=>{doc=Number(el('docs').value);await openBook();});
bind('remove','click',async()=>{if(confirm('Delete this PDF, its conversations, and its practice results?')){await api('documents/'+doc,{method:'DELETE'});await loadLibrary();}});
bind('newchat','click',async()=>{const c=await api('documents/'+doc+'/sessions',{method:'POST'});await loadSessions(c.id);tab(false);});
bind('sessions','change',async()=>{session=Number(el('sessions').value);await messages();tab(false);});
bind('compose','submit',async e=>{
  if(!session)session=(await api('documents/'+doc+'/sessions',{method:'POST'})).id;
  const buttons=[...el('compose').querySelectorAll('button')];buttons.forEach(b=>b.disabled=true);
  try{await api('sessions/'+session+'/messages',json({question:el('question').value,mode:e.submitter.value}));el('question').value='';updateQuestionCount();await loadSessions(session);}
  finally{buttons.forEach(b=>b.disabled=false);}
});
for(const [id,prompt] of [['quick-summary','Summarize this PDF in 100 words.'],['quick-quiz','Prepare a 5-question multiple-choice quiz from this PDF with an answer key.'],['quick-concepts','Explain the key concepts in this PDF in simple terms.']]){
  bind(id,'click',()=>{el('question').value=prompt;updateQuestionCount();el('question').focus();});
}
bind('asktab','click',()=>tab(false));
async function revision(){
  tab(true);const data=await api('documents/'+doc+'/revision');
  el('score').textContent=data.correct+' correct in '+data.attempts+' attempts.'+(data.review_pages.length?' Revisit pages '+data.review_pages.join(', ')+'.':'');
  el('notes').replaceChildren(...data.cards.map(c=>node('p','p. '+c.page+' · '+c.note)));
  const drill=el('drill');drill.replaceChildren();
  if(!data.cards.length){drill.append('No suitable passages for practice.');return;}
  const c=data.cards[cardIndex%data.cards.length], input=node('input',''),grade=node('button','Check answer'),next=node('button','Next card'),reveal=node('button','Reveal card'),feedback=node('p','');
  input.placeholder='Missing word';input.setAttribute('aria-label','Missing word');
  drill.append(node('strong','Page '+c.page),node('p',c.prompt),input,grade,reveal,next,feedback);
  grade.onclick=async()=>{if(!input.value.trim())return;grade.disabled=true;try{const g=await api('documents/'+doc+'/practice',json({card_id:c.id,answer:input.value}));feedback.textContent=g.correct?'Correct.':'Review the term: '+g.answer;el('score').textContent=(data.correct+Number(g.correct))+' correct in '+(data.attempts+1)+' attempts.';}catch(e){feedback.textContent=e.message;grade.disabled=false;}};
  reveal.onclick=()=>{feedback.textContent=c.answer;grade.disabled=true;};
  next.onclick=()=>{cardIndex++;revision().catch(e=>el('status').textContent=e.message);};
}
bind('practicetab','click',revision);
function updateQuestionCount(){el('question-count').textContent=el('question').value.length+' / 500';}
el('question').addEventListener('input',updateQuestionCount);
el('question').addEventListener('keydown',e=>{if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)){e.preventDefault();el('compose').requestSubmit(el('compose').querySelector('button[value="gemini"]'));}});
const dropzone=el('dropzone');
for(const type of ['dragenter','dragover'])dropzone.addEventListener(type,e=>{e.preventDefault();dropzone.classList.add('dragover');});
for(const type of ['dragleave','dragend'])dropzone.addEventListener(type,e=>{e.preventDefault();dropzone.classList.remove('dragover');});
dropzone.addEventListener('drop',async e=>{e.preventDefault();dropzone.classList.remove('dragover');const file=e.dataTransfer?.files?.[0];if(!file)return;el('status').textContent='Adding your PDF…';try{await upload(file);el('status').textContent='PDF added to your library.';}catch(err){el('status').textContent=err.message;}});
api('auth/me').then(enter).catch(()=>{});

