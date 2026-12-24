import sys,os; sys.path[:0]=['robot','kalibrasyon']; sys.path.append('analiz/telefon_20261224/betik')
import cv2,numpy as np,pickle
from scipy.ndimage import map_coordinates
from uc3 import P1
D='analiz/telefon_20261224/tur1/'
R0=15.0
def teget(k,c,R,z):
    g=k.merkez[:2]-c[:2]; L=np.hypot(*g); a0=np.arctan2(g[1],g[0]); b=np.arccos(R/L)
    P=np.array([[c[0]+R*np.cos(a0+t),c[1]+R*np.sin(a0+t),z] for t in (b,-b)]); p=k.izdusum(P); return p[np.argsort(p[:,0])]
def kenar(k,img,c,R=R0,H=np.arange(2.,8.1,.25),ciz=None):
    br=cv2.GaussianBlur(img[...,0].astype(float)-img[...,2].astype(float),(0,0),.8)
    g=k.merkez[:2]-c[:2]; g/=np.hypot(*g); n=np.array([-g[1],g[0]])   # yatay, bakisa dik
    j=(k.izdusum(np.array([[c[0]+n[0],c[1]+n[1],c[2]-5]]))-k.izdusum(np.array([[c[0]-n[0],c[1]-n[1],c[2]-5]])))[0]/2
    if j[0]<0: n,j=-n,-j                       # n: goruntude saga dogru 1 mm
    pm=np.linalg.norm(j); s=j/pm; out=[]
    for h in H:
        pL,pR=teget(k,c,R,c[2]-h); r=[]
        for p,yon in ((pL,-1),(pR,1)):
            t=np.arange(-5,8,.05); q=p+(t*yon*pm)[:,None]*s; v=map_coordinates(br,[q[:,1],q[:,0]],order=1)
            ic=np.median(v[(t>-5)&(t<-2.5)]); ds=np.median(v[(t>4)&(t<8)])
            if ic-ds<25: r.append(np.nan); continue
            es=(ic+ds)/2; w=np.where((t>-2.5)&(v<es))[0]
            w=[x for x in w if (v[x:x+16]<es).all()][:1]
            if not w: r.append(np.nan); continue
            r.append(t[w[0]]); 
            if ciz is not None: ciz.append(q[w[0]])
        out.append([h,*r])
    return np.array(out),n,pm
if __name__=='__main__':
    C=pickle.load(open('analiz/telefon_20261224/ara/uc.pkl','rb')); tiles=[]; ol={}
    for i,q in P1.items():
        c=np.array([*q,182.4])
        for ad in ('yan','tel'):
            g=cv2.imread(D+(f'{i}_yan.jpg' if ad=='yan' else f'tel_{i}.jpg'))
            c1=c.copy()
            for _ in range(3):
                ciz=[]; o,n,pm=kenar(C[ad],g,c1,ciz=ciz); ok=~np.isnan(o).any(1); d=np.median((o[ok,2]-o[ok,1])/2); c1[:2]+=d*n
            kay=(c1-c)[:2]@n; ge=np.median(o[ok,1]+o[ok,2])+2*R0; sp=np.std((o[ok,2]-o[ok,1])/2)
            ol[i,ad]=(kay,n,ok.sum(),sp); print(i,ad,'yanal %.2f mm'%kay,'n',n.round(2),'gen %.1f'%ge,'satir',ok.sum(),'sac %.2f'%sp)
            p=C[ad].izdusum(c1[None])[0]; w=int(26*pm); a=(p-[w,w*.6]).astype(int); t=g[a[1]:a[1]+int(1.6*w),a[0]:a[0]+2*w].copy(); f=420/t.shape[1]; t=cv2.resize(t,(420,336),interpolation=cv2.INTER_CUBIC)
            for z in ciz: cv2.circle(t,tuple(((z-a)*f).astype(int)),2,(0,255,0),-1)
            cv2.putText(t,f'{ad} {i}',(6,22),0,.7,(0,0,255),2); tiles.append(t)
    pickle.dump(ol,open('analiz/telefon_20261224/ara/yanal.pkl','wb')); cv2.imwrite('analiz/telefon_20261224/ara/ken.png',np.vstack([np.hstack(tiles[j:j+4]) for j in range(0,12,4)]))
