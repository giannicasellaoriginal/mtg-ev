// The one inline script of every page (budget 1 KB, check.mjs). Kept as a raw string so Astro does not touch the backslashes.
// 1. Closes an open ⓘ tip on a click or tap outside it, or on Esc (without JS, click the ⓘ again).
// 2. Search (components/Search.astro): if the box is on the page, shows it, hides the A-Z link, and fetches
//    /data/search.txt on the first keystroke; up to 8 results; Enter opens the product when exactly one product matches, else the list /products/?q=.
export const pageJs = String.raw`(()=>{const close=(t)=>{for(const d of document.querySelectorAll('details.info[open]'))if(!t||!d.contains(t))d.open=false};
document.addEventListener('click',(e)=>close(e.target));
document.addEventListener('keydown',(e)=>{if(e.key==='Escape')close(null)});
const q=document.getElementById('sq'),u=document.getElementById('sr');if(q){let d,m=[];q.hidden=0;document.getElementById('az').hidden=1;
q.addEventListener('input',async()=>{d=d||fetch('/data/search.txt').then(r=>r.text()).then(t=>t.trim().split('\n').map(l=>l.split('\t')));
const w=q.value.toLowerCase().split(' ').filter(Boolean);m=w[0]?(await d).filter(x=>w.every(k=>x[1].toLowerCase().includes(k))):[];
u.replaceChildren(...m.slice(0,8).map(x=>{const l=document.createElement('li'),a=document.createElement('a');a.href=x[0];a.textContent=x[1];l.append(a);return l}));if(w[0]&&!m[0]){const l=document.createElement('li');l.textContent='No matching sets or products';u.replaceChildren(l)}u.hidden=!w[0]});
q.form.addEventListener('submit',(e)=>{const p=m.filter(x=>x[0].startsWith('/p/'));if(p.length==1){e.preventDefault();location=p[0][0]}})}})();`;
