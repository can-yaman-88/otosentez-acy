/* Robot kol ekrani. Durum sunucudadir (/api/durum); burasi yalnizca cizer ve dugmeleri iletir. */
'use strict';
const $=(s,k=document)=>k.querySelector(s),$$=(s,k=document)=>[...k.querySelectorAll(s)];
const tr=(v,n=1)=>Number(v).toFixed(n).replace('.',',').replace('-','−');
const say=s=>parseFloat(String(s).trim().replace(',','.').replace('−','-'));
const vir=v=>isFinite(v)?String(v).replace('.',',').replace('-','−'):'';
const kac=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'})[c]);
const foto=(y,g)=>`foto?y=${encodeURIComponent(y)}${g?'&g='+g:''}`;
const ANAHTAR=$('meta[name=anahtar]').content;
const D=$('#s-deneme'),B=$('#s-kalibrasyon');

/* ---- sunucuyla konuşma ---- */
let C=null,V=null,surum=-1,bekleyen=0;
async function al(yol){const r=await fetch('api/'+yol,{cache:'no-store'}),j=await r.json();if(!r.ok)throw Object.assign(Error(j.hata||'Olmadı.'),{sunucu:1});return j}
async function yap(ad,veri={}){bekleyen++;try{const r=await fetch('api/'+ad,{method:'POST',priority:'high',headers:{'Content-Type':'application/json','X-Anahtar':ANAHTAR},body:JSON.stringify(veri)}),j=await r.json();if(!r.ok)throw Object.assign(Error(j.hata||'Olmadı.'),{sunucu:1});return true}
 catch(e){hata(e.sunucu?e.message:'Ekran programına ulaşılamadı.');return false}finally{bekleyen--;await tazele()}}
let hataSaat;function hata(m){const h=$('#hata');h.textContent=m;h.hidden=false;clearTimeout(hataSaat);hataSaat=setTimeout(()=>h.hidden=true,6000)}

/* ---- üstten görünüş: robot mm <-> piksel ---- */
const boz=(x,y)=>{const[a,b,c]=C.kamera.k,[p,q]=C.kamera.p,r=x*x+y*y,m=1+a*r+b*r*r+c*r*r*r;return[x*m+2*p*x*y+q*(r+2*x*x),y*m+p*(r+2*y*y)+2*q*x*y]};
function iz(p){const k=C.kamera,d=[0,1,2].map(i=>p[i]-k.t[i]),c=[0,1,2].map(j=>k.R[0][j]*d[0]+k.R[1][j]*d[1]+k.R[2][j]*d[2]),[a,b]=boz(c[0]/c[2],c[1]/c[2]);return[k.fx*a+k.cx,k.fy*b+k.cy]}
function masada(u,v){const k=C.kamera,X=(u-k.cx)/k.fx,Y=(v-k.cy)/k.fy;let x=X,y=Y;for(let i=0;i<20;i++){const[a,b]=boz(x,y);x-=a-X;y-=b-Y}
 const d=[0,1,2].map(i=>k.R[i][0]*x+k.R[i][1]*y+k.R[i][2]),s=(C.masa-k.t[2])/d[2];return[k.t[0]+s*d[0],k.t[1]+s*d[1]]}
const cember=(x,y,z,r,n=96)=>'M'+Array.from({length:n},(_,i)=>{const a=i/n*2*Math.PI;return iz([x+r*Math.cos(a),y+r*Math.sin(a),z]).map(v=>v.toFixed(1)).join(' ')}).join('L')+'Z';
const cizgi=p=>'M'+p.map(q=>iz([q[0],q[1],C.masa]).map(v=>v.toFixed(1)).join(' ')).join('L');
const yazi=(x,y,m,a='start',b=44)=>`<text x="${x}" y="${y}" text-anchor="${a}" font-size="${b}" font-weight="700" fill="#fff" stroke="#0a0d14" stroke-width="9" paint-order="stroke" stroke-linejoin="round">${m}</text>`;
const nokta=p=>`<path d="${cizgi(p)}" fill="none" stroke="#fff" stroke-width="11" stroke-opacity=".5"/><path d="${cizgi(p)}" fill="none" stroke="#1d3fbf" stroke-width="6" stroke-dasharray="3 14" stroke-linecap="round"/>`;
const duz=p=>`<path d="${cizgi(p)}" fill="none" stroke="#fff" stroke-width="13" stroke-opacity=".6"/><path d="${cizgi(p)}" fill="none" stroke="#1d3fbf" stroke-width="8"/>`;
function yerSorunu(x,y){const r=Math.hypot(x,y);
 if(!isFinite(r))return'X ve Y yazın.';
 if(r>C.eris)return'Kol buraya yetişmiyor.';
 if(r<C.taban)return'Tabana çok yakın.';
 if(Math.hypot(x-C.bas[0],y-C.bas[1])<C.bos)return'Kolun başlangıç yerine çok yakın.';
 return''}

