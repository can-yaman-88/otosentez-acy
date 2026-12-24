import sys,os; sys.path[:0]=['robot','kalibrasyon']; sys.path.append('analiz/telefon_20261224/betik')
import cv2,numpy as np,pickle,etiket,kameralar as km,geometri as geo
from uc3 import P1
from uc6 import kenar
D='analiz/telefon_20261224/tur1/'
C=pickle.load(open('analiz/telefon_20261224/ara/uc.pkl','rb')); u0,y0,_=km.yukle(); Z=182.6
print('tag',[k for k in etiket.etiketleri_bul(cv2.imread(D+'1_ust.jpg'))[0]])
S={}
for i,q in P1.items():
    t=[x for x in etiket.etiketleri_bul(cv2.imread(D+f'{i}_ust.jpg')) if x['id']==1][0]; k=np.array(t['koseler'] if 'koseler' in t else t['kose']).reshape(4,2)
    r={}
    for nm,cam in (('eski',u0),('yeni',C['ust'])):
        c=geo.bilinen_yukseklikte(cam,*t['merkez'],Z); K=np.array([geo.bilinen_yukseklikte(cam,*p,Z) for p in k]); d=(K[1]-K[0]+K[2]-K[3]); r[nm]=(c,np.degrees(np.arctan2(d[1],d[0])),np.mean([np.linalg.norm(K[j]-K[j-1]) for j in range(4)]))
    g={'yan':cv2.imread(D+f'{i}_yan.jpg'),'tel':cv2.imread(D+f'tel_{i}.jpg')}
    c=np.array([*r['yeni'][0][:2],182.4])
    for _ in range(6):
        A,b=[],[]
        for ad in ('yan','tel'):
            o,n,pm=kenar(C[ad],g[ad],c); ok=~np.isnan(o).any(1); A.append(n); b.append(np.median((o[ok,2]-o[ok,1])/2))
        c[:2]+=np.linalg.solve(np.array(A),b)
    S[i]=dict(kap=c[:2].copy(),eski=r['eski'][0][:2],yeni=r['yeni'][0][:2],yaw=r['yeni'][1],kenar=r['yeni'][2],A=np.array(A))
    print(i,'kapak',c[:2].round(1),'ust-eski',S[i]['eski'].round(1),'fark',(c[:2]-S[i]['eski']).round(2),'| yeni poz fark',(c[:2]-S[i]['yeni']).round(2),'yaw %.0f kenar %.2f'%(S[i]['yaw'],S[i]['kenar']),'ust px',np.round(t['merkez']))
pickle.dump(S,open('analiz/telefon_20261224/ara/S.pkl','wb'))
Y=np.array([S[i]['kap']-S[i]['yeni'] for i in S]); th=np.radians([S[i]['yaw'] for i in S]); X=np.array([S[i]['kap'] for i in S])
def dene(kol,ad):
    M=np.vstack([np.vstack([kol(X[j],th[j])]) for j in range(6)]); w,_,rk,_=np.linalg.lstsq(M,Y.ravel(),rcond=None); e=Y.ravel()-M@w
    print(ad,'par',w.round(4),'kalan rms %.2f'%np.sqrt((e**2).reshape(-1,2).sum(1).mean()))
rot=lambda t:np.array([[np.cos(t),-np.sin(t)],[np.sin(t),np.cos(t)]])
print('ham rms %.2f'%np.sqrt((Y**2).sum(1).mean()))
dene(lambda x,t:np.eye(2),'sabit')
dene(lambda x,t:rot(t),'etiket')
dene(lambda x,t:np.c_[np.eye(2),rot(t)],'sabit+etiket')
O=C['ust'].merkez[:2]
dene(lambda x,t:np.c_[np.eye(2),(x-O)/1000],'sabit+olcek')
dene(lambda x,t:np.c_[rot(t),(x-O)/1000],'etiket+olcek')
dene(lambda x,t:np.c_[np.eye(2),rot(t),(x-O)/1000],'hepsi')
