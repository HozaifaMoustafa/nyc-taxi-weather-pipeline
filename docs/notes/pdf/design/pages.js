let seed=7;const R=()=>(seed=(seed*16807)%2147483647)/2147483647;
document.querySelectorAll('.p').forEach((p,i)=>{if(i)p.insertAdjacentHTML('beforeend',`<div class="ft"><img src="../design/mark-small-${p.classList.contains('n')?'night':'light'}.svg" alt=""><span>Hozaifa Moustafa</span><span>${i+1}</span></div>`);
 if(p.dataset.sky){let s='';for(let k=0;k<70;k++){const y=R()*1900;s+=`<circle cx="${(R()*1200).toFixed()}" cy="${y.toFixed()}" r="${(1+R()*2.2).toFixed(1)}" fill="${R()>.85?'#f4efe2':'#5c5f8f'}" opacity="${(.45+R()*.5).toFixed(2)}"/>`}
 s+='<path d="M0 1990C260 1930 480 1995 700 1965S1030 1925 1200 1960V2130H0Z" fill="#1a1e3d"/><path d="M0 1990C260 1930 480 1995 700 1965S1030 1925 1200 1960" fill="none" stroke="#d9c7a0" stroke-opacity=".45" stroke-width="2"/>';
 p.insertAdjacentHTML('afterbegin',`<svg class="sky" viewBox="0 0 1200 2130" preserveAspectRatio="none">${s}</svg>`)}});
const BUILT=+document.querySelector('.path').dataset.built;
// 23 weeks along a rising path: built weeks lit and joined, the rest still scattered dust
const P=[...Array(23)].map((_,i)=>{const t=i/22;return[25+t*925,400-330*Math.pow(t,1.5)+Math.sin(i*1.9)*17]});
const L=P.slice(0,BUILT).map(a=>a.map(v=>v.toFixed(1)).join(' ')).join(' L');
document.querySelector('.path').innerHTML=`<path d="M${P.slice(BUILT-1).map(a=>a.map(v=>v.toFixed(1)).join(' ')).join(' L')}" fill="none" stroke="#5c5f8f" stroke-width="3" stroke-dasharray="2 12" stroke-linecap="round"/><path d="M${L}" fill="none" stroke="#4f86e0" stroke-width="7" stroke-linejoin="round"/>`+P.map((a,i)=>i<BUILT?`<circle cx="${a[0]}" cy="${a[1]}" r="13" fill="#f4efe2"/>`:`<circle cx="${a[0]}" cy="${a[1]}" r="7" fill="#5c5f8f"/>`).join('')+`<text x="12" y="505" font-family="Inter" font-size="38" font-weight="600" fill="#f4efe2">${BUILT==1?'Week 1':'Weeks 1–'+BUILT}, built</text><text x="968" y="505" text-anchor="end" font-family="Inter" font-size="38" fill="#a3a5c6">23 planned</text>`;