/* ---- ekrandaki değerler (son girilenler hatırlanır) ---- */
const S={hedef:[-213,-115],geri:false,gram:214.5,n:3};
try{const k=JSON.parse(localStorage.getItem('robotkol')||'{}');if(k.hedef?.every(isFinite))S.hedef=k.hedef;if(k.gram>0)S.gram=k.gram;if([1,2,3].includes(k.n))S.n=k.n;S.geri=!!k.geri}catch{}
const sakla=()=>{try{localStorage.setItem('robotkol',JSON.stringify(S))}catch{}};
const degerler=()=>({hedef:S.geri?null:S.hedef,gram:S.gram,n:S.n});
const ayni=()=>{const p=V.param;return p&&p.gram===S.gram&&p.n===S.n&&JSON.stringify(p.hedef)===JSON.stringify(S.geri?null:S.hedef)};
/* plan, ekrandaki değerlerle yapılmadıysa geçmez */
function asama(){if(V.kol&&!V.is)return'durdu';const a=V.asama;if(a==='calisiyor'&&!V.is)return'hazir';return(a==='tamam'||a==='red')&&!ayni()?'hazir':a}

/* ---- sol taraf ---- */
const sayfa=()=>location.hash==='#kalibrasyon'?'kalibrasyon':'deneme';
function sol(a){document.body.dataset.sol=a?'acik':'kapali'}
$('#katla').onclick=()=>sol(document.body.dataset.sol==='kapali');$('#menu').onclick=()=>sol(true);$('#perde').onclick=()=>sol(false);

/* ---- üst satır ---- */
function ust(){const k=sayfa()==='kalibrasyon',i=V.is,a=asama();$('h1').textContent=k?'Kalibrasyon':'Çalıştırma ve deneme';
 let m=i?.durdurulamadi?'Durdurulamadı, acil durdurmaya basın':i?.duruyor?'Duruyor':i?.oynatir?`Kol oynuyor, ${Math.floor(i.sure)} sn`:V.kol?'Kol durdu':
  k?(i?'Çalışıyor':''):i?(i.adim?'Çalışıyor':'Bakıyor'):{hazir:'Hazır',tamam:'Plan tamam',red:'Alınamaz',bitti:V.sonuc?.iyi?'Bitti':'Olmadı'}[a]||'';
 const e=$('#durum');if(e.textContent!==m)e.textContent=m;e.className=V.kol&&!i||i?.durdurulamadi?'hata':'';$('#durdur').hidden=!i?.oynatir;$('#sahte').hidden=!C.sahte}

/* ---- çalıştırma ve deneme: fotoğraf ---- */
function resim(img,adres){if(!adres){img.hidden=true;img.removeAttribute('src');return}const y=foto(adres,1600);if(img.getAttribute('src')!==y)img.src=y;img.hidden=false}
function kolYeri(){const i=V.is;if(!i)return[V.kol.yer[0],V.kol.yer[1],C.masa];if(!i.hareket)return[i.yer[0],i.yer[1],C.masa];const h=i.hareket,g=h.gecen+(performance.now()-V.geldi)/1000,t=h.sure>0?Math.min(1,g/h.sure):1;
 return[h.a[0]+(h.b[0]-h.a[0])*t,h.a[1]+(h.b[1]-h.a[1])*t,C.masa]}
let sahneAn='';
function sahne(){const d=asama(),p=V.plan||{},red=d==='red',cal=V.is&&V.is.oynatir&&!V.is.adim,s=cal?V.is.sise||p.sise:p.sise,h=S.hedef,hs=yerSorunu(...h),yol=cal?V.is.yol||p.yol:p.yol;
 resim($('.sahne img',D),V.ust_foto);
 let o=`<path d="M0 0H1920V1080H0Z${cember(0,0,C.masa,C.eris)}" fill="#0a0d14" fill-opacity=".45" fill-rule="evenodd"/><path d="${cember(0,0,C.masa,C.taban)}" fill="#0a0d14" fill-opacity=".35"/><path d="${cember(...C.bas,C.masa,C.bos)}" fill="#0a0d14" fill-opacity=".35"/><path d="${cember(0,0,C.masa,C.eris)}" fill="none" stroke="#fff" stroke-width="4"/>`;
 const var_=s&&(d==='tamam'||red||cal||d==='durdu');
 if(var_&&!red&&yol){if(yol.once.length>1)o+=nokta(yol.once);if(!S.geri&&yol.tasima.length>1)o+=duz(yol.tasima)}
 if(!S.geri&&isFinite(h[0])&&isFinite(h[1])&&Math.hypot(...h)<900){const m=iz([...h,C.masa]),r=hs?'#cf1b22':'#1d3fbf',sag=m[0]>1500;
  o+=`<path d="${cember(...h,C.masa,34)}" fill="${r}" fill-opacity="${d==='bitti'?0:.35}" stroke="#fff" stroke-width="7"/><path d="${cember(...h,C.masa,34)}" fill="none" stroke="${r}" stroke-width="4"/>`+yazi(sag?Math.min(1900,m[0]+60):Math.max(660,m[0]-60),m[1]>980?m[1]-60:m[1]+88,'Bırakma yeri',sag?'end':'start')}
 if(var_){const k=iz(s),r=red?'#cf1b22':'#1d3fbf',sag=k[0]>1650;o+=`<path d="${cember(s[0],s[1],s[2],24)}" fill="none" stroke="#fff" stroke-width="12"/><path d="${cember(s[0],s[1],s[2],24)}" fill="none" stroke="${r}" stroke-width="7"/>`+yazi(k[0]+(sag?-10:50),k[1]-50,'Şişe',sag?'end':'start')}
 if(cal||d==='durdu'){const k=iz(kolYeri());o+=`<circle id="kol" cx="${k[0].toFixed(1)}" cy="${k[1].toFixed(1)}" r="20" fill="#1d3fbf" stroke="#fff" stroke-width="7"/>`}
 if(o!==sahneAn){$('.sahne svg',D).innerHTML=o;sahneAn=o}$('.sahne',D).classList.toggle('sec',secilir())}
