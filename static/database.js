// Filenames are public within this browser profile. Contents stay encrypted at rest.
(() => {
  const slots = [...document.querySelectorAll('[data-slot]')];
  const dialog=document.querySelector('#auth');
  const password=document.querySelector('#secret');
  const error=document.querySelector('#auth-error');
  const ok=document.querySelector('#confirm-auth');
  const cancel=document.querySelector('#cancel-auth');
  const homeSlot = kind => document.querySelector('[data-home-slot="'+kind+'"]');
  let feedback;
  const encoder = new TextEncoder();
  const home = kind => document.querySelector('.upload-card input[name="'+kind+'"]');
  function message(text, error=false) {
    feedback.classList.toggle('error', error);
    feedback.textContent = text;
  }
  function openStorage() {
    return new Promise((resolve,reject) => {
      const req = indexedDB.open('internship-lists-v1',1);
      req.onupgradeneeded = () => req.result.createObjectStore('lists');
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
  }
  const META='vault:meta';
  const CHECK='internship-vault';
  const IDLE=10*60*1000;
  async function transaction(mode,work) {
    const db = await openStorage();
    try {
      return await new Promise((resolve,reject) => {
        const tx = db.transaction('lists',mode);
        let result, failure;
        const fail=reason=>{failure=new Error(reason); tx.abort();};
        tx.oncomplete = () => resolve(result);
        tx.onabort = () => reject(failure || tx.error);
        work(tx.objectStore('lists'),value=>{result=value;},fail);
      });
    } finally { db.close(); }
  }
  const request=(op,id)=>transaction('readonly',(table,done)=>{
    const req=op==='keys'?table.getAllKeys():table.get(id);
    req.onsuccess=()=>done(req.result);
  });
  const get=id=>request('get',id);
  const same=(a,b)=>String(a)===String(b);
  // Writes only if the database password and the record are unchanged, even across tabs.
  // A null expected value means the record must not exist yet; a null value deletes it.
  const write=(id,value,expected)=>transaction('readwrite',(table,done,fail)=>{
    table.get(META).onsuccess=event=>{
      if(!vault || !same(event.target.result?.salt,vault.salt)) return fail('changed');
      table.get(id).onsuccess=found=>{
        if(!same(found.target.result?.iv,expected?.iv)) return fail('changed');
        if(value) table.put(value,id);
        else table.delete(id);
      };
    };
  });

  // The key stays in memory only, so a refresh or closed page locks the database.
  let vault=null, lastActive=0, timer;
  function showLock() {
    document.querySelector('#vault-state').textContent=vault?'Unlocked':'Locked';
    document.querySelector('#vault-lock').hidden=!vault;
  }
  function lock() {
    vault=null;
    clearTimeout(timer);
    showLock();
  }
  function touch() {
    if(!vault) return;
    if(Date.now()-lastActive>=IDLE) return lock();
    lastActive=Date.now();
    clearTimeout(timer);
    timer=setTimeout(lock,IDLE);
  }
  for(const type of ['pointerdown','keydown']) document.addEventListener(type,touch,true);

  async function derive(secret,salt) {
    const material = await crypto.subtle.importKey('raw',encoder.encode(secret),'PBKDF2',false,['deriveKey']);
    return crypto.subtle.deriveKey({name:'PBKDF2',hash:'SHA-256',salt,iterations:600000},
      material,{name:'AES-GCM',length:256},false,['encrypt','decrypt']);
  }
  const random=size=>crypto.getRandomValues(new Uint8Array(size));
  const checkParams=iv=>({name:'AES-GCM',iv,additionalData:encoder.encode(META)});
  function params(kind,record) {
    return {name:'AES-GCM',iv:record.iv,additionalData:encoder.encode(record.name?JSON.stringify([kind,record.name,record.ext]):kind+'|'+record.ext)};
  }
  function select(kind,file) {
    const transfer = new DataTransfer();
    if(file) transfer.items.add(file);
    home(kind).files=transfer.files;
    home(kind).dispatchEvent(new Event('change',{bubbles:true}));
  }
  const available={}, source={},loaded={};
  const choice=document.querySelector('#load-file');
  const fileId=(kind,name)=>kind+'/'+name;
  const fileName=(kind,id)=>id===kind?'Legacy '+kind+' (original name unavailable)':id.slice(kind.length+1);
  async function keys(kind){
    return (await request('keys')).filter(id=>id===kind || id.startsWith(kind+'/'));
  }
  function options(menu,kind,ids,preferred) {
    menu.replaceChildren(...ids.map(id=>new Option(fileName(kind,id),id)));
    if(!ids.length) menu.add(new Option('No saved files',''));
    menu.disabled=!ids.length;
    if(ids.includes(preferred)) menu.value=preferred;
  }
  function render(kind) {
    const card=homeSlot(kind);
    const file=home(kind).files[0];
    card.querySelector('.unselect').hidden=!file;
    card.querySelector('.file-picker__button').textContent=file?'Change file':'Choose file';
    card.querySelector('[data-action=use]').hidden=!!file || !available[kind];
    card.querySelector('.save-choice').hidden=!file || !!source[kind];
    card.querySelector('.name-note').hidden=!file || !!source[kind];
    card.querySelector('[data-action=save]').checked=false;
    card.querySelector('.origin').textContent=source[kind] || '';
  }
  async function describe(slot) {
    const menu=slot.querySelector('select');
    const id=menu.value;
    const saved=[...menu.options].filter(o=>o.value).map(o=>o.value);
    const records=await Promise.all(saved.map(get));
    if(menu.value!==id) return;
    list(slot,new Set(saved.filter((_,i)=>records[i] && !records[i].v)));
    const dates=records.filter(Boolean).map(r=>r.date);
    slot.querySelector('.state').textContent=dates.length?
      dates.length+' saved · Last saved '+new Date(Math.max(...dates)).toLocaleString():'No saved list';
    slot.querySelector('[data-action=use]').disabled=!dates.length;
  }
  const icon=path=>'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+path+'"/></svg>';
  const fileIcon=icon('M14 3H6v18h12V7zm0 0v4h4M9 13h6M9 17h6');
  const trashIcon=icon('M4 7h16M9 7V4h6v3m-9 0 1 13h10l1-13M10 11v5m4-5v5');
  // One row per saved file. The hidden select still holds which one is active.
  function list(slot,old=new Set()) {
    const kind=slot.dataset.slot;
    const menu=slot.querySelector('select');
    slot.querySelector('.file-list').replaceChildren(...[...menu.options].filter(o=>o.value).map(o=>{
      const active=o.value===menu.value;
      const row=document.createElement('li');
      row.className='file-row'+(active?' file-row--active':'');
      const pick=document.createElement('button');
      pick.type='button';
      pick.className='file-row__pick';
      pick.setAttribute('aria-pressed',active);
      pick.innerHTML=fileIcon;
      const name=document.createElement('span');
      name.textContent=fileName(kind,o.value);
      pick.append(name);
      for(const text of [active && 'Active',old.has(o.value) && 'Old password']) {
        if(!text) continue;
        const badge=document.createElement('em');
        badge.textContent=text;
        pick.append(badge);
      }
      pick.onclick=()=>{
        if(busy) return;
        menu.value=o.value;
        describe(slot).then(()=>slot.querySelector('.file-row__pick[aria-pressed=true]')?.focus());
      };
      const remove=document.createElement('button');
      remove.type='button';
      remove.className='file-row__delete';
      remove.dataset.action='delete';
      remove.dataset.id=o.value;
      remove.innerHTML=trashIcon+'Delete';
      remove.setAttribute('aria-label','Delete '+fileName(kind,o.value));
      row.append(pick,remove);
      return row;
    }));
  }
  async function refresh(slot) {
    const kind=slot.dataset.slot;
    const menu=slot.querySelector('select');
    const ids=await keys(kind);
    available[kind]=ids.length>0;
    options(menu,kind,ids,slot.dataset.prefer || menu.value);
    delete slot.dataset.prefer;
    render(kind);
    await describe(slot);
  }
  let busy=false;
  const again=document.querySelector('#secret-again');
  const forgot=document.querySelector('#forgot');
  const chooser=document.querySelector('#list-choice');
  // Shows the shared dialog. submit() returns an error message to keep it open.
  // Resolves to true when done, false when cancelled, or 'forgot'.
  function ask({title,info,verb,secret=false,repeat=false,choose=false,reset=false,danger=false,submit}) {
    document.querySelector('#auth-title').textContent=title;
    document.querySelector('#auth-info').textContent=info;
    for(const [field,shown] of [[password,secret],[again,repeat]]) {
      field.value='';
      field.hidden=!shown;
      field.required=shown;
      field.labels[0].hidden=!shown;
    }
    chooser.hidden=!choose;
    forgot.hidden=!reset;
    ok.textContent=verb;
    ok.classList.toggle('danger',danger);
    error.textContent='';
    return new Promise((resolve,reject)=>{
      let answer=false, failure=null;
      const controls=[choice,password,again,ok,cancel,forgot];
      dialog.oncancel=e=>{if(ok.disabled) e.preventDefault();};
      cancel.onclick=()=>dialog.close();
      forgot.onclick=()=>{answer='forgot'; dialog.close();};
      choice.onchange=()=>{error.textContent='';};
      dialog.onclose=()=>{
        password.value=again.value='';
        dialog.querySelector('form').onsubmit=null;
        if(failure) reject(failure);
        else resolve(answer);
      };
      dialog.querySelector('form').onsubmit=async e=>{
        e.preventDefault();
        if(ok.disabled) return;
        error.textContent='';
        const entered=password.value, repeated=again.value;
        controls.forEach(control=>control.disabled=true);
        ok.textContent='Working…';
        try {
          const problem=await submit(entered,repeated);
          if(problem) error.textContent=problem;
          else { answer=true; dialog.close(); }
        } catch(err) {
          failure=err;
          dialog.close();
        } finally {
          controls.forEach(control=>control.disabled=false);
          ok.textContent=verb;
          if(dialog.open && secret) password.focus();
        }
      };
      dialog.showModal();
    });
  }
  // Returns true once the database is unlocked, asking for the password if needed.
  async function unlock() {
    touch();
    const meta=await get(META);
    if(vault && same(meta?.salt,vault.salt)) return true;
    lock();
    const answer=await ask(meta?{
      title:'Unlock Database',info:'Enter your database password.',verb:'Unlock',secret:true,reset:true,
      submit:async secret=>{
        const key=await derive(secret,meta.salt);
        try { await crypto.subtle.decrypt(checkParams(meta.iv),key,meta.data); }
        catch { return 'Incorrect database password.'; }
        vault={key,salt:meta.salt};
      }
    }:{
      title:'Set database password',verb:'Set password',secret:true,repeat:true,
      info:'One password protects every saved list. Use at least 12 characters. It cannot be recovered.',
      submit:async (secret,repeated)=>{
        if(secret.length<12) return 'Use at least 12 characters.';
        if(secret!==repeated) return 'The passwords do not match.';
        const salt=random(16), iv=random(12);
        const key=await derive(secret,salt);
        const data=await crypto.subtle.encrypt(checkParams(iv),key,encoder.encode(CHECK));
        await transaction('readwrite',table=>table.add({salt,iv,data},META));
        vault={key,salt};
      }
    });
    if(answer==='forgot') await erase();
    if(answer!==true) return false;
    lastActive=Date.now();
    touch();
    showLock();
    return true;
  }
  async function erase() {
    const sure=await ask({
      title:'Erase all saved lists?',verb:'Erase everything',danger:true,
      info:'A forgotten password cannot be recovered. This deletes every saved candidate and job list in this browser and lets you set a new password. Templates and downloads are not affected.',
      submit:async ()=>{ await transaction('readwrite',table=>table.clear()); }
    });
    if(sure!==true) return;
    lock();
    for(const slot of slots) {
      const kind=slot.dataset.slot;
      if(loaded[kind]) select(kind,null);
      await refresh(slot);
    }
    message('All saved lists erased.');
  }
  async function seal(kind,info,bytes) {
    const record={...info,v:2,iv:random(12)};
    record.data=await crypto.subtle.encrypt(params(kind,record),vault.key,bytes);
    return record;
  }
  // Files saved before there was one password still need their own, once.
  async function openOld(kind,id,record,title,verb,danger) {
    let bytes=null;
    const answer=await ask({
      title,verb,danger,secret:true,
      info:'“'+fileName(kind,id)+'” was saved with its own password. Enter that old password.',
      submit:async secret=>{
        const key=await derive(secret,record.salt);
        try { bytes=await crypto.subtle.decrypt(params(kind,record),key,record.data); }
        catch { return 'Incorrect password for this file. The saved copy is unchanged.'; }
      }
    });
    return answer===true?bytes:null;
  }
  async function run(slot,op) {
    const kind=slot.dataset.slot;
    const label=slot.querySelector('h2').textContent;
    const onHome=feedback.id==='home-feedback';
    const picker=slot.querySelector('.dropzone__input');
    const file=onHome?home(kind).files[0]:picker.files[0];
    let ids=await keys(kind);
    let id=slot.querySelector('select').value;
    message('');
    if(op==='save') {
      if(!file || !/\.(csv|xlsx)$/i.test(file.name) || !file.size || file.size>20*1024*1024)
        return message('Choose a nonempty XLSX or CSV file up to 20 MB.',true);
      const target=fileId(kind,file.name);
      const clash=ids.find(other=>other.toLowerCase()===target.toLowerCase());
      if(clash) return message('A saved file named “'+fileName(kind,clash)+'” already exists. Rename your file, or delete the saved one first.',true);
      if(!await unlock()) return;
      const info={name:file.name,ext:file.name.split('.').pop().toLowerCase(),date:Date.now()};
      await write(target,await seal(kind,info,await file.arrayBuffer()),null);
      slot.dataset.prefer=target;
      if(onHome) {
        source[kind]='Saved to Database';
        loaded[kind]=target;
      } else picker.value='';
      if(!onHome) message(label+' saved.');
      return;
    }
    if(!ids.includes(id) && !onHome) return message('No saved list found. Please select again.',true);
    if(!await unlock()) return;
    ids=await keys(kind);
    if(onHome) {
      options(choice,kind,ids,id);
      if(!ids.length) return message('No saved list found.',true);
      const picked=await ask({title:'Use saved list · '+label,info:'Choose a file.',verb:'Use saved list',choose:true,
        submit:async ()=>{id=choice.value;}});
      if(picked!==true) return;
    }
    const record=await get(id);
    if(!record) return message('List unavailable. Please select again.',true);
    if(op==='delete') {
      const title='Delete · '+label;
      if(!record.v) {
        if(!await openOld(kind,id,record,title,'Delete',true)) return;
      } else if(await ask({title,verb:'Delete',danger:true,submit:async ()=>{},
          info:'Delete “'+fileName(kind,id)+'”? Results and downloads will remain.'})!==true) return;
      await write(id,null,record);
      if(loaded[kind]===id) select(kind,null);
      return message(label+' deleted.');
    }
    let bytes;
    if(record.v) bytes=await crypto.subtle.decrypt(params(kind,record),vault.key,record.data);
    else {
      bytes=await openOld(kind,id,record,'Move to database password','Unlock and move');
      if(!bytes) return;
      const {salt,data,iv,...info}=record;
      await write(id,await seal(kind,info,bytes),record);
    }
    select(kind,new File([bytes],record.name || kind+'.'+record.ext));
    loaded[kind]=slot.dataset.prefer=id;
    source[kind]='Loaded from Database';
    if(!onHome) message(label+' loaded and ready on Home.');
  }
  async function act(slot,op,panel) {
    if(busy) return;
    const kind=slot.dataset.slot;
    const onHome=panel!==slot;
    feedback=document.querySelector(onHome?'#home-feedback':'#vault-feedback');
    const submit=document.querySelector('.upload-card button[type=submit]');
    busy=true;
    submit.disabled=true;
    document.querySelectorAll('[data-action=save]').forEach(btn=>btn.disabled=true);
    message('Working…');
    try {
      await run(slot,op);
      await refresh(slot);
    }
    catch(err) {
      message(err.message==='changed'?'The database changed in another tab. Please try again.':'Storage unavailable. Check browser space or use a one-time upload on Home.',true);
      await refresh(slot).catch(()=>{});
    }
    finally {
      // Clear the drop zone so the same file can be chosen again.
      if(!onHome) slot.querySelector('.dropzone__input').value='';
      render(kind);
      busy=false;
      submit.disabled=false;
      document.querySelectorAll('[data-action=save]').forEach(btn=>btn.disabled=false);
    }
  }
  async function add(slot) {
    if(slot.querySelector('.dropzone__input').files[0]) await act(slot,'save',slot);
  }
  // Stop a file dropped beside a drop zone from opening in the browser.
  const view=document.querySelector('[data-view=database]');
  for(const type of ['dragover','drop']) view.addEventListener(type,event=>event.preventDefault());
  for(const slot of slots) {
    const kind=slot.dataset.slot;
    const picker=slot.querySelector('.dropzone__input');
    const zone=slot.querySelector('.dropzone');
    homeSlot(kind).querySelector('.unselect').onclick=()=>select(kind,null);
    picker.onchange=()=>add(slot);
    zone.addEventListener('dragover',()=>zone.classList.add('dropzone--over'));
    zone.addEventListener('dragleave',event=>{if(!zone.contains(event.relatedTarget)) zone.classList.remove('dropzone--over');});
    zone.addEventListener('drop',event=>{
      event.preventDefault();
      zone.classList.remove('dropzone--over');
      const files=event.dataTransfer.files;
      if(busy || !files.length) return;
      if(files.length>1){
        feedback=document.querySelector('#vault-feedback');
        return message('Drop one file at a time.',true);
      }
      picker.files=files;
      add(slot);
    });
    home(kind).addEventListener('change',()=>{
      loaded[kind]=source[kind]='';
      render(kind);
      document.querySelector('#vault-feedback').textContent='';
      document.querySelector('#home-feedback').textContent='';
      slot.querySelector('.chosen').textContent='Selected on Home: '+(home(kind).files[0]?.name || 'None');
    });
    for (const panel of [slot,homeSlot(kind)]) {
      panel.addEventListener('click',event=>{
        const button=event.target.closest('[data-action]');
        if(!button || busy) return;
        if(button.dataset.id) slot.querySelector('select').value=button.dataset.id;
        act(slot,button.dataset.action,panel);
      });
    }
    refresh(slot).catch(()=>{slot.querySelector('.state').textContent='Storage unavailable';});
  }
  document.querySelector('#vault-lock').onclick=lock;
  window.addEventListener('pagehide',()=>{password.value=again.value=''; lock();});
})();
