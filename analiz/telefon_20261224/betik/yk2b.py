import sys,os; sys.path[:0]=['robot','kalibrasyon']; sys.path.append('analiz/telefon_20261224/betik')
import cv2,numpy as np,pickle,etiket,kameralar as km,geometri as geo,masa_damalari as md
from scipy.optimize import least_squares
D='analiz/telefon_20261224/tur2/'; u,y,_=km.yukle(); cfg=md.oku()
ES={1:0,2:1,3:2,4:3,5:5,6:6}
def havuz(L):
    t={}
    for p in L:
        for a,v in md.damalari_bul(cv2.imread(D+p),cfg)['koseler'].items():
            for q in v: t.setdefault((a,int(q[0])),[]).append(q[1:])
    ks=sorted(t); return np.vstack([md.kose_robot(cfg,a,[k]) for a,k in ks]),np.array([np.median(t[k],0) for k in ks])
def K(x,ic=None):
    if ic is None: return geo.Kamera(x[6],x[6],1288,725,geo.donusum(cv2.Rodrigues(x[:3])[0],x[3:6]),[x[7],0,0,0,0],2576,1450)
    return geo.Kamera(ic.fx,ic.fy,ic.cx,ic.cy,geo.donusum(cv2.Rodrigues(x[:3])[0],x[3:6]),ic.bozulma,ic.genislik,ic.yukseklik)
def coz(L,x0,ic=None):
    P,U=havuz(L); s=least_squares(lambda x:(K(x,ic).izdusum(P)-U).ravel(),x0,x_scale='jac',loss='soft_l1',f_scale=1.); e=K(s.x,ic).izdusum(P)-U; print('  ',L[0],len(P),'rms %.2f'%np.sqrt((e**2).sum(1).mean()),K(s.x,ic).merkez.round(1)); return K(s.x,ic),s.x
r0=lambda k:np.r_[cv2.Rodrigues(k.T[:3,:3])[0].ravel(),k.merkez]
YAN,_=coz([f'{i}_yan.jpg' for i in range(1,7)],r0(y),y); UST1,_=coz([f'{i}_ust.jpg' for i in range(1,7)],r0(u),u)
t=np.load('analiz/telefon_20261224/ara/tel.npy')[3:]; x0=np.r_[cv2.Rodrigues(cv2.Rodrigues(t[:3])[0].T)[0].ravel(),400,-654,367,1800,.07]
TEL,xt=coz(['tel_0.jpg']+[f'tel_{i}.jpg' for i in (1,2,5,6)],x0); TELb,xb=coz(['tel_3.jpg','tel_4.jpg'],x0); print('f,k1',xt[6:].round(3),xb[6:].round(3))
def tag(g,c,W):
    a=(np.array(c)-W).astype(int); a=np.maximum(a,0); t=g[a[1]:a[1]+2*W,a[0]:a[0]+2*W]
    for f in (2,3,4,1,5):
        T=[x for x in etiket.etiketleri_bul(cv2.resize(t,None,fx=f,fy=f,interpolation=cv2.INTER_CUBIC)) if x['id']==1]
        if T:
            k=(np.array(T[0]['koseler'])+.5)/f-.5+a; M=np.array([k[2]-k[0],-(k[3]-k[1])]).T; s=np.linalg.solve(M,k[1]-k[0]); return k[0]+s[0]*(k[2]-k[0])
R=[]
for i in range(1,7):
    gu=cv2.imread(D+f'{i}_ust.jpg'); uv=np.array([x for x in etiket.etiketleri_bul(gu) if x['id']==1][0]['merkez']); q=geo.bilinen_yukseklikte(u,*uv,182.6)
    k=TELb if ES[i]==3 else TEL; ty=tag(cv2.imread(D+f'{i}_yan.jpg'),y.izdusum(q[None])[0],80); tt=tag(cv2.imread(D+f'tel_{ES[i]}.jpg'),k.izdusum((q+[2,0,0])[None])[0],130)
    if ty is None or tt is None: print(i,'eksik yan',ty,'tel',tt)
    ob=[(c,o) for c,o in ((YAN,ty),(k,tt)) if o is not None]
    f=lambda P:np.concatenate([(c.izdusum(P[None])[0]-o)*c.mm_piksel(P)/.5 for c,o in ob]+[[(P[2]-182.4)/2.]])
    s=least_squares(f,q); P=s.x; r=[np.round((c.izdusum(P[None])[0]-o)*c.mm_piksel(P),2).tolist() for c,o in ob]
    d=geo.bilinen_yukseklikte(u,*uv,P[2]); R.append((uv,P)); print(i,'tel+yan',P.round(1),'artik mm',r,'| ust(simdiki)-gercek',(d-P)[:2].round(1))
pickle.dump((R,),open('analiz/telefon_20261224/ara/tur2.pkl','wb'))