const secilir=()=>!V.is&&!V.kol&&!S.geri;

/* ---- çalıştırma ve deneme: sağ taraf ---- */
const ASAMA=['Şişeyi bul','Yolu sına','Şişeye git','Kavra','Kaldır','Taşı ve bırak','Başlangıca dön'];
const SONUC={tasindi:'Taşındı',devrildi:'Devrildi',kaydi:'Kaydı',tutamadi:'Tutamadı'};
const sec=(id,secili)=>`<select id="${id}" aria-label="Sonuç">${secili?'':'<option value="">Seçin</option>'}${Object.entries(SONUC).map(([a,b])=>`<option value="${a}" ${a===secili?'selected':''}>${b}</option>`).join('')}</select>`;
const sure=s=>s<60?s+' sn':`${Math.floor(s/60)} dk ${s%60} sn`;
function tikli(id,soru,dugme,ek=''){return`<label class="kutu" for="tik"><input type="checkbox" id="tik" data-tik="${id}">${soru}</label><button class="ana" id="${id}" ${ek} disabled>${dugme}</button>`}
let panelAn='';
function panel(zorla){const d=asama(),i=V.is,p=V.plan||{},r=V.sonuc,an=JSON.stringify([d,i?.ad,i?.asama,i?.deneme,V.kol,p.sebep,p.sise,r,S.geri,S.n]);
 if(an===panelAn&&!zorla)return sorun();panelAn=an;const P=$('.yan',D);
 if(d==='durdu')P.innerHTML=`<p class="not">${kac(V.kol.sebep)}</p>${tikli('don','Tutucu boş','Kolu başlangıca döndür')}<button id="yeni">Yeni deneme</button>`;
 else if(i&&i.oynatir&&!i.adim)P.innerHTML=i.ad==='baslangic'?'<p>Kol başlangıca dönüyor.</p>':`${i.deneme>1?`<b>${i.deneme}. deneme</b>`:''}<ol class="asama">${ASAMA.map((x,n)=>`<li class="${n<i.asama?'ok':n===i.asama?'on':''}"><span class="no">${n<i.asama?'✓':n+1}</span>${n===5&&S.geri?'Yerine koy':x}</li>`).join('')}</ol>`;
 else if(d==='bitti'&&r)P.innerHTML=(r.sebep?`<p class="not">${kac(r.sebep)}</p>`:'')+`<dl>${r.hedefe!=null?`<dt>Hedefe uzaklık</dt><dd>${tr(r.hedefe)} mm</dd>`:''}<dt>Süre</dt><dd>${sure(r.sure)}</dd></dl>${r.id&&r.duzeltilir?`<div class="alan"><label for="sonuc">Sonuç</label>${sec('sonuc',r.secilen||(r.iyi&&r.tasindi?'tasindi':''))}</div>`:''}<button class="ana" id="yeni">Yeni deneme</button>`;
 else{const kilit=!!i,s=p.sise;P.innerHTML=`<div class="alan"><b>Bırakma yeri</b><div class="cift" ${S.geri?'hidden':''}><div class="giris"><b>X</b><input id="hx" inputmode="text" aria-label="X, milimetre" value="${vir(S.hedef[0])}"><span>mm</span></div><div class="giris"><b>Y</b><input id="hy" inputmode="text" aria-label="Y, milimetre" value="${vir(S.hedef[1])}"><span>mm</span></div></div><p class="not" id="hnot" hidden></p>
  <label class="kutu" for="geri"><input type="checkbox" id="geri" ${S.geri?'checked':''}>Aldığı yere geri koy</label></div>
  <div class="cift"><div class="alan"><label for="gram">Şişe</label><div class="giris"><input id="gram" inputmode="decimal" value="${vir(S.gram)}"><span>gram</span></div></div><div class="alan"><b>${S.geri?'Deneme sayısı':'En çok deneme'}</b><div class="dil">${[1,2,3].map(n=>`<button data-n="${n}" aria-pressed="${S.n===n}">${n}</button>`).join('')}</div></div></div><p class="not" id="gnot" hidden></p>
  ${d==='tamam'&&s?`<dl><dt>Şişe</dt><dd>X ${tr(s[0],0)} · Y ${tr(s[1],0)}</dd><dt>Uzaklık</dt><dd>${Math.hypot(s[0],s[1]).toFixed(0)} / ${C.eris} mm</dd><dt>Yük</dt><dd>${tr(C.takim+S.gram,0)} / ${C.yuk} g</dd></dl>${p.tek_kamera?'<small>Yan kamera şişeyi göremedi, yalnız üst kamera kullanıldı.</small>':''}`:''}
  ${d==='red'?`<p class="not">${kac(p.sebep)}</p>`:''}
  <button id="bak" class="${d==='tamam'?'':'ana'}" ${kilit?'disabled':''}>${d==='bakiyor'?'Bakıyor…':d==='hazir'?'Bak ve planla':'Yeniden bak'}</button>
  <button id="basla" class="${d==='tamam'?'ana':''}" ${d==='tamam'&&!kilit?'':'disabled'}>Kolu başlat</button>`;
  if(kilit)$$('input,.dil button',P).forEach(x=>x.disabled=true)}
 sorun()}
