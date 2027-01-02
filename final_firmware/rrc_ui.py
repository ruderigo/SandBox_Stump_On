# Project Stump -- RRC web client
# Place at: firmware/rrc_ui.py
#
# The mIRC-shaped client: room list down the side, message pane, nick,
# and one input line where /commands do the work.
#
# Kept separate from rrc.py so the chat engine has no HTML in it -- the
# same engine can later drive a LoRa/LXMF client without dragging a web
# UI along with it.
#
# Deliberately no external assets. Anyone on the Stump's own AP has no
# route to the wider internet, so a CDN font or script would simply
# never load for exactly the people this is built for. Everything below
# is inline and self-contained.
#
# The client polls for new messages by highest-id-seen rather than
# reloading the page. The old BarKeep chat box used a full page refresh,
# which wiped whatever you were mid-typing every few seconds -- with a
# real conversation happening that would be unusable.

import webtext
import ujson as json
import rrc
import theme
import features
import frontier
import i18n
import radio

STYLE = """
*{box-sizing:border-box;}
#insecure{margin:0; padding:4px 12px; color:var(--err); border-bottom:1px solid var(--border); font-size:13px;}
#insecure a{color:inherit;}
body{
  background:var(--bg); color:var(--text); margin:0;
  font-family:ui-monospace,'Cascadia Code','SF Mono','Courier New',monospace;
  font-size:14px; display:flex; flex-direction:column;
  /* 100vh is the WRONG height on mobile: it means the viewport with
     browser chrome hidden, so when Chrome Android puts its navigation
     bar at the bottom the page is taller than the visible area and the
     compose box sits underneath it. dvh tracks the CURRENTLY visible
     height, which is what we actually want. 100vh stays first as a
     fallback for engines without dvh -- they get today's behaviour
     rather than no height at all. */
  height:100vh;
  height:100dvh;
}
header{
  padding:8px 12px; border-bottom:1px solid var(--border); background:var(--panel);
  display:flex; align-items:baseline; gap:10px; flex-wrap:wrap;
}
header b{color:var(--ember);}
#topic{color:var(--muted); font-size:12px; flex:1; min-width:0;
  overflow:hidden; text-overflow:ellipsis; white-space:nowrap;}
#me{color:var(--ember-bright);}
.me{white-space:nowrap;}
/* Escape hatches. Touch-sized (44px min) because the kiosk is a
   wall-mounted panel operated with a finger, not a cursor. */
.nav{display:flex; gap:6px; margin-left:auto;}
.nav a{
  display:flex; flex-direction:column; align-items:center; justify-content:center;
  min-width:44px; min-height:44px; gap:2px; padding:4px 8px;
  color:var(--ember); text-decoration:none; border:1px solid var(--border);
  border-radius:6px; background:var(--panel-2);
}
.nav a:hover,.nav a:active,.nav a:focus{
  color:var(--ember-bright); border-color:var(--ember); outline:none;
}
main{flex:1; display:flex; min-height:0;}
/* The left column runs to the bottom of the window: rooms and people
   above, the profile (you, this Stump, its radio) below. */
#side{
  width:132px; background:var(--panel-2); flex-shrink:0;
  display:flex; flex-direction:column; min-height:0;
}
#rooms{flex:1; overflow-y:auto; min-height:0;}
#chatcol{flex:1; display:flex; flex-direction:column; min-width:0; min-height:0;}
#profile{border-top:1px solid var(--border); position:relative;}
#me-btn{display:flex; align-items:center; gap:8px; width:100%; padding:10px; background:none; border:none;
  border-radius:0; color:var(--ember-bright); font:inherit; font-weight:bold; text-align:left; cursor:pointer;}
#me-btn:hover,#me-btn[aria-expanded=true]{background:var(--line);}
#me{overflow:hidden; text-overflow:ellipsis; white-space:nowrap; min-width:0;}
/* The details, over the chat, anchored to the name. */
#pop{position:absolute; left:8px; bottom:calc(100% + 6px); z-index:20; width:280px; max-width:calc(100vw - 24px);
  max-height:calc(100dvh - 140px); overflow-y:auto;
  background:var(--panel); border:1px solid var(--border); border-radius:10px; padding:12px 14px;
  box-shadow:0 8px 24px rgba(0,0,0,.35); font-size:12px; color:var(--muted);}
#pop .ph{font-size:.7rem; text-transform:uppercase; letter-spacing:.06em; color:var(--dim); margin:10px 0 4px;}
#pop .ph:first-child{margin-top:0;}
#pop .pv{color:var(--text); overflow-wrap:anywhere;}
#pop form{display:flex; gap:6px;}
#pop input{flex:1; min-width:0; background:var(--bg); color:var(--text); border:1px solid var(--border);
  border-radius:6px; padding:6px 8px; font:inherit;}
#pop button{padding:6px 10px; font-size:12px;}
#pop .radio{display:flex; gap:8px; align-items:baseline; color:var(--text); width:100%; text-align:left;
  background:none; border:none; padding:4px 0; font:inherit; font-size:12px; font-weight:normal; cursor:default;}
#pop button.radio{cursor:pointer; border-radius:6px;}
#pop button.radio:hover{background:var(--line);}
#pop .radio .chev{margin-left:auto; color:var(--ember); white-space:nowrap;}
#pop .radio-edit{display:grid; gap:6px; margin-top:8px; padding-top:8px; border-top:1px solid var(--line);}
#pop .radio-edit label{display:grid; gap:2px; color:var(--muted);}
#pop .radio-edit select{background:var(--bg); color:var(--text); border:1px solid var(--border); border-radius:6px;
  padding:5px 6px; font:inherit;}
#pop .radio-edit .note{margin:0; color:var(--muted);}
#pop .radio-edit small{color:var(--dim);}
#pop .radio-edit .msg{margin:0; min-height:1em;}
#pop .radio-edit .msg.ok{color:#3fb950;} #pop .radio-edit .msg.bad{color:var(--err);}
#pop .radio .hw-dot{position:relative; top:1px;}
#pop .radio small{display:block; color:var(--muted); overflow-wrap:anywhere;}
/* The radio's state, by your name: green online, white no radio
   needed, glowing orange connecting, red trouble. */
.hw-dot{width:10px; height:10px; border-radius:50%; flex-shrink:0;
  border:1px solid var(--border); background:#f2efe8;}
.hw-dot.online{background:#3fb950; border-color:#3fb950;}
.hw-dot.connecting{background:#f0a030; border-color:#f0a030; animation:hwglow 1.2s ease-in-out infinite;}
.hw-dot.error{background:#e5534b; border-color:#e5534b;}
@keyframes hwglow{0%,100%{box-shadow:0 0 0 0 rgba(240,160,48,.7);}50%{box-shadow:0 0 8px 3px rgba(240,160,48,.9);}}
#rooms div{padding:7px 10px; cursor:pointer; border-bottom:1px solid var(--line);
  overflow:hidden; text-overflow:ellipsis; white-space:nowrap;}
#rooms div:hover{background:var(--line);}
#rooms div.active{background:var(--ember); color:var(--bg); font-weight:bold;}
/* DM section nests plain divs inside #rooms, so the base row styling
   above (#rooms div{...}) already applies -- descendant selectors
   match at any depth, not just direct children. Only the header label
   and the unread badge need their own rules, and they need !important
   specifically: #rooms div's id-based selector outranks a bare class
   selector on specificity alone, so .dm-header's overrides would
   silently lose without it. */
.dm-header{
  padding:10px 10px 4px !important; cursor:default !important;
  font-size:.72rem; text-transform:uppercase; letter-spacing:.06em;
  color:var(--dim); border-bottom:none !important;
}
#rooms div.dm-entry.unread{color:var(--ember-bright); font-weight:bold;}
.tag{font-size:.72em; color:var(--muted); border:1px solid var(--border); border-radius:4px;
  padding:0 4px; margin-left:6px; font-weight:normal; vertical-align:middle;}
#log{flex:1; overflow-y:auto; padding:10px 12px; line-height:1.5;}
#log p{margin:0 0 3px; overflow-wrap:break-word; word-break:break-word;}
.nick{color:var(--ember);}
#log .held{color:var(--dim); font-size:.85em;}
#rooms .where{color:var(--dim); font-size:.8em;}
#log button.act{font:inherit; padding:2px 8px; cursor:pointer;}
#rooms .dm-entry.left{opacity:.6;}
#log .t{color:var(--dim); font-size:.85em; margin-right:.4em; font-variant-numeric:tabular-nums;}
.self .nick{color:var(--ember-bright);}
.system{color:var(--dim); font-style:italic;}
.action{color:var(--action); font-style:italic;}
.local{color:var(--dim);}
/* Private messages, visually distinct from room traffic so nobody
   mistakes one for something the whole room can see. */
.dm{color:var(--dm);}
.e2es{padding:6px 12px; font-size:12px; border-bottom:1px solid var(--line,#333);}
.e2es.ok{color:var(--dim);}
.e2es.wait{color:var(--dm);}
.e2es.no{color:var(--err);}
.dm .nick{color:var(--dm-nick);}
.err{color:var(--err);}
footer{
  border-top:1px solid var(--border); background:var(--panel);
  display:flex; gap:8px;
  /* Pad past the home-indicator / gesture area on devices that report
     one, so the input isn't flush against a bar the user can't move. */
  padding:8px;
  padding-bottom:calc(8px + env(safe-area-inset-bottom, 0px));
}
#in{
  flex:1; min-width:0; background:var(--bg); color:var(--text);
  border:1px solid var(--border); border-radius:4px; padding:9px 10px;
  font-family:inherit; font-size:14px;
}
#in:focus{outline:2px solid var(--ember); outline-offset:1px;}
#voice.rec{background:var(--err); color:var(--bg);}
button.play{font-size:.85em; padding:0 8px; margin-left:4px; cursor:pointer;}
button{
  background:var(--ember); color:var(--bg); border:none; border-radius:4px;
  padding:9px 16px; font-family:inherit; font-weight:bold; cursor:pointer;
}
button:hover{background:var(--ember-bright);}
/* The bar between the room list and the chat: drag it to widen the list
   (long names stop being cut), double-click it to put it back. */
#grip{width:7px; flex-shrink:0; cursor:col-resize; touch-action:none; align-self:stretch;
  background:var(--panel-2); border-right:1px solid var(--border);}
#grip:hover,#grip.drag{background:var(--ember);}
#rooms .mark{margin-right:5px;}
@media (max-width:520px){
  #side{width:96px;}
  header{font-size:13px;}
}
/* Language switcher, sitting just below the header. Small and out of
   the way -- used once per visit, not something that should compete
   with the actual conversation for attention. */
/* A real bar, not floating text: background + border-bottom matching
   header's own treatment, so this reads as a clearly separate band
   rather than blending into whatever comes next. Confirmed the bug
   this fixes directly: with no background/border and zero bottom
   padding, this used to sit with almost no visual clearance directly
   above #rooms -- itself a similarly dark, busy sidebar starting
   immediately below -- which is exactly what reads as the switcher
   "bleeding" into the room list on a narrow screen where everything
   stacks tightly. Padding is now symmetric top/bottom, not just top. */
.langbar{
  display:flex; gap:6px; padding:8px 12px; margin:0;
  background:var(--panel-2); border-bottom:1px solid var(--border);
}
.langbar a,.langbar span{
  min-width:36px; min-height:28px; display:flex; align-items:center;
  justify-content:center; padding:3px 9px; border-radius:6px;
  font-size:.72rem; font-weight:bold; text-decoration:none;
  border:1px solid var(--border);
}
.langbar a{color:var(--muted);}
.langbar a:hover,.langbar a:focus{color:var(--ember); border-color:var(--ember); outline:none;}
.langbar span.lang-active{background:var(--ember); color:var(--bg); border-color:var(--ember);}
"""

