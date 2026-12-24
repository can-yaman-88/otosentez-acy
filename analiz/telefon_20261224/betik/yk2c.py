import sys,os; sys.path[:0]=['robot','kalibrasyon']; sys.path.append('analiz/telefon_20261224/betik')
import cv2,numpy as np,pickle,kameralar as km,geometri as geo,masa_damalari as md
from scipy.optimize import least_squares
u,_,_=km.yukle(); cfg=md.oku(); (R,)=pickle.load(open('analiz/telefon_20261224/ara/tur2.pkl','rb')); UK=np.array([r[0] for r in R]); PK=np.array([r[1] for r in R])
def dama(ds):
    t={}
    for d in ds:
        for i in range(1,7):
            for a,v in md.damalari_bul(cv2.imread(f'analiz/telefon_20261224/{d}/{i}_ust.jpg'),cfg)['koseler'].items():
                for q in v: t.setdefault((a,int(q[0])),[]).append(q[1:])
    ks=sorted(t); return np.vstack([md.kose_robot(cfg,a,[k]) for a,k in ks]),np.array([np.median(t[k],0) for k in ks])
def proj(x,P):
    K=np.array([[u.fx,0,u.cx+x[8]],[0,u.fy,u.cy+x[9]],[0,0,1.]]); return cv2.projectPoints(np.atleast_2d(P),x[:3],-cv2.Rodrigues(x[:3])[0]@x[3:6],K,np.array([x[6],x[7],0,0,0.]))[0].reshape(-1,2)
x0=np.r_[cv2.Rodrigues(u.T[:3,:3].T)[0].ravel(),u.merkez,u.bozulma[0],0,0,0]
def geri(x): return np.array([least_squares(lambda q:(proj(x,[*q,PK[n,2]])-UK[n]).ravel(),PK[n,:2]).x-PK[n,:2] for n in range(6)])
def yaz(ad,x,PB,UB):
    h=geri(x); print(f'{ad:22s} dama {np.sqrt(((proj(x,PB)-UB)**2).sum(1).mean()):.2f}px k1 {x[6]:.3f} k2 {x[7]:.3f} merkez {x[3:6].round(1)} x',h[:,0].round(1),'y',h[:,1].round(1),'ort %.2f'%np.linalg.norm(h,axis=1).mean(),'max %.1f'%np.linalg.norm(h,axis=1).max())
for ds in (['tur2'],['tur1'],['tur1','tur2']):
    PB,UB=dama(ds); print(ds,len(PB)); yaz('simdiki',x0,PB,UB)
    for ser,ad in (([6],'k1'),([6,7],'k1+k2'),([6,7,8,9],'k1+k2+c')):
        s_=list(range(6))+ser
        def f(p):
            x=x0.copy(); x[s_]=p; return np.r_[((proj(x,PB)-UB)/.25).ravel(),x[8:10]/5,x[6]/.2,x[7]/.4]
        s=least_squares(f,x0[s_],x_scale='jac'); x=x0.copy(); x[s_]=s.x; yaz(ad,x,PB,UB)