function sorun(){const a=S.geri?'':yerSorunu(...S.hedef),en=C.yuk-C.takim,g=!(S.gram>0)?'Ağırlığı yazın.':S.gram>en?`Çok ağır, en fazla ${en} gram.`:'';
 for(const[i,m]of[['#hnot',a],['#gnot',g]]){const e=$(i);if(e){e.textContent=m;e.hidden=!m}}
 const b=$('#bak');if(b&&!V.is)b.disabled=!!(a||g);if((a||g)&&$('#basla'))$('#basla').disabled=true}

/* ---- adım adım: fotoğraflar ve günlük (iki sayfada da aynı) ---- */
const A={no:0,s:0,f:0,sayfa:''};
function takip(a){const T=$('.takip',sayfa()==='kalibrasyon'?B:D),f=$('.serit',T),g=$('.gunluk',T);
 if(a.no!==A.no||A.sayfa!==sayfa()){f.textContent='';g.textContent='';A.no=a.no;A.s=A.f=0;A.sayfa=sayfa()}
 if(a.s!==A.s||a.f!==A.f)return;
 for(const x of a.fotolar){f.insertAdjacentHTML('beforeend',x.yol?`<figure><button data-buyut="${kac(x.yol)}" data-ad="${kac(x.ad)}"><img src="${foto(x.yol,640)}" alt="${kac(x.ad)}" width="640" height="360"></button><figcaption>${kac(x.ad)}</figcaption></figure>`:'');f.scrollLeft=f.scrollWidth}
 if(a.satirlar.length){const alt=g.scrollHeight-g.scrollTop-g.clientHeight<40;for(const x of a.satirlar){const s=document.createElement('span');s.textContent=x+'\n';g.append(s)}if(alt)g.scrollTop=g.scrollHeight}
 A.s+=a.satirlar.length;A.f+=a.fotolar.length;f.hidden=!f.childElementCount;T.hidden=!f.childElementCount&&!g.childElementCount}

/* ---- önceki denemeler ---- */
const AY=['Oca','Şub','Mar','Nis','May','Haz','Tem','Ağu','Eyl','Eki','Kas','Ara'],AYLAR=['Ocak','Şubat','Mart','Nisan','Mayıs','Haziran','Temmuz','Ağustos','Eylül','Ekim','Kasım','Aralık'];
const gun=(z,ay)=>z?`${+z.slice(8,10)} ${ay[z.slice(5,7)-1]}`:'';
let L=[],adet=40,listeAn=-1;
async function liste(){if(!$('#eski').open||listeAn===surum)return;listeAn=surum;const j=await al('denemeler?adet='+adet);L=j.denemeler;
 $('#liste').innerHTML=L.length?L.map((x,i)=>`<button class="satir" data-k="${i}">${x.foto?`<img src="${foto(x.foto,240)}" alt="" width="96" height="54" loading="lazy">`:''}<span><b>${kac(x.ad)}</b><br><small>${kac(x.not)}</small></span><time>${gun(x.zaman,AY)} ${x.zaman.slice(11,16)}</time></button>`).join('')+(j.toplam>L.length?'<button id="daha">Daha eskiler</button>':''):'<p>Henüz deneme yok.</p>'}

/* ---- eski bir denemenin bütün ayrıntıları ---- */
const DT={i:0,f:0,x:null};
const xy=(a,n=0)=>`X ${tr(a[0],n)} · Y ${tr(a[1],n)}`;
function rakam(x){const v=a=>a!=null,G=(ad,l)=>{l=l.filter(Boolean);return l.length?`<h3>${ad}</h3><dl>${l.map(([a,b,c,k])=>`<dt>${a}</dt><dd${k?' class="not"':''}>${b}${c?` <small>${c}</small>`:''}</dd>`).join('')}</dl>`:''};
 const secili=x.kaynak!=='insan'?'':x.devrildi?'devrildi':{basari:'tasindi',kayma:'kaydi',iska:'tutamadi'}[x.etiket]||'';
 return G('Sonuç',[x.hareketler.length&&x.etiket!=='iptal'&&['Sizin sonucunuz',sec('dsonuc',secili)],x.program&&x.program!==x.ad&&!(x.ad==='Taşındı'&&x.program==='Başarılı')&&['Programın yazdığı',kac(x.program)],v(x.hedefe)&&['Hedefe uzaklık',tr(x.hedefe)+' mm','',x.hedefe>10],v(x.sure)&&['Süre',sure(x.sure)]])
 +G('Şişe',[x.sise&&['Yeri',xy(x.sise)],x.sise&&['Kapak yüksekliği',tr(x.sise[2])+' mm'],v(x.uzaklik)&&['Kola uzaklık',Math.round(x.uzaklik)+' mm','sınır '+C.eris,x.uzaklik>C.eris],v(x.gram)&&['Ağırlık',tr(x.gram)+' g'],x.hedef&&['Bırakma yeri',xy(x.hedef)]])
 +G('Kameraların farkı',[v(x.yukseklik_farki)&&['Yükseklik',tr(x.yukseklik_farki)+' mm','sınır 4',Math.abs(x.yukseklik_farki)>4],v(x.yan_farki)&&['Yan',tr(x.yan_farki)+' mm','sınır 3',Math.abs(x.yan_farki)>3]])
 +G('Kavrama',[v(x.yaw)&&['Bilek açısı',tr(x.yaw)+'°'],v(x.kavrama_z)&&['Kavrama yüksekliği',tr(x.kavrama_z)+' mm'],x.parmak.length&&['Parmak ile kapak farkı',x.parmak.map(a=>a==null?'görülmedi':tr(a)+' mm').join(' → ')],x.parmak.length&&['Son düzeltme',x.duzeltme?xy(x.duzeltme,1)+' mm':'yapılmadı'],x.ogrenilen&&(x.ogrenilen[0]||x.ogrenilen[1])&&['Öğrenilen düzeltme',xy(x.ogrenilen,1)+' mm'],v(x.kalkis)&&['Kalkış','%'+x.kalkis,'en az %60',x.kalkis<60]])
 +G('Program',[x.surum&&['Sürüm',kac(x.surum)]])}
