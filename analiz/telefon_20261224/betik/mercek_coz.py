"""Üst kameranın merceğini (k1, k2, k3) damalar ve yeri telefonla ölçülen kapaklarla çözer. KOL HAREKET ETMEZ.

  python analiz/telefon_20261224/betik/mercek_coz.py            yalnız yazdırır
  python analiz/telefon_20261224/betik/mercek_coz.py --yaz      kalibrasyon/ust_mercek.json'u yazar
Sonra: python kalibrasyon/masa_kalibre.py coz, ardından yenile.

Neden kapaklar da var: damalar görüntü merkezinden en çok ~0,5 yarıçapı görüyor, bırakma köşesi ~0,6'da.
Yalnız damalarla bulunan mercek orada ~5 mm şaşıyor.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import least_squares

BU = Path(__file__).resolve().parents[1]
KOK = BU.parents[1]
sys.path.insert(0, str(KOK / "robot"))
import geometri as geo                                             # noqa: E402
import kameralar as km                                             # noqa: E402
import masa_damalari as md                                         # noqa: E402

DAMA_PX, KAPAK_PX = 0.2, 1.2                    # köşe ve kapak ölçümünün belirsizliği (1,2 px ~ 0,8 mm)
SIGMA_K = np.array([0.2, 0.4, 0.6])             # öncül: mercek düzdür (0) +- bu


def main():
    u0, (ust, _, _) = geo.Kamera.ust_kamera_json(), km.yukle()
    veri, cfg = json.loads((BU / "mercek_noktalari.json").read_text(encoding="utf-8")), md.oku()
    D = {a: np.array(w) for a, w in veri["dama_koseleri"].items()}
    PB = np.vstack([md.kose_robot(cfg, a, w[:, 0].astype(int)) for a, w in D.items()])
    UB = np.vstack([w[:, 1:] for w in D.values()])
    PK, UK = (np.array([k[a] for k in veri["kapaklar"]], float) for a in ("xyz", "px"))
    K = np.array([[u0.fx, 0, u0.cx], [0, u0.fy, u0.cy], [0, 0, 1.0]])

    def izdusum(x, P):
        t = -cv2.Rodrigues(x[:3])[0] @ x[3:6]
        return cv2.projectPoints(P, x[:3], t, K, np.array([x[6], x[7], 0, 0, x[8]]))[0].reshape(-1, 2)

    def kalan(x):
        return np.concatenate([((izdusum(x, PB) - UB) / DAMA_PX).ravel(), ((izdusum(x, PK) - UK) / KAPAK_PX).ravel(),
                               x[6:9] / SIGMA_K])

    x0 = np.r_[cv2.Rodrigues(ust.T[:3, :3].T)[0].ravel(), ust.merkez, 0, 0, 0]
    x = least_squares(kalan, x0, x_scale="jac").x
    b = [round(float(x[6]), 4), round(float(x[7]), 4), 0.0, 0.0, round(float(x[8]), 4)]
    print("k1 {:+.4f}, k2 {:+.4f}, k3 {:+.4f}; damalar {:.2f} px".format(
        b[0], b[1], b[4], np.sqrt(((izdusum(x, PB) - UB) ** 2).sum(1).mean())))
    for k, p, px in zip(veri["kapaklar"], PK, UK):
        J = np.column_stack([izdusum(x, (p + d)[None])[0] - izdusum(x, p[None])[0] for d in np.eye(3)[:2]])
        print("  {:4s} ({:6.1f}, {:6.1f})  fark {} mm".format(
            k["ad"], *p[:2], np.linalg.solve(J, px - izdusum(x, p[None])[0]).round(1)))
    if "--yaz" in sys.argv[1:]:
        md.UST_MERCEK_JSON.write_text(json.dumps({
            "bozulma": b, "sira": "k1, k2, p1, p2, k3", "tarih": "2026-12-24", "kamera": "RealSense D435i 244222075034, 1920x1080 renk",
            "kaynak": "iki masa daması + telefonla ölçülen 14 kapak; analiz/telefon_20261224/betik/mercek_coz.py",
            "not": "Mercek kameranın malıdır, kamera yerinden oynasa da değişmez. Kamera değişirse bu dosya silinir."},
            ensure_ascii=False, indent=1), encoding="utf-8")
        print("Yazıldı:", md.UST_MERCEK_JSON)


if __name__ == "__main__":
    main()