SCRIPT = """
var room=ROOM_INIT, lastId=0, nick=NICK_INIT, polling=false, pollAgain=false;
var log=document.getElementById('log');
(function(){
  // Drag the bar to size the room list; remembered on this device.
  var side=document.getElementById('side'), grip=document.getElementById('grip');
  if(!side || !grip) return;
  try{ var w=parseInt(localStorage.getItem('rrcSideW'),10); if(w>0) side.style.width=w+'px'; }catch(e){}
  function clamp(w){ return Math.max(80, Math.min(Math.round(window.innerWidth*0.7), w)); }
  grip.addEventListener('pointerdown', function(e){
    e.preventDefault();
    var x0=e.clientX, w0=side.offsetWidth;
    grip.classList.add('drag');
    try{ grip.setPointerCapture(e.pointerId); }catch(err){}
    function move(ev){ side.style.width=clamp(w0+ev.clientX-x0)+'px'; }
    function up(){
      grip.classList.remove('drag');
      grip.removeEventListener('pointermove', move);
      grip.removeEventListener('pointerup', up);
      grip.removeEventListener('pointercancel', up);
      try{ localStorage.setItem('rrcSideW', side.offsetWidth); }catch(err){}
    }
    grip.addEventListener('pointermove', move);
    grip.addEventListener('pointerup', up);
    grip.addEventListener('pointercancel', up);
  });
  grip.addEventListener('dblclick', function(){
    side.style.width='';
    try{ localStorage.removeItem('rrcSideW'); }catch(err){}
  });
})();
// DM thread state -- purely client-side and session-scoped, since the
// server has no concept of "threads": it just delivers a flat inbox
// per recipient (rrc.py's _dms). Grouping by sender, tracking unread
// counts, and remembering which thread is currently open all happen
// here, not on the board.
var dmThreads={}, dmUnread={}, viewingDM=null, lastIdBeforeDM=null;
// ---- Sealed DMs (1.0.0-beta.134, the end-to-end plan, E4) ----
// On a secure page, in a browser with X25519 and Ed25519 (e2e.js), this
// browser has its own Reticulum identity: its public key goes to the
// Stump, and a DM to someone whose key the Stump knows is sealed to them
// -- the Stumps carry it and can't open it. Otherwise (plain HTTP, an
// older browser, someone without a key, a bot) it goes as before, marked
// not secure (Rodrigo, 20 Dec).
var ME=null, I18N_E2E=I18N_E2E_INIT;
// ---- Asking a busy Stump (1.0.0-beta.136) ----
// A board takes a few connections at a time (10 on a CAM, 6 from one
// address); past that it answers 503 "busy, Retry-After: 2". Before, the
// page fetched three scripts at once on opening and a 503 lost one for good:
// sealed DMs showed raw, voice notes failed until a refresh (Rodrigo's
// bench, 20 Dec). Now the page loads e2e.js alone, the voice engine only
// when a voice note is sent or played, and asks again after 2 s when told
// busy. A request that may have reached the Stump (a POST cut off) isn't
// sent twice.
function wait(ms){ return new Promise(function(ok){ setTimeout(ok, ms); }); }
function fetchRetry(u, o, n){
  n=n||0;
  var post=!!(o && o.method && o.method!=='GET' && !o.again);
  return fetch(u, o).then(function(r){
    if(r.status===503 && n<4) return wait(2000).then(function(){ return fetchRetry(u, o, n+1); });
    return r;
  }, function(e){
    if(!post && n<4) return wait(2000).then(function(){ return fetchRetry(u, o, n+1); });
    throw e;
  });
}
var scripts={};
function loadScript(src, n){
  if(scripts[src]) return scripts[src];
  n=n||0;
  scripts[src]=new Promise(function(ok, no){
    var s=document.createElement('script');
    s.src=src; s.onload=ok;
    s.onerror=function(){ s.parentNode.removeChild(s); no(); };
    document.head.appendChild(s);
  }).catch(function(){
    delete scripts[src];
    if(n>=4) throw 'busy';
    return wait(2000).then(function(){ return loadScript(src, n+1); });
  });
  return scripts[src];
}
var engines={};
function voiceEngine(opus){
  var name=opus ? 'opus' : 'codec2';
  if(engines[name]) return engines[name];
  engines[name]=loadScript('/'+name+'.js').then(function(){
    return fetchRetry('/'+name+'.wasm');
  }).then(function(r){
    if(!r.ok) throw 'busy';
    return r.arrayBuffer();
  }).then(function(buf){
    return (opus ? Opus : Codec2).load(buf);
  }).catch(function(e){ delete engines[name]; throw e; });
  return engines[name];
}
// The key this browser gives comes with a proof that it's its own: the
// Stump's challenge, signed (1.0.0-beta.147).
var giving=false;
function e2eGive(){
  if(!ME || giving) return;
  giving=true;
  fetchRetry('/rrc/key?me=1').then(function(r){ return r.json(); })
   .then(function(d){ return E2E.prove(ME, d.challenge); })
   .then(function(s){
     // With it, the announce of this person's own address, for the apps on
     // LoRa they write with (1.0.0-beta.156, letters.py).
     return E2E.announce(ME, nick).then(function(a){
       return fetchRetry('/rrc/key',{method:'POST',body:E2E.hex(ME.pub)+' '+s+' '+a}); }); })
   .catch(function(){}).then(function(){ giving=false; });
}
// A profile's identity was unlocked at the portal and kept in this
// browser; a guest's is its own (1.0.0-beta.144). A profile whose
// identity isn't here (another browser cleared it): back to the portal.
var PROFILE=PROFILE_INIT, REL=REL_INIT, leaving=false, I18N_SYNC=I18N_SYNC_INIT;
function e2eStart(){
  if(!window.E2E) return;
  E2E.supported().then(function(ok){
    if(!ok) return null;
    if(!PROFILE) return E2E.mine();
    return E2E.profileId(PROFILE).then(function(id){
      if(id) return id;
      return fetch('/portal/leave',{method:'POST',credentials:'same-origin'})
        .then(function(){ location.href='/rrc'; return null; });
    });
  }).then(function(id){
    if(!id) return;
    ME=id; e2eGive();
    // The proof of work on this address's announce, once per identity, in
    // the background; announced again with it (1.0.0-beta.159).
    setTimeout(function(){ E2E.makeStamp(ME).then(function(made){ if(made) e2eGive(); }).catch(function(){}); }, 3000);
    // Sealed DMs that came before this browser's key was ready (a refresh
    // reads them at once): opened now (1.0.0-beta.147; they stayed closed).
    unopened.splice(0).forEach(function(u){ u[0].body=u[1]; e2eOpen(u[0]); });
  })
   .catch(function(){});
}
// {k: the key or null, asking: their Stump was asked for it, gone: nobody
// reachable by that name}. For someone on another Stump the first question
// takes a moment (rrc_mesh.remote_key).
function e2eAsk(q){
  return fetchRetry('/rrc/key?'+q).then(function(r){
    return r.json().then(function(d){ return r.ok ? {k:d} : {k:null, asking:!!d.asking, gone:!!d.gone}; });
  }).catch(function(){ return {k:null}; });
}
function e2eKeyBy(q){ return e2eAsk(q).then(function(a){ return a.k; }); }
// The same, waiting while their Stump is being asked.
function e2eKeyWait(q, n){
  n=n||0;
  return e2eAsk(q).then(function(a){
    if(!a.asking || n>14) return a.k;
    return wait(1500).then(function(){ return e2eKeyWait(q, n+1); });
  });
}
// The Signal way: the first key seen for a person is remembered, and a
// different one later is said (true), never silently taken.
function e2eChanged(who, pubHex){
  var k='e2e-peer:'+String(who).toLowerCase(), was=null;
  try{ was=localStorage.getItem(k); localStorage.setItem(k,pubHex); }catch(e){}
  return !!(was && was!==pubHex);
}
// How much text fits one packet for someone on LoRa, 0 for the others. This
// browser remembers it with their key: a Stump that restarted may not know
// where they are, and a longer one couldn't leave (1.0.0-beta.162).
function e2eFar(k, who, pubHex){
  var key='e2e-lora:'+String(k ? k.nick : who).toLowerCase(), v=null;
  try{
    if(k && !k.gone){
      if(k.via==='lora' && k.max) localStorage.setItem(key, k.max+' '+pubHex); else localStorage.removeItem(key);
    } else v=localStorage.getItem(key);
  }catch(e){}
  if(k && k.via==='lora' && k.max) return k.max;
  v=v ? v.split(' ') : [];
  return v[1]===pubHex ? parseInt(v[0], 10)||0 : 0;
}
// A guest's chosen name after the Stump restarted, which forgets it: given
// again, once per start, for the same key only (Rodrigo, 28 Dec). Like any
// /nick: a profile's name, or one someone took meanwhile, stays theirs.
var atSaid={};                      // key -> "I'm at this Stump" already sent to them from this page
var namedFor=null;
function keepName(n){
  if(PROFILE || !ME || !n || !bootId) return;
  var key='e2e-nick:'+E2E.hex(ME.address), want=null;
  try{
    if(!/^firefly-[0-9a-f]{4}$/.test(n)){ localStorage.setItem(key, n); namedFor=bootId; return; }
    want=localStorage.getItem(key);
  }catch(e){}
  if(!want || namedFor===bootId) return;
  namedFor=bootId;
  fetchRetry('/rrc/send',{method:'POST',body:'/nick '+want}).then(function(){ poll(); }).catch(function(){ namedFor=null; });
}
function e2eNote(who, text){
  var box=dmThreads[who]=dmThreads[who]||[], m={id:0, nick:'', body:text, kind:'note'};
  box.push(m);
  if(viewingDM===who) render(m);
}
// Who signed a sealed DM shown under the name `who` (h: the signer's
// address): {pub}, or {pub, other: their name} when it's someone else's
// key, or null. The key this browser remembers for the name first, then the
// one the Stump gives for it, then whoever holds that address
// (1.0.0-beta.147).
function e2eSigner(who, h){
  function base(n){ return String(n).split('@')[0].toLowerCase(); }
  function found(pub, name){ return base(name)===base(who) ? {pub:pub} : {pub:pub, other:name}; }
  var rem=e2eRemembered(who);
  return (rem ? E2E.lxmfAddress(E2E.unhex(rem)) : Promise.resolve(null)).then(function(a){
    if(a && E2E.hex(a)===h) return {pub:E2E.unhex(rem)};
    return e2eKeyWait('nick='+encodeURIComponent(who)).then(function(k){
      if(k && k.addr===h) return {pub:E2E.unhex(k.pub)};
      return e2eKeyBy('addr='+h).then(function(b){
        if(b) return found(E2E.unhex(b.pub), b.nick);
        return e2eByAddr(h).then(function(p){ return p ? found(p.pub, p.who) : null; });
      });
    });
  });
}
// The same sealed DM a second time (sent again by someone on the way):
// shown once. The Stump gives each DM an id; the same seal under another id
// is a repeat. (A refresh reads the same ids.) Known by the message's own
// hash, which its writer signed: an app may seal the same message again
// (1.0.0-beta.162; by the seal before: it showed each time). Also kept here,
// for a browser whose storage is full.
var seenHere={};
function e2eSeen(tail, m){
  var seen={}, was;
  try{ seen=JSON.parse(localStorage.getItem('e2e-seen')||'{}'); }catch(e){}
  if(seen[tail]===undefined && seenHere[tail]!==undefined) seen[tail]=seenHere[tail];
  else if(seen[tail]===undefined) seenHere[tail]=m.id;
  was=seen[tail];
  if(was!==undefined && was!==m.id){
    Object.keys(dmThreads).forEach(function(t){
      var i=dmThreads[t].indexOf(m);
      if(i>=0) dmThreads[t].splice(i,1);
    });
    return true;
  }
  if(was===undefined){
    seen[tail]=m.id;
    var ks=Object.keys(seen);
    while(ks.length>300) delete seen[ks.shift()];
    try{ localStorage.setItem('e2e-seen', JSON.stringify(seen)); }catch(e){}
  }
  return false;
}
// A sealed DM an app sent by radio to this person's own address
// (1.0.0-beta.156): the Stump can't say who wrote it. Opened, it says; the
// signature is checked, it goes in their thread, and the app is told it was
// opened. Their key not known yet: tried again, and said meanwhile.
var strangers=[];
function e2eStranger(m, raw, held){
  if(!ME){ strangers.push([m, raw, 0]); return; }
  var who=null, from='';
  E2E.open(ME, raw, function(h){
    from=h;
    return e2eKeyBy('addr='+h).then(function(k){
      if(k){ who=k.nick; return E2E.unhex(k.pub); }
      return e2eByAddr(h).then(function(p){ if(!p) return null; who=p.who; return p.pub; });
    });
  }).then(function(r){
    if(!r) return;
    if(Date.now()-(m.at||0)<120000){
      E2E.receipt(ME, raw).then(function(p){ return fetchRetry('/rrc/proof',{method:'POST',body:p}); }).catch(function(){});
    }
    if(held){
      dmThreads[held]=(dmThreads[held]||[]).filter(function(x){ return x!==m; });
      if(!dmThreads[held].length && viewingDM!==held){ delete dmThreads[held]; delete dmUnread[held]; }
    }
    if(e2eSeen(r.id, m)) return;
    Object.keys(dmThreads).concat(lastUsers).forEach(function(n){ if(n.toLowerCase()===who.toLowerCase()) who=n; });
    m.nick=who; m.body=r.text; m.sealed=m.secure=true;
    if(r.piece && !e2ePiece(m, who, r)) return;
    if(r.voice) e2eSound(m, r.voice);
    e2eFile(m, who);
    if(e2eChanged(who, E2E.hex(r.pub))) e2eNote(who, I18N_E2E.changed.replace('{nick}', who));
  }).catch(function(e){
    if(!/key unknown/.test(String(e && e.message))) return;
    strangers.push([m, raw, Date.now(), held||'mesh-'+from.slice(0,4)]);
    if(!held){ m.nick='mesh-'+from.slice(0,4); m.body=I18N_E2E.stranger; e2eFile(m, m.nick); }
  });
}
// Voice notes inside sealed DMs (1.0.0-beta.158): whole, or in pieces that
// came by radio, put together under the first one that came ("\u266a 3/9"
// until they're all here; Codec 2 plays with what came).
var pieces={};
function e2eSound(m, v){
  m.local={mode:v.mode, bits:v.bits};
  m.body=E2E.noteLabel(E2E.noteMs(v.mode, v.bits));
}
function e2ePiece(m, who, r){
  var c=r.piece, key=r.from+':'+c.id, g=pieces[key], have, bits, at=0;
  if(!g){
    var ks=Object.keys(pieces);
    if(ks.length>40) delete pieces[ks[0]];
    g=pieces[key]={m:m, parts:{}, n:c.n, mode:c.mode};
  }
  if(c.n!==g.n || c.mode!==g.mode) return false;
  g.parts[c.i]=c.bits;
  have=Object.keys(g.parts).map(Number).sort(function(a,b){ return a-b; });
  if(have.length===g.n || g.mode!==16){
    bits=new Uint8Array(have.reduce(function(s,i){ return s+g.parts[i].length; }, 0));
    have.forEach(function(i){ bits.set(g.parts[i], at); at+=g.parts[i].length; });
    e2eSound(g.m, {mode:g.mode, bits:bits});
  }
  if(have.length<g.n) g.m.body='\u266a '+have.length+'/'+g.n;
  if(g.m===m) return true;
  if(viewingDM===who) openDM(who);
  return false;
}
function e2eFile(m, who){
  adoptThread(who);
  // Opened after what came later (a refresh reads them all at once): in its
  // place, by the Stump's number (1.0.0-beta.162).
  var box=dmThreads[who]=dmThreads[who]||[], i=box.length;
  while(i>0 && m.id && box[i-1].id>m.id) i--;
  box.splice(i, 0, m);
  if(viewingDM!==who) dmUnread[who]=(dmUnread[who]||0)+1;
  else if(i<box.length-1) openDM(who); else render(m);
  renderDMSidebar();
}
function e2eStrangers(){
  var now=Date.now();
  strangers.splice(0).forEach(function(s){
    if(ME && now-s[2]>10000) e2eStranger(s[0], s[1], s[3]); else strangers.push(s);
  });
}
var unopened=[];
// Sealed DMs whose signer's key wasn't known yet: opened once it is
// (1.0.0-beta.148; they stayed closed until a refresh). Each once per key.
var unchecked=[];
function e2eRecheck(who, pub){
  var low=who.toLowerCase(), keep=[], now=[];
  unchecked.forEach(function(u){ (u[0].nick.toLowerCase()===low && u[0].tried!==pub ? now : keep).push(u); });
  unchecked=keep;
  now.forEach(function(u){ u[0].tried=pub; u[0].body=u[1]; e2eOpen(u[0]); });
}
function e2eOpen(m){
  // m.to: the sender's own copy of a DM, sealed to themselves (rrc.keep_sent)
  var raw=m.body, other=null, thread=m.to||m.nick;
  m.sealed=true;
  if(!ME){ unopened.push([m, raw]); m.body=I18N_E2E.here; return; }
  m.body=I18N_E2E.opening;
  E2E.open(ME, raw, function(h){
    if(m.to) return h===E2E.hex(ME.address) ? ME.pub : null;
    return e2eSigner(m.nick, h).then(function(s){ if(!s) return null; other=s.other; return s.pub; });
  }).then(function(r){
     if(!r){ m.body=I18N_E2E.notmine; return; }
     // (one that isn't from who it came under is counted apart)
     if(e2eSeen((other ? 'as '+String(m.nick).toLowerCase()+' ' : '')+r.id, m)) return;
     if(other){ m.body=I18N_E2E.other.split('{nick}').join(m.nick).replace('{who}', other); return; }
     m.body=r.text;
     if(r.piece && !e2ePiece(m, thread, r)){
       var i=(dmThreads[thread]||[]).indexOf(m);
       if(i>=0) dmThreads[thread].splice(i,1);
       return;
     }
     if(r.voice) e2eSound(m, r.voice);
     if(m.to){ m.secure=!!m.s; return; }
     m.secure=true;
     if(e2eChanged(m.nick, E2E.hex(r.pub))) e2eNote(m.nick, I18N_E2E.changed.replace('{nick}', m.nick));
   })
   .catch(function(e){
     m.body=I18N_E2E.bad;
     if(!m.to && /key unknown/.test(String(e && e.message))) unchecked.push([m, raw]);
   })
   .then(function(){ if(viewingDM===thread) openDM(thread); });
}
// The thread's status, one line above it (Rodrigo, 20 Dec, instead of a
// mark on each DM): 🔒 and the code, both keys known; ⏳ their key is
// missing for now but this browser remembers it, so DMs stay sealed and
// wait for them; ⚠ not secure. Asked again on each poll until 🔒.
var e2eSt=document.getElementById('e2es');
function e2eRemembered(who){
  try{ return localStorage.getItem('e2e-peer:'+String(who).toLowerCase()); }catch(e){ return null; }
}
var e2eText='';
function e2eShow(kind, text){ e2eSt.hidden=false; e2eSt.className='e2es '+kind; e2eText=text; e2eSt.dataset.kind=kind; e2eDraw(); }
// The seal, then the person: 🔒 stays, whether they're here or not; 🌙 says
// they're away (1.0.0-beta.151, claude/design-presence.md).
function e2eDraw(){
  if(!viewingDM || e2eSt.hidden) return;
  var p=e2eSt.dataset.kind==='ok' ? presence(viewingDM) : '', t=e2eText;
  if(p==='away') t+=' \\ud83c\\udf19 '+I18N_E2E.away;
  if(p==='left') t+=' \\u00b7 '+I18N_E2E.left;
  if(e2eSt.textContent!==t) e2eSt.textContent=t;
}
// Everyone on this Stump, whatever their room, and on the others (the poll's "people"):
// {nick: [room, away]}. 'here', 'away', 'left', or '' (a bot, or nobody this
// page ever saw here).
var people={}, wasHere={};
function presence(who){
  if(people[who]) return people[who][1] ? 'away' : 'here';
  if(stumps[who] || lastUsers.indexOf(who)>=0) return 'here';
  return wasHere[who] ? 'left' : '';
}
function moon(el){
  var s=document.createElement('span');
  s.className='moon'; s.textContent='\\ud83c\\udf19 '; s.title=I18N_E2E.away;
  s.setAttribute('role','img'); s.setAttribute('aria-label', I18N_E2E.away);
  el.insertBefore(s, el.firstChild);     // (first: a narrow column cuts the end)
}
function e2eStatus(){
  if(!viewingDM){ e2eSt.hidden=true; e2eSt.dataset.kind=''; return; }
  var who=viewingDM;
  if(!ME){ e2eShow('no', '⚠ '+I18N_E2E.insecure); return; }
  e2eAsk('nick='+encodeURIComponent(who)).then(function(a){
    var k=a.k;
    if(viewingDM!==who) return;
    if(k){
      if(k.gone) wasHere[who]=1;
      if(e2eChanged(k.nick, k.pub)) e2eNote(who, I18N_E2E.changed.replace('{nick}', who));
      e2eRecheck(who, k.pub);
      return E2E.safetyCode(ME.pub, E2E.unhex(k.pub)).then(function(c){
        if(viewingDM===who) e2eShow('ok', I18N_E2E.code.replace('{nick}', who).replace('{code}', c));
      });
    }
    if(a.asking) e2eShow('wait', I18N_E2E.asking.replace('{nick}', who));
    else if(a.gone) e2eShow('no', '⚠ '+I18N_E2E.gone.replace('{nick}', who));
    else if(e2eRemembered(who)) e2eShow('wait', I18N_E2E.waiting.replace('{nick}', who));
    else e2eShow('no', '⚠ '+I18N_E2E.insecure);
  });
}
// A signer's key by address, from the keys this browser remembers (the
// Stump may have restarted since): {pub, who}, or null.
function e2eByAddr(h){
  var keys=[];
  try{
    for(var i=0;i<localStorage.length;i++){
      var n=localStorage.key(i);
      if(n.indexOf('e2e-peer:')===0) keys.push([localStorage.getItem(n), n.slice(9)]);
    }
  }catch(e){}
  return Promise.all(keys.map(function(p){
    return E2E.lxmfAddress(E2E.unhex(p[0])).then(function(a){ return E2E.hex(a)===h ? {pub:E2E.unhex(p[0]), who:p[1]} : null; });
  })).then(function(r){ return r.filter(function(x){ return x; })[0]||null; });
}

// A tribe's gate (the poll's "gate", 1.0.0-beta.172): {in: a member, me: a
// gatekeeper, keepers: [names], page: where a gatekeeper lets people in}.
var gate=null, GATE_IN=GATE_INIT;
function keeperTag(el, name){
  if(!gate || gate.keepers.indexOf(name)<0) return;
  var w=document.createElement('span');
  w.className='where'; w.textContent=' '+I18N_GATE.keeper;
  el.appendChild(w);
}
// A code a gatekeeper sent: tapped, it's used. (It works for that person only.)
function acts(h){
  return h.replace(/[/]enter ([A-Z0-9]{4}-[A-Z0-9]{4})/g, '<button type="button" class="act" data-go="/enter $1">/enter $1</button>');
}
// Nicks the server knows are other Stump nodes (their stump.node beacons).
var stumps={};
// Ids of DMs already placed in a thread (see the poll handler).
var dmSeen={};
// A thread you started by typing a name ("/msg BOB") is keyed as typed;
// the server matches names case-insensitively, so the reply comes from
// "Bob". When it does, fold the typed-case thread into the sender's
// exact name, so one conversation stays one thread.
function adoptThread(exact){
  var low=exact.toLowerCase();
  for(var k in dmThreads){
    if(k!==exact && k.toLowerCase()===low){
      dmThreads[exact]=(dmThreads[exact]||[]).concat(dmThreads[k]);
      delete dmThreads[k];
      if(dmUnread[k]){ dmUnread[exact]=(dmUnread[exact]||0)+dmUnread[k]; delete dmUnread[k]; }
      if(viewingDM===k) viewingDM=exact;
    }
  }
}
// Someone known by a new name (the server's "renamed": old -> new, e.g. a
// FireFly's new nickname, or its LoRa name giving way to its Wi-Fi one):
// the thread under the old name is theirs, folded into the new one.
function followRenames(map){
  for(var old in map){
    var nu=map[old];
    if(!nu || nu===old || !dmThreads[old]) continue;
    // (The old name's part came first, unless its times say otherwise.)
    var a=dmThreads[old], b=dmThreads[nu]||[];
    dmThreads[nu]=(a[0] && b[0] && a[0].at && b[0].at && b[0].at<a[0].at) ? b.concat(a) : a.concat(b);
    delete dmThreads[old];
    if(dmUnread[old]){ dmUnread[nu]=(dmUnread[nu]||0)+dmUnread[old]; delete dmUnread[old]; }
    if(viewingDM===old){ viewingDM=nu; if(typeof openDM==='function') openDM(nu); }
  }
}
function stumpTag(el, name){
  // A log in front of another Stump of the chain. A separate element,
  // never part of the name: the name is what /msg and openDM use, so it
  // has to stay exactly the nick.
  el.title=name;               // the whole name, when the column cuts it
  if(!stumps[name]) return;
  var t=document.createElement('span');
  t.className='mark';
  t.textContent='\\ud83e\\udeb5';
  el.insertBefore(t, el.firstChild);
}
var lastUsers=[];
var PROF=I18N_PROFILE, HWT=I18N_HW, RAD=I18N_RADIO, registered=false, nodeInfo=null, hwInfo=null, radioOpen=false, radioMsg='';
function setHw(h){
  // The status dot by your name, at the foot of the column.
  hwInfo=h;
  var dot=document.getElementById('hw');
  if(dot){ dot.className='hw-dot '+h.state; dot.title=HWT[h.state]||h.state; }
}
function renderProfile(force){
  var me=document.getElementById('me');
  if(me && me.textContent!==nick) me.textContent=nick;
  var p=document.getElementById('pop');
  if(!p || p.hidden) return;
  // Not under someone typing or setting the radio: polls leave it alone.
  if(!force && (radioOpen || (document.activeElement && p.contains(document.activeElement)))) return;
  p.innerHTML='';
  function head(t){ var d=document.createElement('div'); d.className='ph'; d.textContent=t; p.appendChild(d); }
  function val(t){ var d=document.createElement('div'); d.className='pv'; d.textContent=t; p.appendChild(d); return d; }
  head(PROF.you);
  var f=document.createElement('form');
  var i=document.createElement('input'); i.id='pnick'; i.value=nick; i.maxLength=16; i.setAttribute('aria-label', PROF.nick);
  var b=document.createElement('button'); b.type='submit'; b.textContent=PROF.set;
  f.appendChild(i); f.appendChild(b);
  f.onsubmit=function(e){ e.preventDefault(); var v=i.value.trim(); if(v && v!==nick){ send('/nick '+v); } i.blur(); closePop(); };
  p.appendChild(f);
  var pl=document.createElement('a'); pl.className='pv';
  if(registered){ pl.href='/profile'; pl.textContent=PROF.mine; }
  else{
    // A guest can't keep this identity: registering is at the portal, anew.
    // With their own key: leaving takes it out of this browser (the portal).
    pl.href='/rrc'; pl.textContent=(ME && ME.own) ? PROF.own : PROF.reg;
    pl.onclick=function(e){ e.preventDefault();
      fetch('/portal/leave',{method:'POST',credentials:'same-origin'}).then(function(){ location.href='/rrc'; }); };
  }
  p.appendChild(pl);
  if(gate && gate.page){
    var gl=document.createElement('a'); gl.className='pv'; gl.href=gate.page; gl.textContent=I18N_GATE.page;
    p.appendChild(gl);
  }
  if(nodeInfo){
    head(PROF.stump);
    val(nodeInfo.name||'?');
    if(nodeInfo.lxmf){ var l=val(nodeInfo.lxmf); l.style.color='var(--muted)'; }
  }
  head(PROF.radio);
  var st=hwInfo?hwInfo.state:'none';
  var lines=(hwInfo && hwInfo.title)?hwInfo.title.split('\\n'):[''];
  var hasRadio=!!(hwInfo && hwInfo.settings);
  lines.forEach(function(l){
    var r=document.createElement(hasRadio?'button':'div'); r.className='radio';
    if(hasRadio){ r.type='button'; r.setAttribute('aria-expanded', radioOpen?'true':'false');
      r.onclick=function(){ radioOpen=!radioOpen; radioMsg=''; renderProfile(true); }; }
    var d=document.createElement('span'); d.className='hw-dot '+st;
    var t=document.createElement('div'); t.textContent=HWT[st]||st;
    if(l){ var sm=document.createElement('small'); sm.textContent=l; t.appendChild(sm); }
    r.appendChild(d); r.appendChild(t);
    if(hasRadio){ var c=document.createElement('span'); c.className='chev'; c.textContent=radioOpen?'\u25be':RAD.tap+' \u25b8'; r.appendChild(c); }
    p.appendChild(r);
  });
  if(hasRadio && radioOpen) p.appendChild(radioEditor(hwInfo.settings, hwInfo.edit));
}
function radioEditor(cur, can){
  // The radio's settings, under its row: the pop-up grows. Only whoever
  // runs the Stump may apply them (/admin/radio.json checks it again).
  var box=document.createElement('form'); box.className='radio-edit';
  var note=document.createElement('p'); note.className='note'; note.textContent=can?RAD.intro:RAD.owner; box.appendChild(note);
  function row(label, ctl){ var l=document.createElement('label'); l.textContent=label; l.appendChild(ctl); box.appendChild(l); return ctl; }
  function sel(name, values, value, fmt){
    var s=document.createElement('select'); s.name=name;
    values.forEach(function(v){ var o=document.createElement('option'); o.value=v; o.textContent=fmt?fmt(v):v; if(v===value) o.selected=true; s.appendChild(o); });
    return s;
  }
  function range(a,b){ var r=[]; for(var x=a;x<=b;x++) r.push(x); return r; }
  var f=document.createElement('input'); f.name='freq'; f.inputMode='decimal'; f.value=(cur.frequency/1e6).toFixed(3);
  f.setAttribute('list','freqs');
  var dl=document.createElement('datalist'); dl.id='freqs';
  ['915.000','868.000','869.525','433.000'].forEach(function(v){ var o=document.createElement('option'); o.value=v; dl.appendChild(o); });
  row(RAD.freq, f); box.appendChild(dl);
  var hint=document.createElement('small'); hint.textContent=RAD.presets; box.appendChild(hint);
  row(RAD.bw, sel('bw', RAD.bandwidths, cur.bandwidth, function(v){ return (v/1000)+' kHz'; }));
  row(RAD.sf, sel('sf', range(RAD.sf_range[0], RAD.sf_range[1]), cur.sf));
  row(RAD.cr, sel('cr', range(RAD.cr_range[0], RAD.cr_range[1]), cur.cr, function(v){ return '4/'+v; }));
  var tx=document.createElement('input'); tx.name='txp'; tx.type='number'; tx.min=RAD.txp_range[0]; tx.max=RAD.txp_range[1]; tx.value=cur.txpower;
  row(RAD.txp, tx);
  var go=document.createElement('button'); go.type='submit'; go.textContent=RAD.apply; box.appendChild(go);
  var msg=document.createElement('p'); msg.className='msg'; msg.textContent=radioMsg; box.appendChild(msg);
  if(!can){ Array.prototype.forEach.call(box.querySelectorAll('input,select,button'), function(e){ e.disabled=true; }); }
  box.onsubmit=function(e){
    e.preventDefault();
    var body=['freq','bw','sf','cr','txp'].map(function(k){ return k+'='+encodeURIComponent(box.elements[k].value); }).join('&');
    go.disabled=true;
    fetch('/admin/radio.json',{method:'POST',body:body,credentials:'same-origin',
      headers:{'Content-Type':'application/x-www-form-urlencoded'}})
      .then(function(r){ return r.json(); })
      .then(function(d){ radioMsg=d.message||''; msg.textContent=radioMsg; msg.className='msg '+(d.ok?'ok':'bad'); })
      .catch(function(){ msg.textContent='\u2715'; })
      .then(function(){ go.disabled=false; });
  };
  return box;
}
function closePop(){
  var p=document.getElementById('pop'), btn=document.getElementById('me-btn');
  if(p){ p.hidden=true; } if(btn){ btn.setAttribute('aria-expanded','false'); }
}
(function(){
  var btn=document.getElementById('me-btn'), p=document.getElementById('pop');
  if(!btn || !p) return;
  btn.setAttribute('aria-expanded','false');
  btn.onclick=function(e){
    e.stopPropagation();
    if(p.hidden){ p.hidden=false; btn.setAttribute('aria-expanded','true'); radioOpen=false; renderProfile(true); }
    else closePop();
  };
  p.onclick=function(e){ e.stopPropagation(); };
  document.addEventListener('click', closePop);
  document.addEventListener('keydown', function(e){ if(e.key==='Escape') closePop(); });
})();
// The Stumps on this Wi-Fi not connected yet (the poll's "arriving").
var arriving=[];
function renderStumps(){
  // The other Stumps, together at the bottom of the column (with their
  // DM threads, if any), after the people.
  var old=document.getElementById('stump-section');
  if(old) old.remove();
  var box=document.getElementById('rooms');
  if(!box) return;
  var seen={}, names=[];
  lastUsers.concat(Object.keys(dmThreads)).forEach(function(u){
    if(stumps[u] && u!==nick && !seen[u]){ seen[u]=1; names.push(u); }
  });
  var coming=arriving.filter(function(n){ return !stumps[n]; });
  if(names.length===0 && coming.length===0) return;
  var sec=document.createElement('div');
  sec.id='stump-section';
  var hdr=document.createElement('div');
  hdr.className='dm-header';
  hdr.textContent=I18N_STUMPS;
  sec.appendChild(hdr);
  names.sort().forEach(function(u){
    var unread=dmUnread[u]||0;
    var d=document.createElement('div');
    d.className='dm-entry'+(viewingDM===u?' active':'')+(unread>0?' unread':'');
    d.textContent=u+(unread>0?' ('+unread+')':'');
    stumpTag(d, u);
    d.onclick=function(){ openDM(u); };
    sec.appendChild(d);
  });
  coming.forEach(function(n){
    var d=document.createElement('div');
    d.className='dm-entry coming'; d.textContent='\\u23f3 '+n; d.title=I18N_SYNC.arriving;
    sec.appendChild(d);
  });
  box.appendChild(sec);
}
// This Stump just started and is meeting the others (arrivals.py): the same
// loading screen as before the chat, over the page; gone when it's over.
function syncScreen(list){
  var el=document.getElementById('sync');
  if(!list){ if(el){ el.remove(); inp.focus(); } return; }
  if(!el){
    el=document.createElement('div'); el.id='sync'; el.className='sync'; el.setAttribute('role','status');
    document.body.appendChild(el);
    inp.blur();
  }
  syncFill(el, list);
}
var inp=document.getElementById('in');
// The most recent user list from a poll, in each person's own
// server-registered case. find_client_by_nick() on the server is
// deliberately case-insensitive (so a DM to "BOB" still reaches
// "Bob"), but dmThreads here is a plain object keyed by whatever
// string was actually used -- typing "/msg BOB hello" would key the
// sent side "BOB" while Bob's own reply arrives with m.nick "Bob",
// splitting one conversation into two separate sidebar entries.
// Resolving a typed target against this list before using it as a key
// keeps both sides of a conversation under the one case Bob actually
// registered with. Confirmed directly: without this, typing a
// different case than someone's real nick reproduces exactly that
// split-thread symptom.
var knownUsers=[];

// Escapes the five characters that matter in HTML. The previous
// version set textContent on a throwaway div and read back innerHTML,
// which neutralises < and > but leaves quotes alone. That is safe while
// every interpolation lands in text position, as they all currently do
// -- but the moment a value goes into an attribute (title="...", say)
// unescaped quotes become an injection point. Escaping here means that
// future change cannot silently open a hole.
function esc(s){
  return String(s).replace(/[&<>"']/g, function(c){
    return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];
  });
}

// ---- Voice notes ----
// Opus, or what the Stump says to send by radio (rrc.voice_plan; cleaned up
// first by web/voice.js, 1.0.0-beta.169). Two ways to record, one pipeline after that:
//  - On a secure (HTTPS) page -- a node with a certificate, see
//    docs/HTTPS_SETUP.md -- the microphone is recorded live (getUserMedia
//    + MediaRecorder): tap ♪, tap ■ to send.
//  - On plain HTTP, or if microphone access is refused: HTML Media
//    Capture, <input type=file accept=audio/* capture>, which hands the
//    job to the device's own recorder and gives back a file. On iPhone,
//    Safari may offer a file picker instead of a recorder.
// Either way the audio is decoded, brought to the codec's rate, levelled and
// encoded here, then sent to /rrc/voice.
// Notes are sent in Opus (LXMF mode 16, an Ogg Opus file), FireFly's
// default; Codec 2 notes (modes 3-9) from others still play.
var VOICE=I18N_VOICE, VOICE_MODE=16, VOICE_RATE=16000, VOICE_MAX_S=15, VOICE_MIN_S=0.6;
var voiceCtx=null, voiceBusy=false, voiceRec=null, voiceChunks=[], voiceTimer=null;
var vbtn=document.getElementById('voice'), vfile=document.getElementById('voicefile');
function updateVoiceButton(){ vbtn.style.display = viewingDM ? '' : 'none'; }
function liveMic(){
  return !!(window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder);
}
// With a certificate, the chat stays on plain HTTP (its polls are free
// there) and the microphone opens in a small HTTPS window, /rrc/rec, that
// records and hands the audio back here (postMessage). Only if this phone
// accepts the certificate: checked once, quietly, like the old upgrade.
var REC_URL=REC_URL_INIT, recOrigin=REC_URL ? REC_URL.split('/').slice(0,3).join('/') : '', recOk=false, recTo=null;
if(REC_URL && !window.isSecureContext){
  fetch(recOrigin+'/tls-ok',{mode:'no-cors',cache:'no-store'}).then(function(){ recOk=true; }, function(){});
}
window.addEventListener('message', function(e){
  if(!recOrigin || e.origin!==recOrigin || !e.data || !e.data.stumpVoice || !recTo) return;
  var to=recTo; recTo=null;
  sendVoiceFrom(e.data.stumpVoice, to);
});
function voiceState(busy){
  voiceBusy=busy; vbtn.disabled=busy; vbtn.textContent = busy ? '\u22ef' : '\u266a';
}
function readFile(f){
  // File.arrayBuffer() is missing on older iPhones (Safari < 14).
  if(f.arrayBuffer) return f.arrayBuffer();
  return new Promise(function(res, rej){
    var r=new FileReader(); r.onload=function(){ res(r.result); }; r.onerror=rej; r.readAsArrayBuffer(f);
  });
}
function audioCtx(){
  if(!voiceCtx){ var C=window.AudioContext||window.webkitAudioContext; voiceCtx=new C(); }
  if(voiceCtx.state==='suspended') voiceCtx.resume();
  return voiceCtx;
}
function decodeAny(buf){
  // Callback form: older Safari has no promise-returning decodeAudioData.
  var ctx=audioCtx();
  return new Promise(function(res, rej){ ctx.decodeAudioData(buf, res, rej); });
}
// Any recording -> 8 kHz 16-bit mono, per FireFly's spec: windowed-sinc
// low-pass at 3.6 kHz while resampling (no folding of >4 kHz sound into
// the voice band), DC removed (~60 Hz high-pass), peak brought to ~70 %
// with at most 4x gain, capped at 15 s. null if shorter than 0.6 s.
function prepVoice(ab, rate){
  rate = rate || VOICE_RATE;
  var sr=ab.sampleRate, ch=ab.numberOfChannels, n=Math.min(ab.length, Math.floor(VOICE_MAX_S*sr));
  var x=new Float32Array(n), c, i;
  for(c=0;c<ch;c++){ var d=ab.getChannelData(c); for(i=0;i<n;i++) x[i]+=d[i]/ch; }
  var ratio=sr/rate, outN=Math.floor(n/ratio);
  if(outN < VOICE_MIN_S*rate) return null;
  // Low-pass at 0.45 x the target rate: 3.6 kHz for 8 kHz (Codec 2), 7.2 kHz
  // for 16 kHz (Opus) -- nothing above the new Nyquist folds back.
  var fc=Math.min(0.45*rate, sr*0.45)/sr, H=Math.ceil(4/fc), y=new Float32Array(outN), k, j;
  for(k=0;k<outN;k++){
    var t=k*ratio, j0=Math.floor(t), acc=0;
    for(j=j0-H+1;j<=j0+H;j++){
      // Past either end, the edge sample is repeated rather than the tap
      // dropped: dropped taps made the first and last samples ramp from
      // half level, a step the DC filter and levelling then mistook for
      // signal.
      var xj=x[j<0?0:(j>=n?n-1:j)];
      var u=t-j, v=u/H, w=0.42+0.5*Math.cos(Math.PI*v)+0.08*Math.cos(2*Math.PI*v);
      var s=(u===0)?1:Math.sin(2*Math.PI*fc*u)/(2*Math.PI*fc*u);
      acc+=xj*2*fc*s*w;
    }
    y[k]=acc;
  }
  // The high-pass starts from the first sample, not from zero: from zero,
  // a DC offset arrives as a step, its transient became the "peak", and
  // levelling then left the actual speech far too quiet.
  var a=Math.exp(-2*Math.PI*60/rate), prevX=outN?y[0]:0, prevY=0, peak=0;
  for(k=0;k<outN;k++){ var hp=a*(prevY+y[k]-prevX); prevX=y[k]; prevY=hp; y[k]=hp; peak=Math.max(peak, Math.abs(hp)); }
  var gain=peak>0 ? Math.min(4, 0.7/peak) : 1, out=new Int16Array(outN);
  for(k=0;k<outN;k++){ var z=Math.max(-1, Math.min(1, y[k]*gain)); out[k]=Math.round(z*32767); }
  return out;
}
function sendVoiceFrom(buf, toNick){
  var to=toNick||viewingDM;
  if(!to) return;
  voiceState(true);
  var decoded=decodeAny(buf).then(null, function(){ throw 'unreadable'; }), q='/rrc/voice?to='+encodeURIComponent(to);
  function post(u, body){ return fetchRetry(u, {method:'POST', body:body}).then(function(r){ return r.json(); }); }
  // Sealed when this browser can and the key is known, as a text (send()).
  var key=!ME ? Promise.resolve(null) : e2eKeyWait('nick='+encodeURIComponent(to)).then(function(k){
    if(k && e2eChanged(k.nick, k.pub)) e2eNote(to, I18N_E2E.changed.replace('{nick}', k.nick));
    var p=k ? k.pub : e2eRemembered(to);
    return p ? E2E.unhex(p) : null;
  });
  // What it may be: the codec, whole or in pieces for the radio, or none.
  function plan(n){
    return fetchRetry('/rrc/voice?for='+encodeURIComponent(to)).then(function(r){ return r.json(); }).then(function(d){
      return d.asking && n<14 ? wait(1500).then(function(){ return plan(n+1); }) : d;
    });
  }
  decoded.then(function(ab){
    return key.then(function(pub){ return plan(0).then(function(how){
      if(how.no){ line(esc(how.no),'local'); return; }
      var mode=how.mode||VOICE_MODE, air=how.lora||mode!==16, rate=mode===16 ? VOICE_RATE : 8000, pcm=prepVoice(ab, rate);
      if(!pcm){ line(esc(VOICE.length),'local'); return; }
      // By radio: cleaned up first (web/voice.js), it's small and shows it.
      return (air ? loadScript('/voice.js') : Promise.resolve()).then(function(){ return voiceEngine(mode===16); }).then(function(){
        if(air) pcm=VoicePrep.run(pcm, rate);
        var note={mode:mode, bits:mode===16 ? Opus.encode(pcm, how.lora) : Codec2.encode(mode, pcm)}, ms=0, d;
        if(!pub) d=post(q+'&mode='+mode, note.bits);
        else{
          ms=E2E.noteMs(mode, note.bits);
          d=how.lora ? E2E.sealPieces(ME, pub, note).then(function(ps){ return sendPieces(q+'&sealed=p&ms='+ms, ps, 0); })
            : E2E.sealNote(ME, pub, note, E2E.noteLabel(ms)).then(function(s){ return post(q+'&sealed=1&ms='+ms, s); });
        }
        return d.then(function(d){ return voiceSent(to, note, d, !!pub); });
      });
    }); });
  }).then(function(){ voiceState(false); }).catch(function(e){
    // A recording the browser can't decode is not a connection problem.
    line(esc(e==='unreadable' ? VOICE.unreadable : I18N_NOT_SENT),'err');
    voiceState(false);
  });
}
// The pieces, each behind its length, as many as fit in one request.
function sendPieces(u, ps, part){
  var n=0, size=0, body, at=0;
  while(n<ps.length && size+2+ps[n].length<=8000){ size+=2+ps[n].length; n++; }
  body=new Uint8Array(size);
  ps.slice(0,n).forEach(function(p){ body[at]=p.length>>8; body[at+1]=p.length&255; body.set(p, at+2); at+=2+p.length; });
  return fetchRetry(u+'&part='+part, {method:'POST', body:body}).then(function(r){ return r.json(); }).then(function(d){
    var ok=(d.replies||[]).some(function(t){ return t.indexOf('[DM] <'+nick+'>: ')===0; });
    return ok && n<ps.length ? sendPieces(u, ps.slice(n), part+1) : d;
  });
}
function voiceSent(to, note, d, secure){
  var mineTag='[DM] <'+nick+'>: ', ok=null;
  (d.replies||[]).forEach(function(t){ if(ok===null && t.indexOf(mineTag)===0) ok=t; });
  if(ok===null){
    (d.replies||[]).forEach(function(t){ labelled(line(esc(t),'local'), t.charAt(0)); });
    return;
  }
  // Your own copy, sealed to you, kept with your DMs (as a text's).
  var ms=ME ? E2E.noteMs(note.mode, note.bits) : 0;
  return (!ME ? Promise.resolve({}) : E2E.sealNote(ME, ME.pub, note, E2E.noteLabel(ms)).then(function(s){
    return fetchRetry('/rrc/voice?sealed=me&ms='+ms, {method:'POST', body:s});
  }).then(function(r){ return r.json(); }).catch(function(){ return {}; })).then(function(c){
    if(c.sent_id && c.held) held[c.sent_id]=c.held;
    if(c.sent_id && dmSeen[c.sent_id]){ setHeld(held); return; }
    if(c.sent_id) dmSeen[c.sent_id]=1;
    var m={id:c.sent_id||0, nick:nick, body:ok.slice(mineTag.length), kind:'dm', at:Date.now(), secure:secure, local:note};
    var box=dmThreads[to]=dmThreads[to]||[]; box.push(m);
    if(viewingDM===to) render(m);
    (d.replies||[]).forEach(function(t){ if(t.indexOf(mineTag)!==0) labelled(line(esc(t),'local'), t.charAt(0)); });
  });
}
// A sealed note, fetched and opened when it's played: who signed it is
// checked, and how long it really is.
function openNote(m){
  if(!ME) return Promise.reject(I18N_E2E.here);
  return fetchRetry('/rrc/voice?id='+m.id).then(function(r){ if(!r.ok) throw 0; return r.arrayBuffer(); }).then(function(a){
    var other=null;
    return E2E.openRaw(ME, new Uint8Array(a), function(h){
      if(m.to) return h===E2E.hex(ME.address) ? ME.pub : null;
      return e2eSigner(m.nick, h).then(function(s){ if(!s) return null; other=s.other; return s.pub; });
    }).then(function(r){
      if(other) throw I18N_E2E.other.split('{nick}').join(m.nick).replace('{who}', other);
      if(!r || !r.voice) throw I18N_E2E.notmine;
      var ms=E2E.noteMs(r.voice.mode, r.voice.bits);
      if(ms>VOICE_MAX_S*1000+200) throw VOICE.unplayable;
      var was=m.body;
      m.body=E2E.noteLabel(ms); m.secure=m.to ? !!m.s : true; m.local=r.voice;
      if(was!==m.body && viewingDM) openDM(viewingDM);
      return r.voice;
    }, function(){ throw I18N_E2E.bad; });
  });
}
function voiceFailed(){ line(esc(VOICE.unreadable),'err'); voiceState(false); }
vbtn.onclick=function(){
  if(voiceRec){ voiceRec.stop(); return; }
  if(voiceBusy) return;
  if(!liveMic()){
    if(recOk){
      recTo=viewingDM;
      var w=window.open(REC_URL+'?o='+encodeURIComponent(location.origin), 'stumprec', 'width=380,height=440');
      if(w) return;
      recTo=null;               // pop-up blocked: the recorder app instead
    }
    vfile.click(); return;
  }
  navigator.mediaDevices.getUserMedia({audio:true}).then(function(stream){
    voiceChunks=[]; voiceRec=new MediaRecorder(stream);
    voiceRec.ondataavailable=function(e){ if(e.data && e.data.size) voiceChunks.push(e.data); };
    voiceRec.onstop=function(){
      stream.getTracks().forEach(function(t){ t.stop(); });
      clearTimeout(voiceTimer); voiceRec=null;
      vbtn.className=''; vbtn.title=VOICE.record;
      readFile(new Blob(voiceChunks)).then(sendVoiceFrom, voiceFailed);
    };
    voiceRec.start(); vbtn.textContent='\u25a0'; vbtn.className='rec'; vbtn.title=VOICE.recording;
    voiceTimer=setTimeout(function(){ if(voiceRec) voiceRec.stop(); }, VOICE_MAX_S*1000);
  }, function(){ vfile.click(); });   // permission refused or no microphone: the recorder app instead
};
vfile.onchange=function(){
  var f=vfile.files[0]; vfile.value='';
  if(f) readFile(f).then(sendVoiceFrom, voiceFailed);
};
function addPlay(p, m){
  var mode=m.local ? m.local.mode : m.voice.sealed ? 16 : m.voice.mode;
  if([3,4,5,6,7,8,9,16].indexOf(mode)<0){
    var u=document.createElement('small'); u.textContent=' ('+VOICE.unplayable+')'; p.appendChild(u); return;
  }
  var b=document.createElement('button'); b.className='play'; b.textContent='\u25b6'; b.title=VOICE.record;
  b.onclick=function(){
    var ctx=audioCtx();   // created inside the tap, so playback is allowed
    if(!m.local && m.voice.sealed){
      b.disabled=true;
      openNote(m).then(function(v){ mode=v.mode; b.disabled=false; b.onclick(); },
        function(e){ b.disabled=false; line(esc(typeof e==='string' ? e : I18N_E2E.bad),'err'); });
      return;
    }
    var bits=m.local ? Promise.resolve(m.local.bits)
      : fetchRetry('/rrc/voice?id='+m.id).then(function(r){ if(!r.ok) throw 0; return r.arrayBuffer(); })
          .then(function(a){ return new Uint8Array(a); });
    var opus=(mode===16), codec=voiceEngine(opus);
    Promise.all([codec, bits]).then(function(r){
      // Opus decodes at 48 kHz (every browser takes that rate); Codec 2 at 8 kHz.
      var pcm=opus ? Opus.decode(r[1]) : Codec2.decode(mode, r[1]), rate=opus ? 48000 : 8000, buf, f, i;
      try { buf=ctx.createBuffer(1, pcm.length, rate); f=buf.getChannelData(0); for(i=0;i<pcm.length;i++) f[i]=pcm[i]/32768; }
      catch(e){
        // Browsers without 8 kHz buffers: upsample to the context's rate.
        var R=ctx.sampleRate, n=Math.floor(pcm.length*R/rate);
        buf=ctx.createBuffer(1, n, R); f=buf.getChannelData(0);
        for(i=0;i<n;i++){ var t=i*rate/R, j=Math.floor(t), a=t-j; f[i]=((pcm[j]||0)*(1-a)+(pcm[j+1]||0)*a)/32768; }
      }
      var src=ctx.createBufferSource(); src.buffer=buf; src.connect(ctx.destination); src.start(0);
    }).catch(function(){ line(esc(VOICE.unplayable),'err'); });
  };
  p.appendChild(document.createTextNode(' ')); p.appendChild(b);
}

function line(html, cls){
  var p=document.createElement('p');
  if(cls) p.className=cls;
  p.innerHTML=html;
  log.appendChild(p);
  log.scrollTop=log.scrollHeight;
  return p;
}
// Room activity and DMs are symbols (rrc.ev_*), the same for every
// reader. Each symbol line also gets a label in THIS reader's language,
// for the tooltip and for screen readers, which would otherwise say
// "check mark" or "circled minus".
var SYMBOLS=I18N_SYMBOLS;
function labelled(p, glyph){
  var t=SYMBOLS[glyph];
  if(t){ p.title=t; p.setAttribute('aria-label', t+': '+p.textContent.slice(glyph.length).trim()); }
  return p;
}

// Each line's time on THIS device's clock (1.0.0-beta.109): the Stump
// says how long ago the line reached it ("age", from its own steady
// clock), and the reader's clock does the rest -- the Stump's own date
// doesn't matter. Worked out once, when the line reaches this page
// (1.0.0-beta.149: it was at every drawing, so a line read "16:15", then
// "16:16" a minute later). A line read again keeps the time it had: its age
// is in whole seconds, and could fall in the next minute.
var seenAt={}, seenN=0;
function stamp(m){
  if(m.at || typeof m.age!=='number') return m;
  m.at=Date.now()-m.age*1000;
  if(m.id){
    var was=seenAt[m.id];
    if(was && Math.abs(was-m.at)<10000) m.at=was;     // (else another line: the ids start again with the Stump)
    else{
      if(++seenN>2000){ seenAt={}; seenN=0; }
      seenAt[m.id]=m.at;
    }
  }
  return m;
}
function when(m){
  stamp(m);
  if(!m.at) return '';
  var d=new Date(m.at);
  var h=d.getHours(), mi=d.getMinutes();
  return '<span class="t" title="'+d.toLocaleString()+'">'+(h<10?'0':'')+h+':'+(mi<10?'0':'')+mi+'</span>';
}

// Your DMs still kept for their reader ({id: "ram" or "sd"}, rrc.waiting):
// said on the message itself, until it's delivered (1.0.0-beta.149).
var held={};
function heldMark(p, id, to){
  var s=p.querySelector('.held'), w=id && held[id];
  if(!w){ if(s) s.remove(); return; }
  if(!s){ s=document.createElement('span'); s.className='held'; p.appendChild(s); }
  s.textContent=' '+(I18N_E2E['held_'+w] || I18N_E2E.held_ram).replace('{nick}', to);
}
function setHeld(h){
  held=h||{};
  Array.prototype.forEach.call(log.querySelectorAll('p[data-mid]'), function(p){ heldMark(p, p.dataset.mid, viewingDM); });
}
function render(m){
  if(m.kind==='dm'){
    // "[DM] <author>: text", always naming who wrote it -- the thread
    // reads as a conversation (rrc.dm_line builds the same line).
    var mine=(m.nick===nick);
    var p=labelled(line(when(m)+'[DM] <span class="nick">&lt;'+esc(m.nick)+'&gt;</span>: '+(mine ? esc(m.body) : acts(esc(m.body))),'dm'+(mine?' self':'')), '[DM]');
    if(m.voice||m.local) addPlay(p, m);
    if(m.id){ p.dataset.mid=m.id; heldMark(p, m.id, m.to||viewingDM); }
    return;
  }
  if(m.arrival && I18N_SYNC[m.arrival[0]]){
    line(esc(m.body.charAt(0)==='\\u23f3' ? '\\u23f3 ' : '\\ud83e\\udeb5 ')+esc(I18N_SYNC[m.arrival[0]].replace('{name}', m.arrival[1])),'system');
    return;
  }
  if(m.kind==='system'){ labelled(line(esc(m.body),'system'), m.body.charAt(0)); return; }
  if(m.kind==='note'){ line(esc(m.body),'err'); return; }
  if(m.kind==='action'){ line(when(m)+'* <span class="nick">'+esc(m.nick)+'</span> '+esc(m.body),'action'); return; }
  var self=(m.nick===nick)?' self':'';
  line(when(m)+'&lt;<span class="nick">'+esc(m.nick)+'</span>&gt; '+esc(m.body), 'msg'+self);
}

function setRooms(list, here, users){
  knownUsers=(users||[]).concat(Object.keys(people).filter(function(n){ return (users||[]).indexOf(n)<0; }));
  var box=document.getElementById('rooms');
  box.innerHTML='';
  list.forEach(function(r){
    var d=document.createElement('div');
    d.textContent='#'+r;
    if(!viewingDM && r===here) d.className='active';
    // Clicking a room the server already has you in -- true for EVERY
    // room click while viewing a DM, since opening one never actually
    // changes your room server-side -- used to still send /join
    // unconditionally. The server correctly replied "you're already in
    // #room" (join_already in rrc.py), which is true but confusing
    // right after leaving a DM, and because the log-clearing below only
    // ever triggered on an ACTUAL room change (never true here), that
    // reply landed straight on top of whatever the DM thread had left
    // in the log -- confirmed as the real, reported cause of DM
    // content appearing to persist into #main. Exiting DM view back to
    // the SAME room is purely a local display change now: clear the
    // log directly, restore lastId to what it was before the DM opened
    // (advanced silently by messages that arrived and were correctly
    // skipped from rendering while viewingDM was set, but never
    // actually shown -- restoring it re-fetches them on the next poll
    // instead of leaving them permanently missed), and re-poll, with no
    // /join sent to the server at all. A genuine room change (r is
    // NOT the one the server already has you in) still sends /join
    // exactly as before.
    d.onclick=function(){
      var wasViewingDM=!!viewingDM;
      viewingDM=null;
      e2eStatus();
      updateVoiceButton();
      if(r===room){
        if(wasViewingDM){
          log.innerHTML='';
          if(lastIdBeforeDM!==null){ lastId=lastIdBeforeDM; lastIdBeforeDM=null; }
          renderDMSidebar();
          poll();
        }
      } else {
        send('/join '+r);
      }
    };
    box.appendChild(d);
  });
  renderUserList(users||[]);
  var dmBox=document.createElement('div');
  dmBox.id='dm-section';
  box.appendChild(dmBox);
  renderDMSidebar();
}

function renderUserList(users){
  // "Select someone and DM them" -- clicking a name here calls the
  // SAME openDM() the "Direct Messages" section below already uses to
  // reopen an existing thread. That reuse is what makes the first
  // message to someone land in the same place as every message after
  // it: opening the thread FIRST (by clicking a name, here or there)
  // means viewingDM is already set by the time anything is typed, so
  // the plain-line-while-viewingDM path in send() handles it -- the
  // same path a second or third message already went through. The
  // separate fix in send() below covers the OTHER way to start a
  // thread (typing /msg directly without clicking anyone first), so
  // both roads into a conversation end up in the same place.
  var here=document.getElementById('user-section');
  if(here) here.remove();
  var box=document.getElementById('rooms');
  // Excludes both yourself AND anyone already in dmThreads -- confirmed
  // from a real screenshot that showing the same name in both "Message
  // someone" and "Direct Messages" at once reads as a duplicate, not
  // two different actions. Someone you already have a thread with is
  // reachable from that thread already; this list is specifically for
  // starting a NEW one.
  lastUsers=users||[];
  // Your room first, then the Stump's other rooms, then the other Stumps.
  // (Someone on another Stump, "nick@stump", is in no room of this one.)
  function rank(u){ return gate && !gate.in && gate.keepers.indexOf(u)>=0 ? 0 : !people[u] || u.indexOf('@')>=0 ? 2 : people[u][0]===room ? 0 : 1; }
  var others=knownUsers.filter(function(u){ return u!==nick && !dmThreads[u] && !stumps[u]; });
  others.sort(function(a,b){ return rank(a)-rank(b) || (a.toLowerCase()<b.toLowerCase() ? -1 : 1); });
  if(others.length===0) return;
  var sec=document.createElement('div');
  sec.id='user-section';
  var hdr=document.createElement('div');
  hdr.className='dm-header';
  hdr.textContent=I18N_MESSAGE_SOMEONE;
  sec.appendChild(hdr);
  others.forEach(function(u){
    var d=document.createElement('div');
    d.className='dm-entry'+(viewingDM===u?' active':'');
    d.textContent=u;
    stumpTag(d, u);
    if(rank(u) && people[u]){
      var w=document.createElement('span');
      w.className='where'; w.textContent=' #'+people[u][0];
      d.appendChild(w);
    }
    keeperTag(d, u);
    if(presence(u)==='away') moon(d);
    d.onclick=function(){ openDM(u); };
    sec.appendChild(d);
  });
  box.appendChild(sec);
}

function renderDMSidebar(){
  // Its own nested container, rebuilt independently of the room list
  // above -- setRooms() only runs once per poll (when d.rooms is
  // present), but an unread count needs to update the instant a DM
  // arrives or a thread is opened, without waiting for or duplicating
  // the room list rebuild.
  var dmBox=document.getElementById('dm-section');
  if(!dmBox) return;
  dmBox.innerHTML='';
  var senders=Object.keys(dmThreads).filter(function(s){ return !stumps[s]; });
  renderStumps();
  if(senders.length===0) return;
  var hdr=document.createElement('div');
  hdr.className='dm-header';
  hdr.textContent=I18N_DIRECT_MESSAGES;
  dmBox.appendChild(hdr);
  senders.sort().forEach(function(s){
    var unread=dmUnread[s]||0;
    var d=document.createElement('div');
    d.className='dm-entry'+(viewingDM===s?' active':'')+(unread>0?' unread':'');
    d.textContent=s+(unread>0?' ('+unread+')':'');
    stumpTag(d, s);
    keeperTag(d, s);
    if(presence(s)==='away') moon(d);
    if(presence(s)==='left') d.className+=' left';
    d.onclick=function(){ openDM(s); };
    dmBox.appendChild(d);
  });
}

// The Stump restarted under this page: its message ids start again from 1.
// The page went on asking for what came after its last one, and new messages
// stayed hidden until the ids had passed it (Rodrigo's bench, 26 Dec: three
// DMs of five). It starts over, and what it already shows is known by no id:
// a new message with the same one isn't it. True when that just happened
// (1.0.0-beta.155).
var bootId=null;
function newBoot(b){
  if(!b || b===bootId) return false;
  var first=bootId===null;
  bootId=b;
  if(first) return false;
  setHeld({});
  Array.prototype.forEach.call(log.querySelectorAll('p[data-mid]'), function(p){ delete p.dataset.mid; });
  Object.keys(dmThreads).forEach(function(t){ dmThreads[t].forEach(function(m){ m.id=0; }); });
  lastId=0; lastIdBeforeDM=viewingDM ? 0 : null; dmSeen={}; seenAt={}; seenN=0;
  return true;
}

function openDM(sender){
  // Only remember lastId the FIRST time DM view is entered (not on
  // every switch between two open threads) -- so #main round-trips
  // back to whatever lastId was before ANY DM was opened, not
  // whichever thread happened to be open most recently.
  if(!viewingDM){ lastIdBeforeDM=lastId; }
  viewingDM=sender;
  dmUnread[sender]=0;
  updateVoiceButton();
  log.innerHTML='';
  (dmThreads[sender]||[]).forEach(function(m){ render(m); });
  e2eStatus();
  renderDMSidebar();
}

function poll(){
  // Only one poll in flight at a time. send() kicks off a poll AND the
  // 2s interval keeps firing, so two requests could overlap -- and
  // because lastId is only updated once a response arrives, both would
  // ask for the same range and both would render the same messages.
  // That is what produced doubled lines in the room.
  // Queue rather than drop: a poll requested while one is in flight
  // (send() does exactly that) runs as soon as the current one lands,
  // so your own message still appears immediately instead of waiting
  // out the 2s interval.
  if(polling){ pollAgain=true; return; }
  polling=true;
  var asked=bootId;
  fetch('/rrc/poll?room='+encodeURIComponent(room)+'&since='+lastId+(document.hidden?'&hid=1':''))
   .then(function(r){return r.json();})
   .then(function(d){
     // The Stump restarted since: this answer was cut at the old id, asked again.
     if(newBoot(d.boot) || (asked && asked!==bootId)){ pollAgain=true; return; }
     if(d.room && d.room!==room){
       room=d.room; lastId=0;
       if(!viewingDM){ log.innerHTML=''; }
     }
     // Room messages and DMs are no longer merged into one stream --
     // they render into two different places now (the room log vs. a
     // per-sender thread), so the ordering between them stopped
     // mattering the moment they stopped sharing a display. Each is
     // still processed in its own arrival order, id-guarded exactly
     // as before against a re-delivered or overlapping response.
     var maxId=lastId;
     // In a tribe's lobby, first thing: whom to talk to (a phone cuts the topic above).
     if(d.gate && !d.gate.in && !viewingDM && !log.firstChild && d.topic) line(esc(d.topic),'system');
     (d.messages||[]).forEach(function(m){
       if(m.id>maxId) maxId=m.id;
       if(m.id<=lastId) return;
       stamp(m);
       if(!viewingDM) render(m);
     });
     if(d.renamed) followRenames(d.renamed);
     (d.dms||[]).forEach(function(m){
       if(m.id>maxId) maxId=m.id;
       // DMs are remembered by id, not by lastId alone: switching rooms
       // resets lastId to 0 to load the new room's history, and since
       // DMs share the same id sequence, the server rightly sends every
       // DM again -- each was being added to its thread (and counted as
       // unread) a second time. Reported and reproduced: DM received in
       // #lxmf, switch to #main, open the DM -> shown twice.
       if(m.id<=lastId || dmSeen[m.id]) return;
       dmSeen[m.id]=1;
       stamp(m);
       if(!m.nick && String(m.body).indexOf('e2e1:')===0){ e2eStranger(m, m.body); return; }
       var th=m.to||m.nick;        // (m.to: a DM you sent, kept for you: rrc.keep_sent)
       adoptThread(th);
       var box=dmThreads[th]=dmThreads[th]||[];
       box.push(m);
       if(String(m.body).indexOf('e2e1:')===0) e2eOpen(m);
       else if(m.to && m.voice) m.secure=!!m.s;       // (your own copy of a note)
       if(viewingDM===th){ render(m); }
       else if(!m.to){ dmUnread[th]=(dmUnread[th]||0)+1; }
     });
     lastId=maxId;
     if(strangers.length) e2eStrangers();
     setHeld(d.held);
     syncScreen(d.sync);
     arriving=d.arriving||[];
     gate=d.gate||null;
     if(d.stumps){ stumps={}; d.stumps.forEach(function(n){ stumps[n]=1; }); }
     if(d.hw) setHw(d.hw);
     if(d.node) nodeInfo=d.node;
     if(newRelease(d.rel) || newGate()) return;
     registered=!!d.registered;
     // Logged in elsewhere since (one session per profile, 1.0.0-beta.145):
     // this browser's copy of the identity goes, back to the portal.
     if(PROFILE && d.registered===false && !leaving){
       leaving=true;
       E2E.dropProfile().catch(function(){}).then(function(){ location.href='/rrc'; });
       return;
     }
     if(d.e2e===false && ME) e2eGive();       // the Stump restarted: its keys are gone
     if(d.people){ people={}; d.people.forEach(function(p){ people[p[0]]=[p[1], p[2]]; }); }
     lastUsers=d.users||lastUsers;
     knownUsers.forEach(function(n){ wasHere[n]=1; });
     if(viewingDM && e2eSt.dataset.kind!=='ok') e2eStatus();
     e2eDraw();
     if(d.rooms) setRooms(d.rooms, room, d.users); else renderDMSidebar();
     if(d.topic!==undefined) document.getElementById('topic').textContent=d.topic?('— '+d.topic):'';
     if(d.nick && d.nick!==nick){ nick=d.nick; e2eGive(); }     // (its announce says the name)
     keepName(d.nick);
     renderProfile();
     onPollOk();
   })
   .catch(function(){ onPollFail(); })
   .then(function(){
     polling=false;
     if(pollAgain){ pollAgain=false; poll(); }
   });
}

// The Stump was updated since this page was opened: the page is the old
// one, and may not speak as the new one does (Rodrigo's bench, 24 Dec: a
// page from before the update gave its key the old way, refused, and the
// other person saw "not secure"). Loaded again, once per release, when
// nothing is being typed, recorded or sent (1.0.0-beta.148).
function newRelease(rel){
  if(!rel || !REL || rel===REL || leaving || sending || inp.value || voiceRec ||
     !document.getElementById('pop').hidden) return false;
  try{
    if(sessionStorage.getItem('reloaded-for')===rel) return false;
    sessionStorage.setItem('reloaded-for', rel);
  }catch(e){ return false; }
  leaving=true; location.reload();
  return true;
}
// Let in, or put out, since this page was made: it's made again, with the
// links that are theirs now (a tribe's gate, 1.0.0-beta.172).
function newGate(){
  var inn=!gate || gate.in;
  if(inn===GATE_IN || leaving || (inn && (inp.value || voiceRec || sending))) return false;
  leaving=true; location.reload();
  return true;
}
var sending=false;
function setBusy(b){
  sending=b;
  inp.disabled=b;
  var go=document.getElementById('go');
  if(go) go.disabled=b;
  if(!b) inp.focus();
}

log.addEventListener('click', function(e){
  var b=e.target.closest('button.act');
  if(b) send(b.dataset.go);
});
function send(text){
  if(!text) return;
  // Holding Enter repeats the keydown event, which without this fires a
  // POST per repeat -- hundreds a second, flooding the AP and, now that
  // rrc_mesh forwards room traffic, feeding the radio as well. The
  // control is released in the settle handler below whatever the
  // outcome, so a failed request cannot leave the box permanently dead.
  if(sending) return;
  setBusy(true);
  // While a DM thread is open, a plain line (no leading /) is sent as
  // a reply to that thread rather than posted to whatever room the
  // server still has you in -- typing and hitting Enter should just
  // work, the way replying in any chat app does, without retyping
  // "/msg <name>" every single line. A command (still starting with
  // /) is left alone and goes to the server exactly as typed.
  var isDMReply=(viewingDM && text.charAt(0)!=='/');
  // Typing /msg (or its /m, /w aliases) directly is ALSO how a
  // conversation starts, not just clicking a name in the sidebar first
  // -- recognized here so that path lands in the same place too. Match
  // mirrors rrc.py's own parsing exactly (arg.split(" ", 1) there,
  // same nick-then-rest-of-line shape here) so what this recognizes as
  // a DM is exactly what the server will actually treat as one.
  var directMsgMatch=(!isDMReply) && text.match(/^\\/(?:msg|m|w)\\s+(\\S+)\\s+([\\s\\S]+)/i);
  var outgoing=isDMReply ? ('/msg '+viewingDM+' '+text) : text;
  // Sealed when this browser can and the Stump knows the recipient's key.
  var prep=Promise.resolve({out:outgoing, secure:false}), rest='', gone=false;
  if(ME && (isDMReply || directMsgMatch)){
    var to0=isDMReply ? viewingDM : directMsgMatch[1], txt0=isDMReply ? text : directMsgMatch[2].trim();
    outgoing='/msg '+to0+' '+txt0;                 // (/m and /w too: one form to add the copy to)
    prep=e2eKeyWait('nick='+encodeURIComponent(to0)).then(function(k){
      // Their key from the Stump; else the one remembered here (⏳): sealed
      // all the same, and the Stump keeps it until their browser is back.
      var pub=k ? k.pub : e2eRemembered(to0);
      if(!pub) return {out:outgoing, secure:false};
      var changed=k ? e2eChanged(k.nick, k.pub) : false, far=e2eFar(k, to0, pub);
      // On LoRa: one packet each. A longer text goes in pieces, one after
      // the other (Rodrigo, 26 Dec). The first says where you are: only its
      // reader sees it (E2E.seal, 1.0.0-beta.164).
      var at=far && k && k.at && atSaid[pub]!==k.at.sig ? k.at : null;
      if(far){
        var first=E2E.pieces(txt0, far-E2E.atSize(at))[0];
        if(first && first!==txt0){ rest=txt0.slice(txt0.indexOf(first)+first.length).trim(); txt0=first; }
      }
      // ... and sealed again, the same message: each time it's sent, another
      // packet (rrc.split_copy, 1.0.0-beta.162).
      var ts=Date.now()/1000, all=[];
      for(var q=0;q<(far ? 4 : 1);q++) all.push(E2E.seal(ME, E2E.unhex(pub), txt0, ts, at));
      return Promise.all(all).then(function(s){
        return {out:'/msg '+to0+' '+s[0], more:s.slice(1), at:at && [pub, at.sig], secure:true, changed:changed ? k.nick : null};
      });
    }).catch(function(){ return {out:outgoing, secure:false}; }).then(function(p){
      // Your own copy, sealed to you: the Stump keeps it with your DMs.
      return E2E.seal(ME, ME.pub, txt0).then(function(c){ p.out+='\\n'+[c].concat(p.more||[]).join('\\n'); return p; }, function(){ return p; });
    });
  }
  var sealedAs=null;
  prep.then(function(p){
    sealedAs=p;
    // Sealed, the same one twice is one DM: asked again when no answer comes.
    return fetchRetry('/rrc/send',{method:'POST',body:p.out,again:p.secure});
  })
   .then(function(r){return r.json();})
   .then(function(d){
     newBoot(d.boot);
     // A successful /msg is answered with your own DM line, "[DM] <you>:
     // text", the same in every language (rrc.dm_line); anything else is
     // a failure to show as is ("⊖ name", usage...). Before, the reply to a line typed in
     // a thread was ignored outright, so a DM to someone who had left
     // looked sent; and a /msg drew your copy AND printed the reply.
     // The server only stores a DM for its RECIPIENT, so your own half
     // of a thread is drawn here, on success.
     var mineTag='[DM] <'+nick+'>: ';
     var sent=(d.replies||[]).some(function(t){ return t.indexOf(mineTag)===0; });
     if(isDMReply || directMsgMatch){
       var target=isDMReply ? viewingDM : directMsgMatch[1];
       var msgBody=rest ? txt0 : (isDMReply ? text : directMsgMatch[2].trim());
       gone=sent;
       if(sent && sealedAs && sealedAs.at) atSaid[sealedAs.at[0]]=sealedAs.at[1];
       // The server matches the name case-insensitively; resolving it
       // against the names this page knows keeps "/msg BOB" and Bob's
       // replies in one thread.
       if(!isDMReply){
         for(var k=0;k<knownUsers.length;k++){
           if(knownUsers[k].toLowerCase()===target.replace(/^~/,'').toLowerCase()){ target=knownUsers[k]; break; }
         }
       }
       if(sent){
         if(!isDMReply) openDM(target);
         var box=dmThreads[target]=dmThreads[target]||[];
         // Its copy may have come already with a poll; else that one is this one.
         if(d.sent_id && d.held) held[d.sent_id]=d.held;
         if(!(d.sent_id && dmSeen[d.sent_id])){
           if(d.sent_id) dmSeen[d.sent_id]=1;
           var mine={id:d.sent_id||0, nick:nick, body:msgBody, kind:'dm', at:Date.now(), secure:!!(sealedAs && sealedAs.secure)};
           box.push(mine);
           render(mine);
         } else setHeld(held);
         if(sealedAs && sealedAs.changed) e2eNote(target, I18N_E2E.changed.replace('{nick}', sealedAs.changed));
         (d.replies||[]).forEach(function(t){ if(t.indexOf(mineTag)!==0 && !(d.sent_id && d.held)) labelled(line(esc(t),'local'), t.charAt(0)); });
         e2eStatus();
       } else {
         (d.replies||[]).forEach(function(t){
           if(t==='__CLEAR__'){ log.innerHTML=''; return; }
           labelled(line(esc(t),'local'), t.charAt(0));
         });
       }
     } else {
       (d.replies||[]).forEach(function(t){
         if(t==='__CLEAR__'){ log.innerHTML=''; return; }
         labelled(line(esc(t),t.charAt(0)==='\u26a0'?'err':'local'), t.charAt(0));
       });
     }
     if(d.room && d.room!==room){
       room=d.room; lastId=0;
       if(!viewingDM){ log.innerHTML=''; labelled(line('\u2192 #'+esc(room),'local'), '\u2192'); }
     }
     poll();
   })
   .catch(function(){
     line(esc(I18N_NOT_SENT),'err');
     if(!inp.value) inp.value=text;                    // (its words come back: 1.0.0-beta.162)
     rest='';
   })
   .then(function(){
     setBusy(false);
     if(rest && gone) send('/msg '+to0+' '+rest);
     else if(rest && !inp.value) inp.value=rest;        // (the first piece didn't leave: nor this one)
   });
}

inp.addEventListener('keydown',function(e){
  if(e.key==='Enter'){ var v=inp.value; inp.value=''; send(v); }
});
document.getElementById('go').onclick=function(){ var v=inp.value; inp.value=''; send(v); };

// Recursive timeout rather than a fixed setInterval.
//
// A fixed interval means that when the node reboots, every connected
// browser fails at once and then retries in lockstep forever after --
// all of them hitting the AP on the same tick, exactly when it is least
// able to cope. Backing off on failure spreads that out.
//
// The jitter matters as much as the backoff: without it, clients that
// failed together stay synchronised and simply collide on a slower
// beat. A random spread breaks that lockstep.
var POLL_BASE=2000, POLL_MAX=30000, pollDelay=POLL_BASE;

function onPollOk(){ pollDelay=POLL_BASE; }
function onPollFail(){
  pollDelay=Math.min(pollDelay*2, POLL_MAX);
}
function schedulePoll(){
  var jitter=Math.floor(Math.random()*(pollDelay*0.3));
  setTimeout(pollLoop, pollDelay+jitter);
}
function pollLoop(){ poll(); schedulePoll(); }

// Back on the screen: said at once, with what came meanwhile (1.0.0-beta.152).
document.addEventListener('visibilitychange', function(){ if(!document.hidden) poll(); });

// The page closes: the Stump is told, and lets them go half a minute later
// (rrc.goodbye; 1.0.0-beta.151). Not when it's to open another of the
// Stump's pages, or the chat again.
var staying=0;
document.addEventListener('click', function(e){
  var a=e.target.closest ? e.target.closest('a[href]') : null;
  if(a && a.host===location.host && a.target!=='_blank') staying=Date.now();
}, true);
addEventListener('pagehide', function(){
  if(leaving || Date.now()-staying<5000 || !navigator.sendBeacon) return;
  navigator.sendBeacon('/rrc/bye');
});

schedulePoll();
loadScript('/e2e.js').then(e2eStart, function(){});
poll();
inp.focus();
"""