function dcizim(x,ad){if(!ad.endsWith('üst'))return'';const s=x.sise,h=x.hedef,sonra=ad[0]==='S',oynadi=x.hareketler.length;
 let o=`<path d="${cember(0,0,C.masa,C.eris)}" fill="none" stroke="#fff" stroke-width="4" stroke-opacity=".8"/>`;
 if(!sonra){if(x.yol.once.length>1)o+=nokta(x.yol.once);if(x.yol.tasima.length>1)o+=duz(x.yol.tasima)}
 if(h){const m=iz([...h,C.masa]);o+=`<path d="${cember(...h,C.masa,34)}" fill="none" stroke="#fff" stroke-width="10"/><path d="${cember(...h,C.masa,34)}" fill="none" stroke="#1d3fbf" stroke-width="5"/>`+yazi(m[0]-50,m[1]+96,'Bırakma yeri','end',52)}
 if(!sonra&&s){const k=iz(s),r=oynadi?'#1d3fbf':'#cf1b22',sag=k[0]>1600;o+=`<path d="${cember(...s,24)}" fill="none" stroke="#fff" stroke-width="12"/><path d="${cember(...s,24)}" fill="none" stroke="${r}" stroke-width="7"/>`+yazi(k[0]+(sag?-54:54),k[1]-46,'Şişe',sag?'end':'start',52)}
 return o}
function dfoto(f){const x=DT.x,d=$('#detay'),F=$('.foto',d);if(!F||!x.foto.length)return;DT.f=f=Math.min(x.foto.length-1,Math.max(0,f));const{yol,ad}=x.foto[f];F.classList.remove('yakin');F.scrollTop=F.scrollLeft=0;
 $('img',F).src=yol?foto(yol):'';$('img',F).alt=ad;$('svg',F).innerHTML=dcizim(x,ad);$$('.kf',d).forEach((b,i)=>b.setAttribute('aria-pressed',i===f))}
const cerceve=`<div class="foto" title="Yakınlaştır"><div class="fic"><img alt="" width="1600" height="900"><svg viewBox="0 0 1920 1080" aria-hidden="true"></svg></div></div>`;
async function detay(i){let x;try{x=await al('deneme?id='+encodeURIComponent(L[i].id))}catch(e){return hata(e.sunucu?e.message:'Ekran programına ulaşılamadı.')}
 const eski=DT.i,d=$('#detay'),n=L.length;DT.i=i;DT.x=x;
 d.innerHTML=`<div class="dbas"><div><h2 id="detayb">${kac(x.ad)}</h2><small>${gun(x.zaman,AYLAR)} ${x.zaman.slice(11)}${x.not?', '+kac(x.not):''}</small></div><button data-k="${i-1}" aria-label="Sonraki deneme" title="Sonraki deneme" ${i?'':'disabled'}>↑</button><button data-k="${i+1}" aria-label="Önceki deneme" title="Önceki deneme" ${i<n-1?'':'disabled'}>↓</button><button data-kapat>Kapat</button></div>
 <div class="dgr"><div class="dsol">${x.foto.length?cerceve:'<p>Bu denemenin fotoğrafı yok.</p>'}
 <div class="kfl">${x.foto.map(({yol,ad},j)=>`<button class="kf" data-f="${j}">${yol?`<img src="${foto(yol,240)}" alt="" width="240" height="135">`:''}<span>${ad}</span></button>`).join('')}</div>
 <h3>Günlük</h3><pre class="gunluk" tabindex="0"></pre></div><div class="dsag">${rakam(x)}</div></div>
 ${x.hareketler.length?`<details><summary>Hareketler</summary><div class="kay"><table><thead><tr><th>Bitiş</th><th>Hareket</th><th>X</th><th>Y</th><th>Z</th><th>Bilek</th><th>mm/sn</th></tr></thead><tbody>${x.hareketler.map(h=>`<tr><td>${h[0]}</td><td>${kac(h[1])}</td>${h.slice(2,6).map(v=>`<td>${tr(v)}</td>`).join('')}<td>${tr(h[6],0)}</td></tr>`).join('')}</tbody></table></div></details>`:''}
 <details><summary>Kayıt dosyası</summary><pre class="gunluk" id="ham" tabindex="0"></pre></details>`;
 $('.dsol .gunluk',d).textContent=x.gunluk.join('\n');$('#ham').textContent=x.ham;dfoto(0);d.scrollTop=0;if(!d.open)return d.showModal();const b=$$('.dbas button',d);(b[i>eski?1:0].disabled?b[2]:b[i>eski?1:0]).focus()}
