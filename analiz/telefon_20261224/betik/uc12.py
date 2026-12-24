import sys,os; sys.path[:0]=['robot','kalibrasyon']; sys.path.append('analiz/telefon_20261224/betik')
import cv2,numpy as np,pickle,etiket,kameralar as km,geometri as geo,masa_damalari as md
from scipy.optimize import least_squares
from uc3 import P1
D='analiz/telefon_20261224/tur1/'
C=pickle.load(open('analiz/telefon_20261224/ara/uc.pkl','rb')); S=pickle.load(open('analiz/telefon_20261224/ara/S.pkl','rb')); cfg=md.oku(); u0,_,_=km.yukle()
top={}
for i in P1:
    for a,v in md.damalari_bul(cv2.imread(D+f'{i}_ust.jpg'),cfg)['koseler'].items():
        for q in v: top.setdefault((a,int(q[0])),[]).append(q[1:])
ks=sorted(top); PB=np.vstack([md.kose_robot(cfg,a,[k]) for a,k in ks]); UB=np.array([np.median(top[k],0) for k in ks])
o=np.array([.55,-.33]); PK,UK=[],[]
for i in P1:
    t=np.radians(S[i]['yaw']); R=np.array([[np.cos(t),-np.sin(t)],[np.sin(t),np.cos(t)]]); PK.append([*(S[i]['kap']+R@o),182.6])
    UK.append([x for x in etiket.etiketleri_bul(cv2.imread(D+f'{i}_ust.jpg')) if x['id']==1][0]['merkez'])
PK,UK=np.array(PK),np.array(UK)
def proj(x,P):
    K=np.array([[u0.fx*x[6],0,u0.cx+x[8]],[0,u0.fy*x[6],u0.cy+x[9]],[0,0,1.]]); return cv2.projectPoints(P,x[:3],-cv2.Rodrigues(x[:3])[0]@x[3:6],K,np.array([x[7],x[12],x[10],x[11],0.]))[0].reshape(-1,2)
k=C['ust']; x0=np.r_[cv2.Rodrigues(k.T[:3,:3].T)[0].ravel(),k.merkez,1,k.bozulma[0],k.cx-u0.cx,k.cy-u0.cy,0,0,0]
print('ilk dama rms',np.sqrt(((proj(x0,PB)-UB)**2).sum(1).mean()).round(2),'kapak px',(UK-proj(x0,PK)).round(1).tolist())
def fit(ser,ad,cap=True,bas=None):
    b=x0.copy() if bas is None else bas; ser=list(range(6))+ser
    def f(p):
        x=b.copy(); x[ser]=p; r=(proj(x,PB)-UB).ravel()
        return np.r_[r,(proj(x,PK)-UK).ravel()/ .5] if cap else r
    s=least_squares(f,b[ser],x_scale='jac'); x=b.copy(); x[ser]=s.x
    e=UK-proj(x,PK); print(f'{ad:28s} dama {np.sqrt(((proj(x,PB)-UB)**2).sum(1).mean()):.2f} px kapak {np.sqrt((e**2).sum(1).mean()):.2f} px | merkez {x[3:6].round(1)} f*{x[6]:.4f} k1 {x[7]:.3f} dc {x[8:10].round(1)} p {x[10:12].round(4)} k2 {x[12]:.3f} | kapak x hatasi mm', (e[:,0]*.64).round(1)); return x
z=x0.copy(); z[7:]=0
fit([],'yalniz poz k1=.033',False); fit([],'poz k1=.033')
fit([],'poz k1=0',bas=z); fit([7],'poz+k1'); fit([7,8,9],'poz+k1+c'); fit([6,7],'poz+k1+f'); fit([6,7,8,9],'poz+k1+c+f'); fit([7,8,9,10,11],'poz+k1+c+p'); fit([7,8,9,12],'poz+k1+k2+c')
print('=== kalibrasyonlar, kapakta x,y hatasi (mm) : ust kamera (etiket) - gercek (yan+telefon)')
import json
def ku(d): return geo.Kamera(d['fx'],d['fy'],d['cx'],d['cy'],np.array(d['T']),d['bozulma']) 
j=json.load(open('veri/masa_kalibrasyon/iki_kamera_20261223_190126_merceksiz.json'))['kameralar']['ust']; print(list(j))
def yaz(ad,h): h=np.array(h); print(f'{ad:26s} x',h[:,0].round(1),'y',h[:,1].round(1),'ort |.| %.1f'%np.linalg.norm(h,axis=1).mean())
import inspect
eski=None
for kk in ('T_robot_kamera','T'):
    if kk in j: K=np.array(j['K'],float); K=K if K.ndim==2 else np.array([[K[0],0,K[2]],[0,K[1],K[3]],[0,0,1]]); eski=geo.Kamera(K[0,0],K[1,1],K[0,2],K[1,2],np.array(j[kk]),j['bozulma'])
for ad,cam in (('eski (mercek 0)',eski),('simdiki',u0),('simdiki + yeni poz',C['ust'])):
    if cam is not None: yaz(ad,[geo.bilinen_yukseklikte(cam,*UK[n],182.6)[:2]-PK[n,:2] for n in range(6)])
def geri(x):
    from scipy.optimize import fsolve
    return [fsolve(lambda q:(proj(x,np.array([[*q,182.6]]))-UK[n]).ravel(),PK[n,:2])-PK[n,:2] for n in range(6)]
def bfit(ser,ad,sig):
    ser=list(range(6))+ser
    def f(p):
        x=x0.copy(); x[ser]=p; return np.r_[((proj(x,PB)-UB)/.25).ravel(),x[8:10]/sig,x[7]/.2,x[12]/.4]
    s=least_squares(f,x0[ser],x_scale='jac'); x=x0.copy(); x[ser]=s.x; cv=np.linalg.pinv(s.jac.T@s.jac); print(ad,'k1 %.3f+-%.3f'%(x[7],cv[ser.index(7),ser.index(7)]**.5),'k2 %.3f'%x[12],'merkez',x[3:6].round(1),'+-',np.sqrt(np.diag(cv))[3:6].round(1)); yaz(ad,geri(x)); return x
bfit([7],'yalniz dama k1',5); bfit([7,12],'yalniz dama k1+k2',5); bfit([7,8,9,12],'yalniz dama k1+k2+c',5)
# capraz sinama: bir kapagi disarida birak
def cv1(ser):
    r=[]
    for n in range(6):
        m=np.arange(6)!=n; sr=list(range(6))+ser
        def f(p):
            x=x0.copy(); x[sr]=p; return np.r_[((proj(x,PB)-UB)/.25).ravel(),((proj(x,PK[m])-UK[m])/.8).ravel(),x[8:10]/5]
        s=least_squares(f,x0[sr],x_scale='jac'); x=x0.copy(); x[sr]=s.x; r.append(geri(x)[n])
    return r
yaz('capraz k1+k2+c',cv1([7,8,9,12])); yaz('capraz k1+c',cv1([7,8,9]))