_attr = webtext.esc


def _js(value):
    """Serialises a Python value for embedding inside a <script> block.

    json.dumps alone is NOT enough here. It produces correct JavaScript,
    but a string containing '</script>' terminates the <script> ELEMENT
    during HTML parsing -- which happens before any JavaScript is
    evaluated, so JS-level quoting never gets a say. Escaping the slash
    ('<\\/') is valid inside a JS string and stops the tag closing early.

    Reachable today only if clean_nick's allowlist ever admits '<' or
    '/', which it doesn't -- but this function shouldn't depend on a
    rule enforced in a different module to stay safe."""
    return json.dumps(value).replace("</", "<\\/")


# Small nav glyphs for the header. Inline SVG, like the tiles on the
# BarKeep page -- anyone on the Stump's own AP has no route to a CDN.
_NAV_HOME = (
    "<svg viewBox='0 0 24 24' width='20' height='20' fill='none' "
    "stroke='currentColor' stroke-width='1.8' stroke-linecap='round' "
    "stroke-linejoin='round'><path d='M3 10.5 12 3l9 7.5'/>"
    "<path d='M5.5 9.5V20h13V9.5'/></svg>"
)
_NAV_TOOLS = (
    "<svg viewBox='0 0 24 24' width='20' height='20' fill='none' "
    "stroke='currentColor' stroke-width='1.8' stroke-linecap='round' "
    "stroke-linejoin='round'><path d='M14.5 6.5a3.5 3.5 0 0 0 4.6 4.6l-7.2 7.2"
    "a2.3 2.3 0 0 1-3.2-3.2z'/><path d='M14.5 6.5 17 4l3 3-2.5 2.5'/></svg>"
)
_NAV_FILES = (
    "<svg viewBox='0 0 24 24' width='20' height='20' fill='none' "
    "stroke='currentColor' stroke-width='1.8' stroke-linecap='round' "
    "stroke-linejoin='round'><path d='M4 6.5A1.5 1.5 0 0 1 5.5 5h4L11 7h7.5"
    "A1.5 1.5 0 0 1 20 8.5v9A1.5 1.5 0 0 1 18.5 19h-13A1.5 1.5 0 0 1 4 17.5z'/>"
    "</svg>"
)
_NAV_BOARD = (
    "<svg viewBox='0 0 24 24' width='20' height='20' fill='none' "
    "stroke='currentColor' stroke-width='1.8' stroke-linecap='round' "
    "stroke-linejoin='round'><rect x='3' y='4' width='18' height='15' rx='1.5'/>"
    "<path d='M3 8h18M12 19v2M8 21h8'/></svg>"
)
_NAV_ABOUT = (
    "<svg viewBox='0 0 24 24' width='20' height='20' fill='none' "
    "stroke='currentColor' stroke-width='1.8' stroke-linecap='round' "
    "stroke-linejoin='round'><circle cx='12' cy='12' r='9'/>"
    "<path d='M12 11v5.5'/><circle cx='12' cy='7.7' r='.15' fill='currentColor' "
    "stroke-width='1.4'/></svg>"
)

