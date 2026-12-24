import sys; sys.path[:0]=['robot','kalibrasyon']
import cv2,numpy as np,kameralar as km,sise_bul as sb,masa_damalari as md,geometri as geo,etiket
from scipy.optimize import least_squares
D='analiz/telefon_20261224/tur1/'
u,y,_=km.yukle(); cfg=md.oku(); kat=km.katalog() if hasattr(km,'katalog') else etiket.katalog_oku()
def havuz(ad):
    top={}
    for i in range(1,7):
        for a,v in md.damalari_bul(cv2.imread(D+f'{ad}.jpg'.replace('#',str(i))),cfg)['koseler'].items():
            for q in v: top.setdefault((a,int(q[0])),[]).append(q[1:])
    ks=sorted(top); P=np.vstack([md.kose_robot(cfg,a,[k]) for a,k in ks]); U=np.array([np.median(top[k],0) for k in ks])
    return ks,P,U
def kam(x,W,H,cx,cy,ic):  # x: rv, C, [f,k1,(cx,cy)]
    f,k1=(x[6],x[7]) if ic is None else (None,ic.bozulma[0])
    if ic is None:
        c=(W/2+x[8],H/2+x[9]) if len(x)>8 else (W/2,H/2)
        return geo.Kamera(f,f,*c,geo.donusum(cv2.Rodrigues(x[:3])[0],x[3:6]),[k1,0,0,0,0],W,H)
    return geo.Kamera(ic.fx,ic.fy,ic.cx,ic.cy,geo.donusum(cv2.Rodrigues(x[:3])[0],x[3:6]),ic.bozulma,W,H)
def coz(P,U,x0,W,H,ic=None):
    def f(x):
        r=(kam(x,W,H,0,0,ic).izdusum(P)-U).ravel()
        return np.r_[r,x[8:10]/15] if len(x)>8 else r
    s=least_squares(f,x0,x_scale='jac',loss='soft_l1',f_scale=1.5); return s.x,(kam(s.x,W,H,0,0,ic).izdusum(P)-U)
out={}
for ad,k in (('ust',u),('yan',y)):
    ks,P,U=havuz('#_'+ad); x0=np.r_[cv2.Rodrigues(k.T[:3,:3])[0].ravel(),k.merkez]
    x,e=coz(P,U,x0,k.genislik,k.yukseklik,k); K=kam(x,k.genislik,k.yukseklik,0,0,k); out[ad]=K
    print(ad,len(P),'eski rms',round(float(np.sqrt(((k.izdusum(P)-U)**2).sum(1).mean())),2),'yeni',round(float(np.sqrt((e**2).sum(1).mean())),2),'merkez',k.merkez.round(1),'->',K.merkez.round(1),'don',np.degrees(np.linalg.norm(cv2.Rodrigues(K.T[:3,:3].T@k.T[:3,:3])[0])).round(3))
ks,P,U=havuz('tel_#'); t=np.load('analiz/telefon_20261224/ara/tel.npy'); R=cv2.Rodrigues(t[3:6])[0].T
for ek in ([],[0,0]):
    x,e=coz(P,U,np.r_[cv2.Rodrigues(R)[0].ravel(),371,-627,217,1803,.045,ek],2576,1450); K=kam(x,2576,1450,0,0,None)
    print('tel',len(P),'rms',round(float(np.sqrt((e**2).sum(1).mean())),2),'merkez',K.merkez.round(1),x[6:].round(3))
    for a in ('SAG','SOL'):
        m=np.array([q[0]==a for q in ks]); print('   ',a,m.sum(),'med',np.median(e[m],0).round(2),'rms',round(float(np.sqrt((e[m]**2).sum(1).mean())),2))
    out['tel' if ek else 'tel0']=K
import pickle; pickle.dump(out,open('analiz/telefon_20261224/ara/uc.pkl','wb'))
np.save('analiz/telefon_20261224/ara/tel_e.npy',np.c_[P,U,e])