function buyut(yol,ad){const d=$('#detay');DT.x={foto:[{yol,ad:''}],yol:{}};d.innerHTML=`<div class="dbas"><div><h2 id="detayb">${kac(ad)}</h2></div><button data-kapat>Kapat</button></div>${cerceve}`;dfoto(0);if(!d.open)d.showModal()}

/* ---- kalibrasyon ---- */
const AD={
 tara:{ad:'Tara',yaz:'Damaların üstü boş olsun.',dug:'Tara'},
 dokun:{ad:'Kalemle dokun',kol:1,yaz:'Kalemi tek parmağa bantlayın, ucu 3–4 cm aşağıda dursun. Şişeyi kaldırın.',soru:'Kalem sıkı, ucu aşağıda',dug:'Kolu başlat'},
 tara2:{ad:'Yeniden tara',yaz:'Önce kalemi çıkarın.',dug:'Tara'},
 coz:{ad:'Hesapla',dug:'Hesapla'},
 denetle:{ad:'Denetle',dug:'Denetle'},
 bilek:{ad:'Bilek yönü',kol:1,yaz:'Bir kez yapmak yeter.',soru:'Tutucu boş',dug:'Kolu başlat'},
 yenile:{ad:'Yenile',yaz:'Yalnız kamera oynadıysa, damalar yerindeyse.',dug:'Yenile'}};
const SIRA={bastan:['tara','dokun','tara2','coz','denetle','bilek'],oynadi:['yenile','denetle']};
const K={yol:'bastan',acik:'tara',kam:'ust',tekrar:{}};
const kis=()=>V.is&&V.is.adim?V.is:null;
const dl=l=>l.length?`<dl>${l.map(([a,b,c,k])=>`<dt>${a}</dt><dd${k?' class="not"':''}>${b}${c?` <small>${c}</small>`:''}</dd>`).join('')}</dl>`:'';
let ksahneAn='';
function ksahne(){const r=V.kal[K.acik],i=kis(),yan=K.kam==='yan',s=$('.sahne',B);let f=i?.fotolar?.[K.kam]||r?.foto?.[K.kam];
 if(!f)for(const a of['bilek','denetle','tara2','tara','yenile'])f=f||V.kal[a]?.foto?.[K.kam];
 f=f||(yan?null:V.ust_foto);s.classList.toggle('y',yan);resim($('img',s),f);const v=$('svg',s);v.setAttribute('viewBox',yan?'0 0 1920 1080':'640 280 1280 800');
 $$('.kam button',s).forEach(b=>b.setAttribute('aria-pressed',b.dataset.kam===K.kam));let o='';
 if(r?.koseler)o=r.koseler[K.kam].map(([x,y])=>`<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="9" fill="#1d3fbf" stroke="#fff" stroke-width="4"/>`).join('');
 if(K.acik==='dokun'&&!yan)o=C.koseler.map((n,j)=>{const[x,y]=iz([...n,C.masa]).map(q=>+q.toFixed(1)),no=i?.kose?i.kose.no:-1,t=r?.durum==='tamam'||no>=j*2+2,simdi=no>=0&&no>>1===j;return`<circle cx="${x}" cy="${y}" r="${simdi?30:19}" fill="${t?'#1d3fbf':simdi?'none':'#fff'}" stroke="${t?'#fff':'#1d3fbf'}" stroke-width="${simdi?9:6}"/>${simdi?`<circle cx="${x}" cy="${y}" r="6" fill="#1d3fbf"/>`:''}`}).join('');
 if(o!==ksahneAn){v.innerHTML=o;ksahneAn=o}}
function govde(k){const a=AD[k],sira=SIRA[K.yol],sonraki=sira[sira.indexOf(k)+1],i=kis(),r=V.kal[k];
 if(i&&i.adim===k){const q=i.soru;
  if(k==='dokun'&&i.kose){const o=i.kose,kap=q?'':'disabled',ad=q?.adim??K.adim??1;if(q)K.adim=q.adim;
   return`<div class="ilerle" role="img" aria-label="${o.no} / 16">${Array.from({length:16},(_,n)=>`<i class="${n<o.no?'d':''}"></i>`).join('')}</div>
  <b>${o.tahta==='SAG'?'SAĞ':kac(o.tahta)} dama, köşe ${o.id}, ${o.aci}. açı</b>
  <div class="ok4"><span></span><button ${kap} data-c="y-" aria-label="Fotoğrafta yukarı">↑<br>Y−</button><span></span><button ${kap} data-c="z+">Kaldır</button><button ${kap} data-c="x+" aria-label="Fotoğrafta sola">← X+</button><button ${kap} data-c="y+" aria-label="Fotoğrafta aşağı">↓<br>Y+</button><button ${kap} data-c="x-" aria-label="Fotoğrafta sağa">X− →</button><button ${kap} data-c="z-">İndir</button></div>
  <div class="dil" role="group" aria-label="Adım boyu">${[.2,1,5,10].map(m=>`<button ${kap} data-c="${m}" aria-pressed="${ad===m}">${vir(m)} mm</button>`).join('')}</div>
  <small>${q?`X ${tr(q.x)} · Y ${tr(q.y)} · Z ${tr(q.z)}`:'Kol gidiyor'}</small>${i.not?`<p class="not">${kac(i.not)}</p>`:''}
  <button class="ana" ${kap} data-c="k">Köşeyi kaydet</button><button ${kap} data-c="q">Yarıda bırak</button>`}
  if(q?.tur==='yon')return`<b>Parmak çizgisi hangi yönde?</b><div class="cift"><button data-c="\\" aria-label="Sol üstten sağ alta">╲</button><button data-c="/" aria-label="Sağ üstten sol alta">╱</button></div><button data-c="b">Emin değilim</button>`;
  return`<button class="ana" disabled>${a.kol?'Kol oynuyor…':'Çalışıyor…'}</button>`}
 const kapali=V.is?'disabled':'',tamam=r?.durum==='tamam';
 if(tamam&&!K.tekrar[k])return dl(r.son)+(r.not?`<p class="not">${kac(r.not)}</p>`:'')+(r.duzeltme?'<p>Denemelerden öğrenilen düzeltme eski kalibrasyondan kaldı.</p><button data-sifirla>Düzeltmeyi sıfırla</button>':'')+(sonraki?`<button class="ana" data-ac="${sonraki}">Sonraki: ${AD[sonraki].ad}</button>`:'')+`<button data-tekrar="${k}">Tekrarla</button>`;
 return(r&&!tamam?dl(r.son)+`<p class="not">${kac(r.not)}</p>`:'')+(a.yaz?`<p>${a.yaz}</p>`:'')+(a.soru?tikli('kolbas',a.soru,a.dug,`data-yap="${k}"`):`<button class="ana" data-yap="${k}" ${kapali}>${a.dug}</button>`)}