# The way OUT of the chat.
#
# A kiosk browser has no back button, no address bar and no tabs, so a
# page with no outbound link is a dead end -- the unit has to be
# physically restarted to leave. These are the escape hatches, and they
# sit in the header where they stay reachable no matter how far the
# conversation has scrolled.
#
# Sized for a finger, not a mouse: 44px is the smallest reliable touch
# target, and this runs on a wall-mounted resistive panel.
def _nav_links(lang):
    """Was a module-level constant with hardcoded English labels, built
    once at import time -- converted to a function for the same reason
    barkeep.py's nav tiles were: labels now depend on who's asking, so
    this has to render fresh per request rather than once at boot."""
    # Only features this node offers (features.py); home and tools always.
    # The same order as every other page's row (barkeep.NAV_ORDER: chat,
    # billboard, files, tools, about, home), minus chat itself.
    import layout
    by_key = {
        "board": ("billboard", "/billboard", "Billboard", _NAV_BOARD, "nav_board"),
        "files": ("files", "/files", "Files", _NAV_FILES, "nav_files"),
        "tools": (None, "/tools", "Tools", _NAV_TOOLS, "nav_tools"),
        "about": ("about", "/about", "About", _NAV_ABOUT, "nav_about"),
        "home": (None, "/", "Home", _NAV_HOME, "nav_home"),
    }
    # In the admin's order (layout.py), like every other page's row.
    items = [by_key[k] for k in layout.nav() if k in by_key]
    return (
        "<nav class='nav'>"
        + "".join(
            # Icons only, like every other navigation row; the name stays
            # as a tooltip and for screen readers.
            "<a href='" + href + "' title='" + _attr(i18n.t(key, lang)) + "' aria-label='" + _attr(i18n.t(key, lang)) + "'>" + icon
            + "</a>"
            for feat, href, title, icon, key in items
            if (feat is None or features.enabled(feat)) and frontier.here("tools" if href == "/tools" else feat)
        )
        + "</nav>"
    )


