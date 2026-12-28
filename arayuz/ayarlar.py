# -*- coding: utf-8 -*-
"""Kalibrasyon dosyalarinin yedegi, eskisine donme ve ogrenilen duzeltmenin sifirlanmasi. Kola ve kameraya dokunmaz.

iki_kamera.json ile masa_damalari.json birlikte cozulur (coz), bu yuzden hep birlikte yedeklenir ve geri konur.
"""
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

CIFT = ("iki_kamera.json", "masa_damalari.json")
OTEKI = ("masa_dokunuslar.json", "yaw_isareti.json", "duzeltme.json")
EN_AZ_DOKUNUS = 6        # masa_kalibre.coz bundan azini reddeder


class Ayarlar:
    def __init__(self, kok):
        self.kal = Path(kok) / "kalibrasyon"
        self.kok = Path(kok)
        self.yedek = self.kal / "yedek"

    # ---- yardimcilar ----
    @staticmethod
    def _iz(icerikler):
        h = hashlib.sha1()
        for b in icerikler:
            h.update(b.replace(b"\r\n", b"\n") + b"\0")
        return h.hexdigest()[:12]

    def _oku_cift(self, kl):
        try:
            return [(Path(kl) / a).read_bytes() for a in CIFT]
        except OSError:
            return None

    @staticmethod
    def _yaz(yol, veri):
        """Yarim dosya kalmasin: once yanina yaz, sonra yer degistir. OneDrive dosyayi tutuyorsa birkac kez dener."""
        g = Path(str(yol) + ".yeni")
        g.write_bytes(veri)
        for k in range(5):
            try:
                return os.replace(str(g), str(yol))
            except OSError:
                if k == 4:
                    g.unlink()
                    raise
                time.sleep(0.3)

    def _json(self, ad):
        try:
            return json.loads((self.kal / ad).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    # ---- yedek ----
    def yedekle(self, neden):
        """Butun kalibrasyon dosyalarini yedekler; ayni icerik zaten yedekliyse yenisini acmaz. Yedek klasoru ya da None."""
        simdi = {a: (self.kal / a).read_bytes() for a in CIFT + OTEKI if (self.kal / a).exists()}
        if not simdi:
            return None
        iz = self._iz([simdi[a] for a in sorted(simdi)])
        for k in sorted(self.yedek.glob("*/bilgi.json"), reverse=True):
            if json.loads(k.read_text(encoding="utf-8")).get("iz") == iz:
                return k.parent
        ad = time.strftime("%Y%m%d_%H%M%S")
        kl, i = self.yedek / ad, 1
        while kl.exists():
            i += 1
            kl = self.yedek / "{}_{}".format(ad, i)
        kl.mkdir(parents=True)
        for a, b in simdi.items():
            (kl / a).write_bytes(b)
        (kl / "bilgi.json").write_text(json.dumps({"neden": neden, "iz": iz, "zaman": time.strftime("%Y-%m-%d %H:%M:%S")},
                                                  ensure_ascii=False), encoding="utf-8")
        return kl

    def _git_surumleri(self):
        """Depoda kayitli eski kalibrasyon ciftleri: [(commit, [bayt, bayt])]. git yoksa []."""
        def git(*a):
            r = subprocess.run(["git", "-C", str(self.kok)] + list(a), capture_output=True, timeout=10)
            return r.stdout if r.returncode == 0 else None
        try:
            cik = git("log", "--format=%h", "-n", "20", "--", "kalibrasyon/" + CIFT[0])
            out = []
            for c in (cik or b"").decode().split():
                cift = [git("show", "{}:kalibrasyon/{}".format(c, a)) for a in CIFT]
                if all(cift):
                    out.append((c, cift))
            return out
        except (OSError, subprocess.SubprocessError):
            return []

    def _adaylar(self):
        """{iz: (tarih, bayt cifti)}; once kullanilan, sonra yedekler, sonra depodakiler."""
        out = {}
        for cift in ([self._oku_cift(self.kal)] + [self._oku_cift(k) for k in sorted(self.yedek.glob("*"), reverse=True)]
                     + [c for _, c in self._git_surumleri()]):
            if not cift:
                continue
            try:
                k = json.loads(cift[0].decode("utf-8"))
                json.loads(cift[1].decode("utf-8"))
            except ValueError:
                continue
            if "kameralar" in k:
                out.setdefault(self._iz(cift), (k.get("tarih", ""), cift))
        return out

    # ---- ekranin gordugu ----
    def liste(self):
        simdi = self._oku_cift(self.kal)
        iz = self._iz(simdi) if simdi else None
        ad = self._adaylar()
        s = sorted(({"id": i, "tarih": t, "kullanilan": i == iz} for i, (t, _) in ad.items()), key=lambda x: x["tarih"], reverse=True)
        m = self._json("ust_mercek.json")
        return {"ayarlar": s, "duzeltme": self.duzeltme(), "mercek": m.get("tarih") if m else None}

    def duzeltme(self):
        d = self._json("duzeltme.json") or {}
        return [float(d.get(k, 0.0)) for k in ("dx", "dy", "dz")]

    def don(self, kimlik):
        """Eski ayari geri koyar; kullanilan once yedeklenir."""
        ad = self._adaylar()
        if kimlik not in ad:
            raise ValueError("Bu ayar bulunamadı.")
        self.yedekle("eski ayara donmeden once")
        simdi = self._oku_cift(self.kal)
        try:
            for a, b in zip(CIFT, ad[kimlik][1]):
                self._yaz(self.kal / a, b)
        except OSError:                              # ikisi birbirine uymaz halde kalmasin
            for a, b in zip(CIFT, simdi or []):
                self._yaz(self.kal / a, b)
            raise

    def duzeltme_sifirla(self):
        """Denemelerden ogrenilen duzeltmeyi sifirlar; gecmisi ve yedegi kalir."""
        d = self._json("duzeltme.json")
        if not d:
            return
        self.yedekle("duzeltme sifirlanmadan once")
        eski = self.duzeltme()
        d["gecmis"] = list(d.get("gecmis", []))[-49:] + [
            {"zaman": time.strftime("%Y-%m-%d %H:%M:%S"), "olcum": [0.0, 0.0, 0.0], "eklenen": [round(-v, 2) for v in eski],
             "kaynak": "ekrandan sıfırlandı"}]
        d.update(dx=0.0, dy=0.0, dz=0.0)
        self._yaz(self.kal / "duzeltme.json", json.dumps(d, ensure_ascii=False, indent=1).encode("utf-8"))

    def dokunus(self):
        return self._json("masa_dokunuslar.json") or {}

    def yarim_dokunusu_geri_al(self, yedek):
        """Dokunus yarida kaldiysa (coz'un kabul etmeyecegi kadar az kose) onceki kaydi geri koyar. True = geri konuldu."""
        if len(self.dokunus().get("dokunuslar") or []) >= EN_AZ_DOKUNUS or yedek is None:
            return False
        eski = Path(yedek) / "masa_dokunuslar.json"
        if not eski.exists() or eski.read_bytes() == (self.kal / "masa_dokunuslar.json").read_bytes():
            return False
        self._yaz(self.kal / "masa_dokunuslar.json", eski.read_bytes())
        return True
