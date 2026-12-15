// The one inline script of every page. Kept as a raw string so Astro does not touch the backslashes.
// 1. Closes an open ⓘ tip, or the phone's open setting (Settings.astro), on a click or tap outside it, or on Esc (without JS, click it again).
// 2. Search (components/Search.astro): if the box is on the page, shows it and hides the A-Z link. On a list page
//    (form data-list) scripts/list.ts filters the list with it. Elsewhere it fetches /data/search.txt (lib/search.ts) on
//    the first keystroke; up to 8 results with type and set (their number is announced; the arrow keys move through them, Esc closes them); Enter opens the product when exactly one matches, else the list /products/?q=.
export const pageJs = String.raw`(()=>{const close=(t)=>{for(const d of document.querySelectorAll('details.info[open],.setbtn[open]'))if(!t||!(d.className=='setbtn'?d.parentNode:d).contains(t))d.open=false};
document.addEventListener('click',(e)=>close(e.target));
document.addEventListener('keydown',(e)=>{if(e.key==='Escape')close(null)});
const q=document.getElementById('sq'),u=document.getElementById('sr');if(q){let d,m=[];q.hidden=0;document.getElementById('az').hidden=1;if(q.form.dataset.list)return;
q.addEventListener('input',async()=>{d=d||fetch('/data/search.txt').then(r=>r.text()).then(t=>{const L=t.trim().split('\n').map(l=>l.split('\t')),T=L.shift();return L.map(x=>[x[0],x[1],x[2]?T[x[3]]+' · '+x[2]:'Set'])});
const w=q.value.toLowerCase().split(' ').filter(Boolean);m=w[0]?(await d).filter(x=>w.every(k=>(x[1]+' '+x[2]).toLowerCase().includes(k))):[];
u.replaceChildren(...m.slice(0,8).map(x=>{const l=document.createElement('li'),a=document.createElement('a'),s=document.createElement('small');a.href=x[0];a.textContent=x[1];s.textContent=x[2];a.append(s);l.append(a);return l}));if(w[0]&&!m[0]){const l=document.createElement('li');l.textContent='No matching sets or products';u.replaceChildren(l)}u.hidden=!w[0];document.getElementById('sr-n').textContent=w[0]&&m[0]?Math.min(8,m.length)+' of '+m.length+' results':w[0]?'No results':''});
q.form.addEventListener('keydown',(e)=>{if(u.hidden)return;if(e.key==='Escape'){u.hidden=1;q.focus()}const a=[q,...u.querySelectorAll('a')],n=a[a.indexOf(document.activeElement)+({ArrowDown:1,ArrowUp:-1}[e.key]||NaN)];if(n){e.preventDefault();n.focus()}});
q.form.addEventListener('submit',(e)=>{const p=m.filter(x=>x[0].startsWith('/p/'));if(p.length==1){e.preventDefault();location=p[0][0]}})}})();`;
