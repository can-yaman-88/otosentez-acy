import sys; sys.path[:0]=['robot','kalibrasyon']
import cv2,numpy as np,kameralar as km,geometri as geo,masa_damalari as md
from scipy.optimize import least_squares
u,y,_=km.yukle(); cfg=md.oku()
g=cv2.imread(sys.argv[1]); H,W=g.shape[:2]; print(W,H)
r=md.damalari_bul(g,cfg); K=r['koseler']; print({a:len(v) for a,v in K.items()},r.get('sorunlar'))
P=np.vstack([md.kose_robot(cfg,a,[q[0] for q in v]) for a,v in K.items() if v]); U=np.vstack([np.array(v)[:,1:] for v in K.values() if v])
best=None
for f0 in (.7*max(H,W),.9*max(H,W)):
    M=np.array([[f0,0,W/2],[0,f0,H/2],[0,0,1.]]); ok,rv,tv=cv2.solvePnP(P,U,M,None); 
    def f(x): return (cv2.projectPoints(P,x[:3],x[3:6],np.array([[x[6],0,W/2],[0,x[6],H/2],[0,0,1.]]),np.array([x[7],0,0,0,0.]))[0].reshape(-1,2)-U).ravel()
    s=least_squares(f,np.r_[rv.ravel(),tv.ravel(),f0,0],x_scale='jac',loss='soft_l1',f_scale=3)
    if best is None or s.cost<best.cost: best=s
x=best.x; R,_=cv2.Rodrigues(x[:3]); C=-R.T@x[3:6]; e=np.linalg.norm(f(x).reshape(-1,2),axis=1)
print('hata px rms',np.sqrt((e**2).mean()).round(2),'f',x[6].round(0),'f/H',round(x[6]/H,3),'k1',x[7].round(3)); print('telefon robot xyz',C.round(0),'tabandan',round(np.hypot(C[0],C[1])),'masadan',round(C[2]+9.3),'bakis',R[2].round(2),'asagi egim',round(np.degrees(np.arcsin(-R[2][2])),1))
def px(q): return cv2.projectPoints(np.atleast_2d(np.array(q,float)),x[:3],x[3:6],np.array([[x[6],0,W/2],[0,x[6],H/2],[0,0,1.]]),np.array([x[7],0,0,0,0.]))[0].reshape(-1,2)
for n,q in {'SOL 1':(175,-319),'SOL 2':(260,-187),'SAG 1':(-46,-324),'SAG 2':(-174,-316),'birakma':(-213,-115)}.items():
    p=px([*q,182])[0]; ic=0<p[0]<W and 0<p[1]<H; t=px([*q,-9])[0]; print(n,'kapak',p.round(0),'taban',t.round(0),'karede',ic, 0<t[0]<W and 0<t[1]<H)
al=[px(md.kose_robot(cfg,a,np.arange(54))) for a in ('SAG','SOL')]; print('kose karede',[int(((q[:,0]>0)&(q[:,0]<W)&(q[:,1]>0)&(q[:,1]<H)).sum()) for q in al])
np.save('analiz/telefon_20261224/ara/tel.npy',np.r_[C,x])