_esc = webtext.esc


def render_page(room, nick, lang=None, rec_url=None, insecure=False, profile="", inside=True):
    """The whole client, one self-contained page.

    room/nick go through json.dumps, not hand-written quotes: clean_nick
    deliberately allows backslash (an IRC-traditional nick character),
    and a nick ending in one would escape the closing quote of the JS
    string literal and break the entire client script. That failure is
    unrecoverable from the user's side -- the nick lives server-side, so
    the only tool for changing it back is the page that just broke.
    JSON string syntax is a guaranteed-valid subset of JS syntax with
    correct escaping already handled.
    """
    if lang is None:
        lang = i18n.DEFAULT_LANG
    script = (SYNC_SCRIPT + SCRIPT
              .replace("I18N_SYNC_INIT", _js(_sync_words(lang)))
              .replace("REC_URL_INIT", _js(rec_url or ""))
              .replace("I18N_E2E_INIT", _js({k: i18n.t("e2e_" + k, lang)
                                             for k in ("opening", "here", "notmine", "bad", "changed", "code",
                                                       "secure", "insecure", "waiting", "asking", "gone", "other",
                                                       "held_ram", "held_sd", "held_away", "held_lora", "stranger", "away", "left")}))
              .replace("PROFILE_INIT", _js(profile or ""))
              .replace("REL_INIT", _js((rrc.NODE_INFO or {}).get("release") or ""))
              .replace("ROOM_INIT", _js(room))
              .replace("NICK_INIT", _js(nick))
              .replace("I18N_MESSAGE_SOMEONE", _js(i18n.t("rrc_message_someone", lang)))
              .replace("I18N_DIRECT_MESSAGES", _js(i18n.t("rrc_direct_messages", lang)))
              .replace("GATE_INIT", "true" if inside else "false")
              .replace("I18N_GATE", _js({k: i18n.t("gate_" + k, lang) for k in ("keeper", "page")}))
              .replace("I18N_STUMPS", _js(i18n.t("rrc_stumps", lang)))
              .replace("I18N_PROFILE", _js({k: i18n.t("rrc_profile_" + k, lang)
                                            for k in ("you", "nick", "set", "stump", "radio", "reg", "mine", "own")}))
              .replace("I18N_HW", _js({k: i18n.t("rrc_hw_" + k, lang)
                                       for k in ("none", "online", "connecting", "error")}))
              .replace("I18N_RADIO", _js(dict(
                  {k: i18n.t(v, lang) for k, v in (("tap", "rrc_radio_tap"), ("owner", "rrc_radio_owner_only"),
                                                   ("presets", "rrc_radio_presets"), ("intro", "rrc_radio_same"),
                                                   ("freq", "radio_freq"), ("bw", "radio_bw"), ("sf", "radio_sf"),
                                                   ("cr", "radio_cr"), ("txp", "radio_txp"), ("apply", "admin_radio_save"))},
                  bandwidths=list(radio.BANDWIDTHS), sf_range=[radio.SF_MIN, radio.SF_MAX],
                  cr_range=[radio.CR_MIN, radio.CR_MAX], txp_range=[radio.TXP_MIN, radio.TXP_MAX])))
              .replace("I18N_NOT_SENT", _js(i18n.t("rrc_not_sent", lang)))
              .replace("I18N_VOICE", _js({"record": i18n.t("voice_record", lang),
                  "unreadable": i18n.t("voice_unreadable", lang), "recording": i18n.t("voice_recording", lang),
                  "unplayable": i18n.t("voice_unplayable", lang), "length": i18n.t("voice_length", lang)}))
              .replace("I18N_SYMBOLS", _js({
                  "\u2713": i18n.t("sym_join", lang), "\u2717": i18n.t("sym_leave", lang),
                  "\u270e": i18n.t("sym_change", lang), "\u2192": i18n.t("sym_to", lang),
                  "\u2296": i18n.t("sym_unknown", lang), "[DM]": i18n.t("sym_dm", lang),
                  "\u29d7": i18n.t("sym_rate", lang),
                  "=": i18n.t("sym_already", lang), "?": i18n.t("sym_unknown_cmd", lang),
                  "\u2298": i18n.t("sym_refused", lang)})))
    return (
        "<!DOCTYPE html>" + theme.html_open() + "<head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        "<title>RRC — Stump</title><style>" + theme.CSS + STYLE + SYNC_STYLE + "</style>"
        "<script>" + theme.startup_script() + "</script></head><body>"
        "<header><b>RRC</b><span id='topic'></span>"
        + _nav_links(lang) + "</header>"
        + i18n.switcher_html(lang, "/rrc")
        + ("<p id='insecure' role='status'>\u26a0 " + i18n.t("rrc_not_secure", lang) + "</p>" if insecure else "") +
        "<main><div id='side'><div id='rooms'></div><div id='profile'><button id='me-btn' type='button' aria-haspopup='dialog'>"
        "<span id='hw' class='hw-dot none'></span><span id='me'>" + _esc(nick) + "</span></button>"
        "<div id='pop' role='dialog' hidden></div></div></div>"
        "<div id='grip' title='\u2194'></div><div id='chatcol'><div id='e2es' class='e2es' hidden></div><div id='log'></div>"
        "<footer>"
        "<input id='in' maxlength='" + str(rrc.MAX_MESSAGE_LEN) + "' "
        "autocomplete='off' autocapitalize='none' spellcheck='false' "
        "placeholder='" + i18n.t("rrc_input_placeholder", lang) + "'>"
        "<button id='go'>" + i18n.t("rrc_send", lang) + "</button>"
        "<button id='voice' style='display:none' title='" + _attr(i18n.t("voice_record", lang))
        + "' aria-label='" + _attr(i18n.t("voice_record", lang)) + "'>\u266a</button>"
        "<input id='voicefile' type='file' accept='audio/*' capture hidden>"
        "</footer></div></main>"

        "<script>" + script + "</script>"
        "</body></html>"
    )


