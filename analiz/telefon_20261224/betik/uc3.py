import sys; sys.path[:0]=['robot','kalibrasyon']
import cv2,numpy as np,pickle,geometri as geo,etiket
from scipy.optimize import least_squares
D='analiz/telefon_20261224/tur1/'
C=pickle.load(open('analiz/telefon_20261224/ara/uc.pkl','rb'))
P1={1:(-41,-323.8),2:(176.6,-220.8),3:(-25.3,-390.8),4:(257.3,-287.2),5:(-90.3,-409),6:(-195,-223.9)}
RR,BOY,Z=15.5,10.5,182.4
a=np.linspace(0,2*np.pi,72,endpoint=False)
def model(k,c):
    ha=np.array([[c[0]+RR*np.cos(t),c[1]+RR*np.sin(t),z] for z in (c[2],c[2]-BOY) for t in a])
    return cv2.convexHull(k.izdusum(ha).astype(np.float32))[:,0]
def maske(img,lo=(103,90,30),hi=(135,255,255)):
    m=cv2.inRange(cv2.cvtColor(img,cv2.COLOR_BGR2HSV),lo,hi); return cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8))
def olc(k,img,c,ad):
    """kapagin sol/sag kenari ve alt kenari -> model kaymasi (du, dv) kapak ekseni takiminda"""
    h=model(k,c); d=k.izdusum(np.array([[*c[:2],c[2]-BOY],[*c[:2],c[2]]])); e=d[0]-d[1]; e/=np.linalg.norm(e); s=np.array([-e[1],e[0]]); s*=np.sign(s[0])
    w=np.ptp(h@s); x0,y0=np.maximum(0,(h.min(0)-w*.6)).astype(int); x1,y1=(h.max(0)+w*.6).astype(int)
    m=maske(img[y0:y1,x0:x1]); n,l,st,ce=cv2.connectedComponentsWithStats(m)
    hc=h.mean(0)-[x0,y0]; ad_=[i for i in range(1,n) if st[i,4]>.15*w*w*.4]
    i=min(ad_,key=lambda j:np.linalg.norm(ce[j]-hc)); ys,xs=np.where(l==i); p=np.c_[xs+x0,ys+y0].astype(float)
    S,E=p@s,p@e; hS,hE=h@s,h@e
    # model alt yarisi seritinde sol/sag
    alt=np.percentile(E,99.5); ser=(E>alt-.75*(hE.max()-hE.min())*.6)&(E<alt-.15*(hE.max()-hE.min()))
    L,Rr=[],[]
    for q in np.arange(E[ser].min(),E[ser].max(),1.):
        z=ser&(np.abs(E-q)<.5)
        if z.sum()>3: L.append(S[z].min());Rr.append(S[z].max())
    L,Rr=np.median(L)-.5,np.median(Rr)+.5
    orta=np.abs(S-(L+Rr)/2)<.2*(Rr-L); q=[E[orta&(np.abs(S-t)<.5)].max() for t in np.arange(S[orta].min()+1,S[orta].max()-1)]
    A=np.median(q)+.5
    hm=np.abs(hS-(hS.min()+hS.max())/2)<.2*np.ptp(hS); hA=hE.max()
    return dict(ds=(L+Rr)/2-(hS.min()+hS.max())/2,gen=Rr-L,mgen=np.ptp(hS),de=A-hA,s=s,e=e,mmpx=k.mm_piksel(np.array(c)),mask=(x0,y0,l==i),h=h)
if __name__=='__main__':
    kat=etiket.katalog_oku() if hasattr(etiket,'katalog_oku') else None
    tiles=[]
    for i,q in P1.items():
        c=np.array([*q,Z])
        for ad in ('yan','tel'):
            g=cv2.imread(D+(f'{i}_yan.jpg' if ad=='yan' else f'tel_{i}.jpg')); r=olc(C[ad],g,c,ad)
            print(i,ad,'yan px %.1f (%.2f mm)  dik px %.1f (%.2f mm) gen %.1f model %.1f'%(r['ds'],r['ds']*r['mmpx'],r['de'],r['de']*r['mmpx'],r['gen'],r['mgen']))
            x0,y0,m=r['mask']; t=g[y0:y0+m.shape[0],x0:x0+m.shape[1]].copy(); ct,_=cv2.findContours(m.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
            f=320/t.shape[1]; t=cv2.resize(t,None,fx=f,fy=f); cv2.drawContours(t,[(x*f).astype(int) for x in ct],-1,(0,255,0),1); cv2.polylines(t,[((r['h']-[x0,y0])*f).astype(int)],True,(0,0,255),1)
            t=t[:240]; t=cv2.copyMakeBorder(t,0,240-t.shape[0],0,320-t.shape[1],cv2.BORDER_CONSTANT); tiles.append(t)
    cv2.imwrite('analiz/telefon_20261224/ara/kap.png',np.vstack([np.hstack(tiles[j:j+4]) for j in range(0,12,4)]))