let kpanelAn='';
function kpanel(){const i=kis();if(i&&AD[i.adim]&&K.acik!==i.adim){K.acik=i.adim;if(!SIRA[K.yol].includes(i.adim))K.yol=i.adim==='yenile'?'oynadi':'bastan'}
 const kilit=!!V.is||!!V.kol,an=JSON.stringify([K,V.kal,V.kol,i&&[i.ad,i.adim,i.soru,i.kose,i.not],!!V.is]);if(an===kpanelAn)return;kpanelAn=an;
 const odak=document.activeElement?.dataset?.c;let ust_='';
 if(V.kol&&!V.is)ust_=`<p class="not">${kac(V.kol.sebep)}</p>${tikli('kdon','Tutucu boş','Kolu başlangıca döndür')}<button id="yeni">Geç</button>`;
 else if(i?.adim==='don')ust_='<p>Kol başlangıca dönüyor.</p>';
 $('.yan',B).innerHTML=ust_||`<div class="dil"><button data-yol="bastan" aria-pressed="${K.yol==='bastan'}" ${kilit?'disabled':''}>Baştan</button><button data-yol="oynadi" aria-pressed="${K.yol==='oynadi'}" ${kilit?'disabled':''}>Kamera oynadı</button></div>
 <ol class="kal">${SIRA[K.yol].map((k,n)=>{const acik=K.acik===k,r=V.kal[k],ok=r?.durum==='tamam';return`<li class="${ok?'ok':acik?'on':''}"><button class="bas" data-ac="${k}" aria-expanded="${acik}" ${kilit&&!acik?'disabled':''}><span><span class="no">${ok?'✓':n+1}</span><b>${AD[k].ad}</b><span class="kol">${ok?kac(r.ozet):''}</span></span></button>${acik?`<div class="govde">${govde(k)}</div>`:''}</li>`}).join('')}</ol>`;
 if(odak)$$('[data-c]',B).find(b=>b.dataset.c===odak&&!b.disabled)?.focus()}
let ayarAn=-1;
async function ayarlar(){if(!$('#kayitli').open||ayarAn===surum)return;ayarAn=surum;const j=await al('ayarlar'),z=t=>t?`${gun(t,AYLAR)} ${t.slice(11,16)}`:'Tarihi yok',d=j.duzeltme,var_=d.some(v=>Math.abs(v)>.05);
 $('#ayarlar').innerHTML=j.ayarlar.map(x=>`<div class="satir"><span>${z(x.tarih)}</span>${x.kullanilan?'<b>Kullanılan</b>':`<button data-don="${x.id}">Buna dön</button>`}</div>`).join('')+`<div class="satir"><span>Denemelerden öğrenilen düzeltme<br><small>${var_?xy(d,1)+' mm':'yok'}</small></span>${var_?'<button data-sifirla>Sıfırla</button>':''}</div>${j.mercek?`<div class="satir"><span>Üst kamera merceği<br><small>${gun(j.mercek,AYLAR)} günü ölçüldü, kamera değişirse yeniden</small></span></div>`:''}`}