REC_SCRIPT = r"""
var T=REC_TEXT, MAX_S=15, rec=null, chunks=[], timer=null, left=0, tick=null;
var q=location.search.match(/[?&]o=([^&]*)/), back=q ? decodeURIComponent(q[1]) : '';
var b=document.getElementById('rec'), say=document.getElementById('say');
function msg(t){ say.textContent=t; }
// Only the chat on this same Stump (its address or its name) gets the audio back.
var ok=!!(window.opener && REC_ORIGINS.indexOf(back)>=0);
if(!ok){ b.disabled=true; msg(T.no_opener); }
b.onclick=function(){
  if(rec){ rec.stop(); return; }
  navigator.mediaDevices.getUserMedia({audio:true}).then(function(stream){
    chunks=[]; rec=new MediaRecorder(stream);
    rec.ondataavailable=function(e){ if(e.data && e.data.size) chunks.push(e.data); };
    rec.onstop=function(){
      stream.getTracks().forEach(function(t){ t.stop(); });
      clearTimeout(timer); clearInterval(tick); rec=null;
      b.textContent='\u266a'; b.className=''; msg(T.sending);
      var blob=new Blob(chunks);
      (blob.arrayBuffer ? blob.arrayBuffer() : new Promise(function(res, rej){
        var r=new FileReader(); r.onload=function(){ res(r.result); }; r.onerror=rej; r.readAsArrayBuffer(blob);
      })).then(function(buf){
        window.opener.postMessage({stumpVoice:buf}, back, [buf]);
        window.close();
      });
    };
    rec.start(); b.textContent='\u25a0'; b.className='rec';
    left=MAX_S; msg(T.recording+' '+left+' s');
    tick=setInterval(function(){ left--; msg(T.recording+' '+left+' s'); }, 1000);
    timer=setTimeout(function(){ if(rec) rec.stop(); }, MAX_S*1000);
  }, function(){ msg(T.refused); });
};
"""


