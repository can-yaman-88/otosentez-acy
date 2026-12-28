# -*- coding: utf-8 -*-
"""Kolsuz ve kamerasiz deneme: ekran, tests/sahte_dunya.py'deki sahte kol ve cizilmis kamera goruntuleriyle calisir.

  py -3.12 arayuz/ac.py --sahte

Gercek kola hicbir sey gonderilmez: xarm paketi yuklenmeden yerine sahte kol konur. Program kendi kopyasinda calisir
(gecici klasor), yani gercek kalibrasyon ve deneme kayitlari degismez. Sahte kol gercek hizda oynar ve Durdur'a uyar.
"""
import json
import os
import shutil
import sys
import tempfile
import time
import types
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
YERLER = ((60.0, -280.0), (174.7, -319.3), (-45.7, -324.0), (209.9, -212.5), (-174.0, -316.0))
KAPAK_Z = 182.4


def kopya(kok=KOK, hiz=1.0):
    """Gerekli dosyalarin gecici kopyasi. Doner: (yeni kok, alt surecin ortam degiskenleri)."""
    y = Path(tempfile.mkdtemp(prefix="robot_kol_sahte_"))
    for kl, desen in (("robot", "*.py"), ("kalibrasyon", "*.py"), ("kalibrasyon", "*.json"), ("tests", "*.py"), ("arayuz", "*.py"),
                      ("veri", "kap_katalogu.json")):
        (y / kl).mkdir(exist_ok=True)
        for p in (Path(kok) / kl).glob(desen):
            shutil.copy2(str(p), str(y / kl / p.name))
    g = y / "arayuz" / "gecici"
    g.mkdir()
    for ad in ("iki_kamera.json", "masa_damalari.json"):         # sahte dunyanin gercegi: kalibrasyon degisse de ayni kalir
        shutil.copy2(str(y / "kalibrasyon" / ad), str(g / ("sahte_" + ad)))
    return y, {"ARAYUZ_SAHTE": str(hiz), "BEHER_TASI_LOG": str(g / "beher_tasi.log")}


def _durum_yolu():
    return KOK / "arayuz" / "gecici" / "sahte_durum.json"


def _dunya_sinifi(hizli):
    from sahte_dunya import SahteDunya

    class EkranDunyasi(SahteDunya):
        """Yerini ve siseyi dosyada tutar (her is ayri surec), hareketi zamana yayar, state=4 gelince yolda durur."""
        carpma_z = None                                          # test: sise tutulurken bu yukseklikten sonra carpisma

        def kaydet(self):
            d = {"kapak": [float(v) for v in self.kapak], "konum": [float(v) for v in self._konum], "eklem": [float(v) for v in self.eklem],
                 "kapali": self.kapali, "tutuyor": bool(self.tutuyor), "kg": self.tcp_load[0], "carpma_z": self.carpma_z, "yer": self.yer}
            p = _durum_yolu()
            g = p.with_suffix(".yeni")
            g.write_text(json.dumps(d), encoding="utf-8")
            os.replace(str(g), str(p))

        def yukle(self):
            self.yer = 0
            try:
                d = json.loads(_durum_yolu().read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return
            import numpy as np
            self.kapak, self._konum, self.eklem = np.array(d["kapak"]), list(d["konum"]), list(d["eklem"])
            self.kapali, self.tutuyor, self.carpma_z, self.yer = d["kapali"], d["tutuyor"], d.get("carpma_z"), d.get("yer", 0)
            self.tcp_load = [d["kg"], self.tcp_load[1]]

        def set_state(self, s):
            super().set_state(s)
            if s == 4:
                for cb in self._durum_cb:
                    cb({"state": 4})
            return 0

        def set_position(self, x=None, y=None, z=None, yaw=None, speed=None, **kw):
            if self._only_check_type:
                return super().set_position(x=x, y=y, z=z, yaw=yaw, speed=speed, **kw)
            if self.state >= 4:
                return 9
            a = list(self._konum)
            yaw = a[5] if yaw is None else yaw
            don = (yaw - a[5] + 180.0) % 360.0 - 180.0
            boy = sum((p - q) ** 2 for p, q in zip(a[:3], (x, y, z))) ** 0.5
            sure = max(boy / max(speed or 50.0, 1.0), abs(don) / 90.0) / hizli
            t0 = time.time()
            while True:
                f = 1.0 if sure <= 0 else min(1.0, (time.time() - t0) / sure)
                yer = [p + (q - p) * f for p, q in zip(a[:3], (x, y, z))]
                if self.state >= 4 or (self.tutuyor and self.carpma_z and yer[2] > self.carpma_z):
                    super().set_position(x=yer[0], y=yer[1], z=yer[2], yaw=a[5] + don * f)
                    if self.state < 4:
                        self.hata_ver(31)
                    self.kaydet()
                    return 9
                if f >= 1.0:
                    break
                time.sleep(0.01)
            kod = super().set_position(x=x, y=y, z=z, yaw=yaw, speed=speed, **kw)
            self.kaydet()
            return kod

        def close_lite6_gripper(self):
            r = super().close_lite6_gripper()
            self.kaydet()
            return r

        def open_lite6_gripper(self):
            r = super().open_lite6_gripper()
            self.kaydet()
            return r

        def set_tcp_load(self, kg, cg):
            r = super().set_tcp_load(kg, cg)
            self.tcp_load = [kg, cg]
            self.kaydet()
            return r

    return EkranDunyasi


def kur():
    """Alt surecte: kol ve kameralar yerine sahteleri. kos.py betikleri yuklemeden once cagirir."""
    sys.path.insert(0, str(KOK / "tests"))
    import beher_tasi as bt
    import kameralar as km
    import masa_damalari as md
    hizli = float(os.environ["ARAYUZ_SAHTE"])
    g = KOK / "arayuz" / "gecici"
    ust, yan, _ = km.yukle(g / "sahte_iki_kamera.json")
    cfg = md.oku(g / "sahte_masa_damalari.json")
    w = _dunya_sinifi(hizli)(cfg, ust, yan, YERLER[0] + (KAPAK_Z,), parmak_gorunur=True)
    w.yukle()
    if sys.argv[1] == "plan" and not w.tutuyor and w.kapali is False and _tasinmis(w):
        w.yer = (w.yer + 1) % len(YERLER)                        # biri siseyi yeni bir yere koydu
        w.kapak[:] = YERLER[w.yer] + (KAPAK_Z,)
    w.kaydet()
    xarm, sarici = types.ModuleType("xarm"), types.ModuleType("xarm.wrapper")
    sarici.XArmAPI = lambda *a, **k: w
    xarm.wrapper = sarici
    sys.modules["xarm"], sys.modules["xarm.wrapper"] = xarm, sarici
    km.ust_kare = lambda *a, **k: w.kareler()["ust"]
    km.yan_kare = lambda *a, **k: w.yan_kare()
    km.kareler = lambda *a, **k: w.kareler()
    gercek = time.sleep
    bt.time = types.SimpleNamespace(sleep=lambda s: gercek(s / hizli), strftime=time.strftime, time=time.time, monotonic=time.monotonic)
    print("SAHTE KOL: gerçek kola ve kameralara bağlanılmadı.")


def _tasinmis(w):
    return all(abs(w.kapak[0] - x) + abs(w.kapak[1] - y) > 20.0 for x, y in YERLER)