/* ---- çizim ---- */
function ciz(){if(!V||!C)return;const k=sayfa()==='kalibrasyon';D.hidden=k;B.hidden=!k;$$('aside a').forEach(a=>a.hash==='#'+sayfa()?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'));
 ust();if(k){ksahne();kpanel()}else{sahne();panel()}}
let calisan=false,sonra=false,saat;
async function tazele(){if(calisan){sonra=true;return}calisan=true;clearTimeout(saat);
 try{const sf=sayfa(),bas=A.sayfa===sf?A:{no:0,s:0,f:0},v=await al(`durum?sayfa=${sf}&no=${bas.no}&s=${bas.s}&f=${bas.f}`);
  if(!C||v.surum!==surum){C=await al('sabit');sahneAn=ksahneAn=''}
  v.geldi=performance.now();V=v;$('#kopuk').hidden=true;if(sf===sayfa()){ciz();takip(v.akis)}
  if(v.surum!==surum){surum=v.surum;liste().catch(()=>{});ayarlar().catch(()=>{})}
 }catch(e){const h=$('#kopuk');h.textContent=V?.is?.oynatir?'Ekran programı yanıt vermiyor. Kol oynuyorsa acil durdurmaya basın.':'Ekran programı kapalı. Yeniden açın.';if(!e.sunucu)h.hidden=false;else hata(e.message)}
 calisan=false;if(sonra){sonra=false;return tazele()}saat=setTimeout(tazele,V?.is?400:2000)}
setInterval(()=>{const n=$('#kol');if(n&&V?.is?.hareket){const k=iz(kolYeri());n.setAttribute('cx',k[0].toFixed(1));n.setAttribute('cy',k[1].toFixed(1))}},80);

/* ---- olaylar ---- */
async function gonder(ad,veri){if(bekleyen)return;const ok=await yap(ad,veri);if(ok&&ad!=='cevap')scrollTo(0,0);return ok}
document.addEventListener('click',e=>{const b=e.target.closest('button');if(!b||b.disabled)return;const d=b.dataset;
 if(b.id==='durdur')yap('durdur');
 else if(d.n){S.n=+d.n;sakla();panel()}
 else if(d.k)detay(+d.k);
 else if(d.f)dfoto(+d.f);
 else if(d.buyut)buyut(d.buyut,d.ad);
 else if('kapat'in d)$('#detay').close();
 else if(d.kam){K.kam=d.kam;ksahne()}
 else if(d.yol){K.yol=d.yol;K.acik=SIRA[d.yol][0];ciz()}
 else if(d.ac){K.acik=d.ac;ciz()}
 else if(d.tekrar){K.tekrar[d.tekrar]=1;ciz()}
 else if(d.yap){delete K.tekrar[d.yap];gonder('kalibre',{adim:d.yap,onay:AD[d.yap].soru?$('#tik')?.checked===true:undefined})}
 else if(d.c){const q=kis()?.soru;if(q){$$('[data-c]',B).forEach(x=>x.disabled=true);kpanelAn='';yap('cevap',{no:q.no,v:d.c})}}
 else if(d.don)gonder('ayar',{id:d.don});
 else if('sifirla'in d)yap('duzeltme');
 else if(b.id==='bak'){sakla();gonder('bak',degerler())}
 else if(b.id==='basla')gonder('baslat');
 else if(b.id==='yeni')gonder('yeni');
 else if(b.id==='don'||b.id==='kdon')gonder('don',{onay:$('#tik').checked,sayfa:sayfa()});
 else if(b.id==='daha'){adet+=100;listeAn=-1;liste().catch(()=>{})}});
document.addEventListener('input',e=>{const t=e.target;if(t.dataset.tik){$('#'+t.dataset.tik).disabled=!t.checked;return}
 if(t.id==='sonuc'){if(t.value){V.sonuc.secilen=t.value;yap('sonuc',{id:V.sonuc.id,sonuc:t.value})}return}
 if(t.id==='dsonuc'){if(t.value)yap('sonuc',{id:DT.x.id,sonuc:t.value}).then(ok=>ok&&detay(DT.i));return}
 if(t.id==='geri')S.geri=t.checked;else if(t.id==='hx')S.hedef=[say(t.value),S.hedef[1]];else if(t.id==='hy')S.hedef=[S.hedef[0],say(t.value)];else if(t.id==='gram')S.gram=say(t.value);else return;
 sakla();const i=t.id,v=t.value,imlec=t.selectionStart;ciz();const y=$('#'+i);if(y&&y!==t&&y.type!=='checkbox'){y.value=v;y.focus();try{y.setSelectionRange(imlec,imlec)}catch{}}});
$('.sahne',D).addEventListener('click',e=>{if(!V||!secilir())return;const r=e.currentTarget.getBoundingClientRect();S.hedef=masada((e.clientX-r.left)/r.width*1280+640,(e.clientY-r.top)/r.height*800+280).map(v=>Math.round(v));sakla();
 if(asama()==='bitti')return yap('yeni');panel(true);ciz()});
$('#detay').addEventListener('click',e=>{if(e.target===e.currentTarget)return e.currentTarget.close();const F=e.target.closest('.foto');if(!F)return;const r=F.getBoundingClientRect(),x=(e.clientX-r.left+F.scrollLeft)/F.scrollWidth,y=(e.clientY-r.top+F.scrollTop)/F.scrollHeight;
 if(F.classList.toggle('yakin')){F.scrollLeft=x*F.scrollWidth-r.width/2;F.scrollTop=y*F.scrollHeight-r.height/2}});
$('#detay').addEventListener('keydown',e=>{const a={ArrowLeft:-1,ArrowRight:1}[e.key];if(a&&!e.target.closest('.foto,pre,.kay,select')){e.preventDefault();dfoto(DT.f+a)}});
$('#eski').addEventListener('toggle',()=>liste().catch(e=>hata(e.message)));$('#kayitli').addEventListener('toggle',()=>ayarlar().catch(e=>hata(e.message)));
addEventListener('hashchange',()=>{if(innerWidth<720)sol(false);ciz();tazele()});
sol(innerWidth>=1100);tazele();