def render_recorder(lang=None, origins=()):
    """/rrc/rec: the voice recorder, opened by the chat over HTTPS. One
    button; the audio goes back to the chat window, which sends it."""
    if lang is None:
        lang = i18n.DEFAULT_LANG
    text = {"recording": i18n.t("voice_recording", lang), "sending": i18n.t("rec_sending", lang),
            "refused": i18n.t("rec_refused", lang), "no_opener": i18n.t("rec_no_opener", lang)}
    return (
        "<!DOCTYPE html>" + theme.html_open() + "<head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        "<title>" + _esc(i18n.t("voice_record", lang)) + " — Stump</title><style>" + theme.CSS +
        "body{display:flex;flex-direction:column;align-items:center;justify-content:center;"
        "min-height:90vh;text-align:center;gap:1em}"
        "#rec{font-size:3em;width:2.2em;height:2.2em;border-radius:50%}"
        "#rec.rec{background:var(--ember-bright,#e33);color:#fff}"
        "</style><script>" + theme.startup_script() + "</script></head><body>"
        "<p>" + _esc(i18n.t("rec_hint", lang)) + "</p>"
        "<button id='rec' aria-label='" + _attr(i18n.t("voice_record", lang)) + "'>\u266a</button>"
        "<p id='say'></p>"
        "<script>" + REC_SCRIPT.replace("REC_TEXT", _js(text)).replace("REC_ORIGINS", _js(list(origins))) + "</script>"
        "</body></html>"
    )


# ── The welcome portal (1.0.0-beta.144; Rodrigo, 22 Dec; the E4 design) ──
# Before the chat: continue as a guest (firefly-xxxx, a throwaway identity
# reused as long as this browser keeps the Stump's cookie), log in, or
# register -- an identity and a profile are saved together, at the start.
# The password never leaves the browser: it's turned into a login value
# (sent) and an unlock value (kept) that locks the identity the Stump
# keeps (web/e2e.js). On plain HTTP the browser's crypto is off: a guest
# only, with a link to the secure page when there is one.

PORTAL_SCRIPT = r"""
var T=PORTAL_TEXT, PW=PORTAL_PW;
function say(id, t){ var e=document.getElementById(id); if(e) e.textContent=t||''; }
function post(url, d){
  return fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d),credentials:'same-origin'})
    .then(function(r){ return r.json().catch(function(){ return {error:'?'}; }); });
}
function busy(f, on){ Array.prototype.forEach.call(f.querySelectorAll('button,input'), function(x){ x.disabled=on; }); }
// Not logged in here: a profile's identity kept from before goes.
// (A guest's own key too, 1.0.0-beta.165: the next one here isn't them.)
if(window.E2E && window.indexedDB){ try{ E2E.dropProfile().catch(function(){}); E2E.dropOwn().catch(function(){}); }catch(e){} }
var lf=document.getElementById('login'), rf=document.getElementById('register');
function ready(ok){
  if(!ok){ ['login','register'].forEach(function(id){ var f=document.getElementById(id); if(f) f.hidden=true; });
           say('psay', T.old_browser); return; }
  if(lf) lf.onsubmit=function(e){
    e.preventDefault(); var nick=lf.elements.nick.value.trim(), pw=lf.elements.pw.value, v;
    busy(lf,true); say('lsay', T.working);
    E2E.fromPassword(nick, pw).then(function(x){ v=x; return post('/portal/login',{nick:nick, login:v.login}); })
     .then(function(d){
       if(!d.ok) throw d.error||'?';
       if(d.lk) return E2E.unlock(d.lk, v.unlock).then(function(id){ if(!id) throw T.unlock_failed; return [d.nick,id]; });
       // No identity kept (the admin reset the password): a new one, locked.
       return E2E.newIdentity(true).then(function(nid){
         return E2E.lock(nid, v.unlock).then(function(lk){
           return post('/portal/identity',{lk:lk, pub:E2E.hex(nid.pub)});
         }).then(function(r){ if(!r.ok) throw '?'; return E2E.rawOf(nid); })
           .then(E2E.fromRaw).then(function(id){ return [d.nick,id]; });
       });
     })
     .then(function(r){ return E2E.keepProfile(r[0], r[1]); })
     .then(function(){ location.href='/rrc'; })
     .catch(function(err){ busy(lf,false); say('lsay', typeof err==='string'?err:'?'); });
  };
  if(window.KEY) KEY.portal(OWN_TEXT);
  if(rf) rf.onsubmit=function(e){
    e.preventDefault(); var nick=rf.elements.nick.value.trim(), pw=rf.elements.pw.value, v, raw, id;
    if(pw!==rf.elements.pw2.value){ say('rsay', T.mismatch); return; }
    if(pw.length<PW[0] || pw.length>PW[1]){ say('rsay', T.pw_rule); return; }
    busy(rf,true); say('rsay', T.working);
    // Its identity: your own key when you brought one, or one made now.
    Promise.all([E2E.fromPassword(nick, pw), (window.KEY && KEY.own) || E2E.newIdentity(true).then(E2E.rawOf)]).then(function(a){
      v=a[0]; raw=a[1]; return E2E.fromRaw(raw);
    }).then(function(held){ id=held; return E2E.lockRaw(raw, v.unlock); })
     .then(function(lk){ return post('/portal/register',{nick:nick, login:v.login, lk:lk, pub:E2E.hex(id.pub)}); })
     .then(function(d){
       if(!d.ok) throw d.error||'?';
       return E2E.keepProfile(d.nick, id);
     })
     .then(function(){ location.href='/rrc'; })
     .catch(function(err){ busy(rf,false); say('rsay', typeof err==='string'?err:'?'); });
  };
  [lf,rf].forEach(function(f){ if(f) busy(f,false); });       // (their buttons, off until now)
}
if(PORTAL_SECURE && window.E2E) E2E.supported().then(ready, function(){ ready(false); });
"""


def _sync_words(lang):
    w = {k: i18n.t("sync_" + k, lang) for k in ("title", "wait", "looking", "connected", "arriving")}
    w["joining"] = i18n.t("arrival_joining", lang)
    w["up"] = w["connected"]
    w["connected"] = i18n.t("arrival_connected", lang)
    return w


# The loading screen (arrivals.py, 1.0.0-beta.153): before the welcome page
# and the chat, and over an open chat when its Stump has just restarted.
SYNC_SCRIPT = """
function syncFill(el, list){
  function add(tag, text, cls){ var x=document.createElement(tag); x.textContent=text; if(cls) x.className=cls; box.appendChild(x); }
  var key=JSON.stringify(list);
  if(el.dataset.key===key) return;
  el.dataset.key=key; el.innerHTML='';
  var box=document.createElement('div'); el.appendChild(box);
  add('h1', I18N_SYNC.title); add('p', I18N_SYNC.wait);
  if(!list.length) add('p', I18N_SYNC.looking, 'sub');
  list.forEach(function(s){ add('p', (s[1] ? '\\ud83e\\udeb5 ' : '\\u23f3 ')+s[0]+' \\u00b7 '+(s[1] ? I18N_SYNC.up : I18N_SYNC.arriving), 'who'); });
}
"""
SYNC_STYLE = """
.sync{position:fixed; inset:0; z-index:50; display:flex; align-items:center; justify-content:center; text-align:center; padding:1.5rem; background:var(--bg); color:var(--text);}
.sync>div{max-width:30rem;}
.sync h1{color:var(--ember);}
.sync .who{margin:.3rem 0;}
"""


def render_sync(lang, rows):
    """The loading screen alone, before the welcome page or the chat: it asks
    how it goes, and loads the page again once the chat is open."""
    w = _sync_words(lang)
    script = ("var I18N_SYNC=" + _js(w) + ";" + SYNC_SCRIPT + """
var el=document.getElementById('sync');
syncFill(el, SYNC_ROWS);
(function ask(){
  setTimeout(function(){
    fetch('/rrc/sync.json').then(function(r){ return r.json(); })
      .then(function(d){ if(d.ready) location.reload(); else { syncFill(el, d.stumps); ask(); } })
      .catch(ask);
  }, 1500);
})();
""".replace("SYNC_ROWS", _js(rows)))
    return ("<!DOCTYPE html>" + theme.html_open() + "<head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            "<noscript><meta http-equiv='refresh' content='5'></noscript>"
            "<title>RRC — Stump</title><style>" + theme.CSS + SYNC_STYLE + "</style>"
            "<script>" + theme.startup_script() + "</script></head><body>"
            "<div id='sync' class='sync' role='status'><div><h1>" + _esc(w["title"]) + "</h1><p>" + _esc(w["wait"])
            + "</p></div></div><script>" + script + "</script></body></html>")


# A form with a password or a key in it is this page's script's to send, sealed
# or derived. Until the script is there, or if it never comes, the browser
# must not send it by itself (1.0.0-beta.172): no submit, and its button off.
HELD = " method='POST' onsubmit='return false'"


def render_portal(lang=None, secure=True, https_url=None):
    """The welcome portal, before the chat."""
    import profiles
    if lang is None:
        lang = i18n.DEFAULT_LANG
    T = lambda k, **kw: i18n.t(k, lang, **kw)
    guest = ("<form method='POST' action='/portal/guest' class='panel'>"
             "<p class='sub'>" + T("portal_guest_note") + "</p>"
             "<button type='submit' autofocus>" + T("portal_guest_go") + "</button></form>")
    if secure:
        nickin = ("<label>" + T("rrc_profile_nick") + "<br><input name='nick' required maxlength='"
                  + str(profiles.NICK_MAX) + "' autocomplete='username' autocapitalize='none' spellcheck='false'></label>")
        more = ("<form id='login'" + HELD + " class='panel setup' autocomplete='on'><h2 class='sub'>" + T("profile_login") + "</h2>"
                + nickin + "<label>" + T("profile_password")
                + "<br><input type='password' name='pw' required autocomplete='current-password'></label>"
                "<p class='sub' id='lsay' role='status'></p>"
                "<button type='submit' disabled>" + T("profile_login_go") + "</button></form>"
                # Your own key (web/key.js shows it once it runs): kept out of
                # password managers and spell checkers, so a masked textarea.
                "<details id='own' class='panel' hidden><summary>" + T("own_title") + "</summary>"
                "<form id='ownf'" + HELD + " class='setup' autocomplete='off'><p class='sub'>" + T("own_note") + "</p>"
                "<button type='button' id='scan' hidden>" + T("own_scan") + "</button>"
                "<p class='sub' id='noscan' hidden><small>" + T("own_no_scan") + "</small></p>"
                "<video id='cam' playsinline muted hidden></video>"
                "<label>" + T("own_file") + "<br><input type='file' name='file'></label>"
                "<label>" + T("own_paste") + "<br><textarea name='key' rows='3' autocomplete='off' autocapitalize='none' "
                "autocorrect='off' spellcheck='false'></textarea></label>"
                "<p class='sub' id='osay' role='status'></p>"
                "<div id='ownok' class='setup' hidden><label>" + T("own_nick") + "<br><input name='nick' maxlength='"
                + str(profiles.NICK_MAX) + "' autocomplete='off' autocapitalize='none' spellcheck='false'></label>"
                "<button type='submit'>" + T("own_go") + "</button></div></form></details>"
                "<form id='register'" + HELD + " class='panel setup' autocomplete='off'><h2 class='sub'>" + T("portal_register") + "</h2>"
                "<p class='sub'>" + T("portal_register_note") + "</p>"
                + nickin + "<label>" + T("profile_password") + " " + T("profile_pw_rule", n=profiles.PW_MIN)
                + "<br><input type='password' name='pw' required minlength='" + str(profiles.PW_MIN)
                + "' maxlength='" + str(profiles.PW_MAX) + "' autocomplete='new-password'></label>"
                "<label>" + T("profile_again") + "<br><input type='password' name='pw2' required autocomplete='new-password'></label>"
                "<p class='sub'><small>" + T("profile_no_email") + "</small></p>"
                "<p class='sub' id='rkey' role='status'></p>"
                "<p class='sub' id='rsay' role='status'></p>"
                "<button type='submit' disabled>" + T("profile_create_go") + "</button></form>"
                "<p class='sub' id='psay' role='status'></p>")
    else:
        more = "<p class='sub'>" + T("portal_secure_only") + "</p>"
        if https_url:
            more += "<p><a href='" + _attr(https_url) + "'>" + T("portal_open_secure") + "</a></p>"
    script = (PORTAL_SCRIPT
              .replace("PORTAL_TEXT", _js({"working": T("portal_working"), "mismatch": T("profile_mismatch"),
                                           "pw_rule": T("profile_err_password", n=profiles.PW_MIN),
                                           "unlock_failed": T("portal_unlock_failed"),
                                           "old_browser": T("portal_old_browser")}))
              .replace("OWN_TEXT", _js({"scan": T("own_scan"), "scan_stop": T("own_scan_stop"), "scanning": T("own_scanning"),
                                        "no_camera": T("own_no_camera"), "not_key": T("own_not_key"),
                                        "ready": T("own_ready"), "reg": T("own_reg"), "working": T("portal_working")}))
              .replace("PORTAL_PW", _js([profiles.PW_MIN, profiles.PW_MAX]))
              .replace("PORTAL_SECURE", "true" if secure else "false"))
    return (
        "<!DOCTYPE html>" + theme.html_open() + "<head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        "<title>RRC — Stump</title><style>" + theme.CSS + PORTAL_STYLE + "</style>"
        "<script>" + theme.startup_script() + "</script></head><body class='portal'>"
        + i18n.switcher_html(lang, "/rrc") +
        "<main class='portal'><h1>" + T("portal_title") + "</h1>"
        "<p class='sub'>" + T("portal_intro") + "</p>"
        + guest + more +
        "</main>"
        + ("<script src='/e2e.js'></script><script src='/key.js'></script>" if secure else "")
        + "<script>" + script + "</script></body></html>")


PORTAL_STYLE = """
main.portal{max-width:30rem; margin:1.5rem auto; padding:0 1rem; display:flex; flex-direction:column; gap:1rem;}
main.portal h1{color:var(--ember);}
main.portal .sub,main.portal small{color:var(--muted);}
main.portal .panel{background:var(--panel); border:1px solid var(--border); border-radius:.6rem; padding:1rem; display:flex; flex-direction:column; gap:.6rem;}
main.portal label{display:flex; flex-direction:column; gap:.2rem;}
main.portal input{font:inherit; padding:.45rem; border-radius:.4rem; border:1px solid var(--border); background:var(--bg); color:var(--text);}
main.portal button{font:inherit; font-weight:bold; padding:.55rem .9rem; border-radius:.4rem; cursor:pointer; border:none; background:var(--ember); color:var(--bg);}
main.portal button:hover{background:var(--ember-bright);}
main.portal button:disabled{opacity:.6;}
main.portal input:focus,main.portal button:focus{outline:2px solid var(--ember); outline-offset:1px;}
main.portal [role=status]:empty{display:none;}
main.portal [hidden]{display:none !important;}
main.portal .setup{display:flex; flex-direction:column; gap:.6rem;}
main.portal summary{cursor:pointer; font-weight:bold;}
main.portal textarea{font:inherit; font-family:monospace; padding:.45rem; border-radius:.4rem; border:1px solid var(--border); background:var(--bg); color:var(--text); -webkit-text-security:disc;}
main.portal video{width:100%; border-radius:.4rem;}
main.portal [role=status]{overflow-wrap:anywhere;}
"""


PW_CHANGE_SCRIPT = r"""
(function(){
var f=document.getElementById('pwchange'), T=PW_TEXT;
if(!f) return;
function say(t){ document.getElementById('pwsay').textContent=t||''; }
function post(url, d){
  return fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d),credentials:'same-origin'})
    .then(function(r){ return r.json().catch(function(){ return {error:'?'}; }); });
}
// Logged in somewhere else since (one session per profile): back to the
// portal, as the chat does (1.0.0-beta.147).
setInterval(function(){
  if(document.hidden) return;
  fetch('/portal/mine',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}',credentials:'same-origin'})
    .then(function(r){
      if(r.status!==403) return;
      var go=function(){ location.href='/rrc'; };
      if(window.E2E) E2E.dropProfile().then(go, go); else go();
    }).catch(function(){});
}, 5000);
f.onsubmit=function(e){
  e.preventDefault();
  var nick=f.dataset.nick, old=f.elements.old.value, pw=f.elements.pw.value, ov, nv;
  if(pw!==f.elements.pw2.value){ say(T.mismatch); return; }
  if(!window.E2E || !window.isSecureContext){ say(T.secure_only); return; }
  say(T.working);
  // The identity, unlocked with the old password, locked again with the new.
  Promise.all([E2E.fromPassword(nick, old), E2E.fromPassword(nick, pw)]).then(function(a){
    ov=a[0]; nv=a[1];
    return post('/portal/mine',{});
  }).then(function(d){
    if(!d.ok) throw d.error||'?';
    return E2E.relock(d.lk, ov.unlock, nv.unlock);
  }).then(function(lk){
    if(!lk) throw T.unlock_failed;
    return post('/portal/password',{old:ov.login, login:nv.login, lk:lk});
  }).then(function(d){ if(!d.ok) throw d.error||'?'; say(d.text); f.reset(); })
    .catch(function(err){ say(typeof err==='string'?err:'?'); });
};
})();
"""


# Leaving with your key (1.0.0-beta.165; Rodrigo, 30 Dec): a profile's, after
# its password. What it does is in web/key.js, in flash, not here in memory.
KEY_SIZES = ("letter", "a4", "r80", "r58", "l4x6", "l2x1")


def take_key(lang, nick):
    T = lambda k, **kw: i18n.t(k, lang, **kw)
    btn = lambda i, k: "<button type='button' id='" + i + "'>" + T(k) + "</button>"
    return (
        "<style>#take [hidden]{display:none !important} #kqr svg{width:min(100%,18rem);display:block;margin:.6rem auto}"
        "#keytools{display:flex;flex-direction:column;gap:.6rem} #take .danger{border-left:3px solid var(--ember);padding-left:.6rem}"
        "#keysheet{display:none}</style>"
        "<details class='inner' id='take'><summary>" + T("take_title") + "</summary>"
        "<p>" + T("take_note") + "</p><p class='danger'><b>" + T("take_warn") + "</b></p>"
        "<form id='takef'" + HELD + " class='post-form setup'><label>" + T("take_password")
        + "<br><input type='password' name='pw' required autocomplete='current-password'></label>"
        "<button type='submit'>" + T("take_open") + "</button></form>"
        "<div id='keytools' hidden><label>" + T("take_size") + "<br><select id='ksize'>"
        + "".join("<option value='" + s + "'>" + T("take_size_" + s) + "</option>" for s in KEY_SIZES)
        + "</select></label>" + btn("kprint", "take_print")
        + "<p class='sub'><small>" + T("take_fades") + "</small></p>"
        + btn("kfile", "take_file") + btn("kcopy", "take_copy") + btn("kshow", "take_show") + "<div id='kqr' hidden></div></div>"
        "<p class='sub' id='tsay' role='status'></p>"
        "<p><button type='button' id='outgo' hidden>" + T("profile_logout") + "</button></p></details>"
        "<script src='/key.js'></script><script>if(window.KEY && window.E2E && window.isSecureContext) KEY.leave("
        + _js({"working": T("portal_working"), "unlock_failed": T("portal_unlock_failed"), "show": T("take_show"),
               "hide": T("take_hide"), "saved": T("take_saved"), "copied": T("take_copied"),
               "paper_id": T("paper_id"), "paper_address": T("paper_address"), "paper_cut": T("paper_cut"),
               "paper_give": T("paper_give"), "paper_give_short": T("paper_give_short"), "paper_warn": T("take_warn"), "paper_back": T("paper_back"),
               "paper_text": T("paper_text"), "paper_short": T("paper_short")})
        + "," + _js(nick) + "); else document.getElementById('take').remove();</script>")


def pw_change_script(lang=None):
    import profiles
    if lang is None:
        lang = i18n.DEFAULT_LANG
    T = lambda k, **kw: i18n.t(k, lang, **kw)
    return PW_CHANGE_SCRIPT.replace("PW_TEXT", _js({
        "mismatch": T("profile_mismatch"), "working": T("portal_working"),
        "secure_only": T("portal_secure_only"), "unlock_failed": T("portal_unlock_failed")}))
