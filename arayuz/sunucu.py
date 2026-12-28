# -*- coding: utf-8 -*-
"""Robot kol ekraninin sunucusu: yalniz bu bilgisayarda (127.0.0.1), yalniz standart kutuphane.

Isleri arayuz/kos.py ile ayri surecte baslatir (ayni anda tek is), ciktisini toplar, ekrana JSON olarak verir.
Kol ancak bakis (plan) gectikten sonra, ayni degerlerle baslatilabilir; bu kural burada, sunucudadir.

Baska bir web sayfasi kolu oynatamasin: istek 127.0.0.1 adina gelmeli (Host), POST'lar bu sayfadan gelmeli (Origin)
ve sayfaya her acilista gomulen anahtari tasimali.
"""
import json
import mimetypes
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

BURASI = Path(__file__).resolve().parent
KOK = BURASI.parent
for _y in ("robot", "kalibrasyon", "arayuz"):
    if str(KOK / _y) not in sys.path:
        sys.path.insert(0, str(KOK / _y))

import baslangic as bas  # noqa: E402
import gecmis  # noqa: E402
import guvenlik as gv  # noqa: E402
import kayit  # noqa: E402
import kos  # noqa: E402
from ayarlar import Ayarlar  # noqa: E402

PORT = 8765
DURDURMA_BEKLE = 8.0       # s: durdurulan is bu kadar surede bitmezse ikinci basista surec kapatilir
AN_ADI = {"once": "Önce", "sonra": "Sonra", "yaklasma": "Yaklaştı", "kavra_once": "Kapanmadan önce", "kapali": "Kavradı",
          "kaldirma_sonrasi": "Kaldırdı", "plan": "Bakış", "tara": "Tarama", "yenile": "Tarama", "denetle": "Denetim",
          "yaw-90": "Bilek −90°", "yaw45": "Bilek 45°", "ekran": "Başlangıçta"}
IKI_KAMERALI = ("once", "sonra", "plan", "tara", "yenile", "denetle", "yaw-90", "yaw45", "ekran")
SONUC_SEC = {"tasindi": ("basari", "taşındı"), "devrildi": ("kayma", "şişe devrildi"), "kaydi": ("kayma", "şişe kaydı"),
             "tutamadi": ("iska", "tutamadı")}
PIKSEL_SINIR = {"coz": (1.0, 1.5), "yenile": (1.0, 1.5), "denetle": (3.0, 3.0)}
DOKUNUS_SINIR = 1.5
KAL_ADIMLARI = ("tara", "tara2", "dokun", "coz", "denetle", "bilek", "yenile")
# Ekranda gosterilmeyen satirlar: preflight'in her durak icin yazdigi "ok" ve planin durak tablosu (dosyada durur)
_ONKONTROL_SATIRI = re.compile(r"^\[[\d:]+\]   ok  |^  \w+ +x= *-?[\d.]+ y=")


class Hata(Exception):
    """Ekranda gosterilecek, beklenen bir ret."""


def tr(v, n=1):
    return gecmis.tr(v, n)


def sade_sebep(s):
    """Betigin operatore yazdigi sebepten komut satiri tarifini ayiklar."""
    s = re.sub(r"\s*(\.|,|;)?\s*(Tutucuya bakın|Önce tutucuya bakın|Bakın|Önce kalemi çıkarın|Önce|kalemi çıkarıp)[^.]*:\s*python .*$", "", str(s or "").strip())
    s = re.sub(r"\s*\(?python [^)]*\)?$", "", s).strip(" ;:,")
    s = s.replace("ekrandan durduruldu", "siz durdurdunuz")
    return (s[:1].upper() + s[1:] + ("" if s.endswith((".", "!", "?")) else ".")) if s else ""


def durma_sebebi(s):
    """Kol yolda durunca ekranda gorunen tek cumle (+ sise tutucudaysa bir cumle daha)."""
    s = str(s or "")
    tuttu = " Şişe tutucuda olabilir." if "tutuluyor olabilir" in s or "tutuyor olabilir" in s else ""
    kod = re.search(r"(?:kod|hatasi|hatası) (\d+)", s)
    if "kod 31" in s or "hatasi 31" in s:
        ana = "Kol bir yere değdi ya da bastırdı."
    elif "kod 35" in s or "hatasi 35" in s:
        ana = "Kol güvenlik sınırına geldi."
    elif "acil durdurma veya baska program" in s or "hatasi 2:" in s:
        ana = "Acil durdurmaya basıldı."
    elif kod and "kontrolcu hatasi" in s:
        ana = "Kontrolcü hatası {}.".format(kod.group(1))
    else:
        return sade_sebep(re.sub(r"; ?(tutucu [^;]*; ?)?kol olduğu yerde durdu", "", s))
    return ana + tuttu


class Akis:
    """Bir sayfanin fotograf seridi ve gunlugu. no degisince ekran bastan cizer."""
    say = 0

    def __init__(self):
        Akis.say += 1
        self.no, self.satirlar, self.fotolar = Akis.say, [], []

    def ver(self, no, s, f):
        if no != self.no:
            s = f = 0
        return {"no": self.no, "s": s, "f": f, "satirlar": self.satirlar[s:s + 400], "fotolar": self.fotolar[f:]}


class Is:
    """Calisan tek is (alt surec)."""

    def __init__(self, ad, param, adim=None):
        self.ad, self.param, self.adim = ad, param, adim
        self.t0 = time.time()
        self.surec = None
        self.dur_t = None
        self.durdurulamadi = False
        self.kod = None
        self.hepsi = []                 # butun satirlar (dosyaya)
        self.denemeler = []             # [(klasor, ilk satirin sirasi)]
        self.v = {}                     # son olaylar: bulma, denetim, yol, basa, ozet, kayit, rapor, ...
        self.asama = 0
        self.hareket = None             # (nereden, nereye, sure, t0)
        self.yer = list(bas.TCP)
        self.soru = None                # {"tur": "el"/"yon", ...}
        self.soru_no = 0
        self.not_ = ""
        self.kose = None
        self.son_satir = ""
        self.bitti_t = None
        self.yedek = None

    @property
    def oynatir(self):
        return self.ad in kos.KOLU_OYNATAN


class Durum:
    def __init__(self, kok=KOK, ortam=None, ek_denemeler=(), baslat=None):
        self.kok = Path(kok)
        self.ortam = dict(ortam or {})
        self.kilit = threading.RLock()
        self.gecici = self.kok / "arayuz" / "gecici"
        self.ayar = Ayarlar(self.kok)
        self.deneme_kokleri = [self.kok / "veri" / "denemeler"] + [Path(k) / "veri" / "denemeler" for k in ek_denemeler]
        self.kosu_kokleri = [self.kok / "robot" / "kayitlar"] + [Path(k) / "robot" / "kayitlar" for k in ek_denemeler]
        self.kokler = [self.kok] + [Path(k) for k in ek_denemeler]
        self.is_ = None
        self.asama = "hazir"            # hazir, bakiyor, tamam, red, calisiyor, bitti
        self.param = None
        self.plan = {}
        self.sonuc = None
        self.akis = {"deneme": Akis(), "kalibrasyon": Akis()}
        self.ust_foto = None
        self.kal = {}                   # adim -> {durum, ozet, son, not, foto, koseler}
        self.kol = None                 # {"sebep"}: kol yolda durdu, kendiliginden oynamaz
        self.yer = list(bas.TCP)        # ucun en son bilinen yeri (yalniz cizim icin)
        self.surum = 0                  # eski denemeler ya da ayarlar degisti
        self._baslat = baslat or self._surec_ac
        self.temizle()

    # ---- dosyalar -----------------------------------------------------------
    def temizle(self):
        """Gecici fotograf ve gunluklerin eskilerini siler (yalniz arayuz/gecici)."""
        for ad, kac in (("bakis", 120), ("kucuk", 400), ("isler", 200)):
            for p in sorted((self.gecici / ad).glob("*.*"), key=lambda p: p.stat().st_mtime, reverse=True)[kac:]:
                try:
                    p.unlink()
                except OSError:
                    pass

    def foto_adresi(self, yol):
        """Diskteki dosya -> ekranin isteyecegi adres (kok sirasi:goreli yol) ya da None."""
        yol = Path(yol)
        if not yol.exists():
            return None
        for i, k in enumerate(self.kokler):
            try:
                return "{}:{}".format(i, yol.relative_to(k).as_posix())
            except ValueError:
                continue
        return None

    def foto_dosyasi(self, adres):
        """foto_adresi'nin tersi; yalniz fotograf klasorlerindeki resimler verilir."""
        m = re.match(r"^(\d+):(.+)$", adres or "")
        if not m or int(m.group(1)) >= len(self.kokler):
            return None
        kok = self.kokler[int(m.group(1))].resolve()
        p = (kok / m.group(2)).resolve()
        izinli = [kok / "veri" / "denemeler", kok / "robot" / "adim_kayit", kok / "arayuz" / "gecici" / "bakis"]
        if p.suffix.lower() not in (".png", ".jpg", ".jpeg") or not any(i.resolve() in p.parents for i in izinli) or not p.is_file():
            return None
        return p

    def kucuk(self, p, en):
        """Kucultulmus JPEG (onbellekli). cv2 yoksa ya da olmazsa dosyanin kendisi."""
        try:
            import hashlib
            import cv2
            import numpy as np
            st = p.stat()
            h = hashlib.sha1("{}|{}|{}|{}".format(p, st.st_mtime_ns, st.st_size, en).encode("utf-8")).hexdigest()[:20]
            hedef = self.gecici / "kucuk" / (h + ".jpg")
            if not hedef.exists():
                img = cv2.imdecode(np.frombuffer(p.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
                if img is None or img.shape[1] <= en:
                    return p
                img = cv2.resize(img, (en, round(img.shape[0] * en / img.shape[1])), interpolation=cv2.INTER_AREA)
                ok, b = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 82])
                if not ok:
                    return p
                hedef.parent.mkdir(parents=True, exist_ok=True)
                g = hedef.with_suffix(".{}.yeni".format(threading.get_ident()))
                g.write_bytes(b.tobytes())
                os.replace(str(g), str(hedef))
            return hedef
        except Exception:
            return p

    # ---- is baslatma ------------------------------------------------------------
    def _surec_ac(self, ad, param):
        ortam = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", **self.ortam)
        # Kendi (gorunmeyen) konsoluyla: ac.py'nin penceresi kapatilinca Windows bu sureci de oldurmesin; boru kapanir, kos.py kolu durdurur
        ek = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {"start_new_session": True}
        return subprocess.Popen([sys.executable, "-u", str(self.kok / "arayuz" / "kos.py"), ad, json.dumps(param)],
                                cwd=str(self.kok), env=ortam, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, **ek)

    def basla(self, ad, param, adim=None):
        """Kilit alinmisken cagrilir."""
        if self.is_ is not None:
            raise Hata("Başka bir iş sürüyor.")
        i = Is(ad, param, adim)
        i.yer = list(self.yer)
        i.surec = self._baslat(ad, param)
        self.is_ = i
        threading.Thread(target=self._oku, args=(i,), daemon=True).start()
        return i

    def _oku(self, i):
        for ham in i.surec.stdout:
            s = ham.decode("utf-8", "replace").rstrip("\r\n")
            with self.kilit:
                try:
                    if s.startswith(kos.ISARET + "{"):
                        self._olay(i, json.loads(s[len(kos.ISARET):]))
                    elif s.strip():
                        self._satir(i, s)
                except Exception as e:           # ekranin hatasi kolun isini etkilemesin
                    i.hepsi.append("[ekran] olay islenemedi: {}: {}".format(type(e).__name__, e))
        kod = i.surec.wait()
        with self.kilit:
            i.kod = i.v.get("bitti", {}).get("kod", kod if kod else 1)
            try:
                self._yaz_cikti(i)
            finally:
                try:
                    if i.hareket:
                        a, b, sure, t0 = i.hareket
                        f = min(1.0, ((i.dur_t or i.bitti_t or time.time()) - t0) / sure) if sure > 0 else 1.0
                        self.yer = [p + (q - p) * max(f, 0.0) for p, q in zip(a, b)]
                    self._bitti(i)
                finally:
                    self.is_ = None
                    self.surum += 1

    def _yaz_cikti(self, i):
        """Programin ciktisi: isler klasorune ve denemeyse denemenin kendi klasorune."""
        try:
            kl = self.gecici / "isler"
            kl.mkdir(parents=True, exist_ok=True)
            (kl / "{}_{}.txt".format(time.strftime("%Y%m%d_%H%M%S", time.localtime(i.t0)), i.ad)).write_text("\n".join(i.hepsi), encoding="utf-8")
            for n, (klasor, ilk) in enumerate(i.denemeler):
                son = i.denemeler[n + 1][1] if n + 1 < len(i.denemeler) else len(i.hepsi)
                p = self.kok / klasor
                if (p / "deneme.json").exists():
                    satir = [s for s in i.hepsi[0 if n == 0 else ilk:son] if s.strip() and not _ONKONTROL_SATIRI.match(s)]
                    (p / "cikti.txt").write_text("\n".join(satir), encoding="utf-8")
        except OSError as e:
            i.hepsi.append("[ekran] çıktı yazılamadı: {}".format(e))

    # ---- isten gelen olaylar ---------------------------------------------------------
    def _akis(self, i):
        return self.akis["kalibrasyon" if i.adim else "deneme"]

    def _satir(self, i, m):
        m = m.replace(str(self.kok) + os.sep, "")       # kayitlar depoya girebilir: bilgisayarin klasor adi yazilmasin
        i.hepsi.append(m)
        if not m.strip() or _ONKONTROL_SATIRI.match(m):
            return
        self._akis(i).satirlar.append(m)
        i.son_satir = m
        if i.kose is not None and i.soru is None:       # el ile indirirken betigin itirazi (sinir, guvenlik)
            for ara, yaz in (("uzaklaşılamaz", "Köşeden bu kadar uzaklaşılmaz."), ("yukarı çıkılmaz", "Daha yukarı çıkılmaz."),
                             ("Güvenlik:", "Daha aşağı inilmez." if "MIN_Z" in m else "Oraya gidilmez.")):
                if ara in m:
                    i.not_ = yaz

    def _olay(self, i, o):
        t = o.pop("t")
        if t == "satir":
            return self._satir(i, o["m"])
        i.v[t] = o
        if t == "foto":
            ad = AN_ADI.get(o["an"], o["an"])
            if o["an"] in IKI_KAMERALI:
                ad += ", üst" if o["kam"] == "ust" else ", yan"
            adres = self.foto_adresi(self.kok / o["yol"])
            self._akis(i).fotolar.append({"yol": adres, "ad": ad})
            if o["kam"] == "ust" and o["an"] in ("once", "sonra", "plan", "ekran", "tara", "yenile", "denetle"):
                self.ust_foto = adres
            i.v.setdefault("fotolar", {})[o["kam"]] = adres
        elif t == "deneme":
            n = len(i.hepsi)
            while n and (not i.hepsi[n - 1].strip() or i.hepsi[n - 1].startswith("=====")):
                n -= 1                           # "===== Deneme 2/3 =====" basligi bu denemenindir
            i.denemeler.append((o["klasor"], n))
            i.asama = 0
            i.v.pop("kayit", None)
        elif t == "bulma" and i.ad == "dene" and i.asama == 0:
            i.v["sise"] = o.get("xyz")
        elif t == "hareket":
            yeni = [o["x"], o["y"], o["z"]]
            boy = sum((a - b) ** 2 for a, b in zip(i.yer, yeni)) ** 0.5
            i.hareket = (list(i.yer), yeni, boy / max(o["hiz"], 1.0), time.time())
            i.yer = yeni
            i.asama = {"yaklasma": 2, "kapali dongu duzeltmesi": 3, "kavrama": 3, "dogrulama kaldirmasi": 4, "tasima yuksekligi": 5,
                       "yerine koy": 5, "cekil": 6, "hedeften cekil": 6}.get(o["ad"], 6 if o["ad"].startswith("donus") else max(i.asama, 2))
        elif t == "yol" and i.ad == "dene":
            i.asama = max(i.asama, 1)
        elif t == "soru":
            i.soru = o
            i.soru_no += 1
        elif t == "cevap":
            i.soru = None
            i.not_ = ""
        elif t == "kose":
            i.kose = o
        elif t == "bitti":
            i.bitti_t = time.time()
        elif t == "durdur":
            i.durdurulamadi = not o["tamam"]

    # ---- is bitince -------------------------------------------------------------------
    def _bitti(self, i):
        durdu = i.dur_t is not None or i.v.get("bitti", {}).get("durduruldu")
        hata = i.v.get("hata")
        sebep = ""
        if hata:
            sebep = "Kola bağlanılamadı. Açık mı, kablosu takılı mı?" if hata.get("kola") and "deneme" not in i.v and "hareket" not in i.v else \
                "Program hata verdi: " + hata["m"][:160]
        if i.ad == "plan":
            return self._plan_bitti(i, sebep)
        if i.ad == "dene":
            return self._deneme_bitti(i, durdu, sebep)
        if i.ad == "baslangic":
            if i.kod == 0:
                self.kol = None
                if self.asama == "calisiyor":
                    self.asama = "hazir"
            else:
                son = next((s for s in reversed(i.hepsi) if "GIDILMEDI" in s), "")
                self.kol = {"sebep": "Siz durdurdunuz." if durdu else sebep or durma_sebebi(son.split("GIDILMEDI:", 1)[-1]) or "Kol başlangıca dönmedi."}
            return None
        return self._kal_bitti(i, durdu, sebep)

    def _plan_bitti(self, i, sebep):
        b, d = i.v.get("bulma") or {}, i.v.get("denetim") or {}
        eksik = d.get("eksik") or []
        if not sebep:
            if eksik:
                sebep = sade_sebep(eksik[0])
            elif b.get("sorun"):
                sebep = "Şişe bulunamadı. " + sade_sebep(b["sorun"])
            elif b.get("tutarli") is False:
                sebep = "Kameralar uyuşmadı. Şişeyi damaların üstüne alın."
            elif i.kod == 3:
                son = next((s for s in i.hepsi if s.startswith("Plan güvenlik sınırı dışında:")), "")
                sebep = "Kol oraya gidemez. " + sade_sebep(son.split(":", 1)[-1])
            elif not d.get("iyi"):
                sebep = "Kalibrasyon tutmuyor. Kalibrasyon sayfasında denetleyin."
            elif not (i.v.get("bilek_kaydi") or {}).get("var"):
                sebep = "Bilek yönü kayıtlı değil. Kalibrasyon sayfasında bir kez yapın."
            elif i.kod != 0:
                sebep = "Bakış tamamlanmadı."
        self.plan = {"sise": b.get("xyz"), "tek_kamera": b.get("tutarli") is None and not b.get("sorun"), "yol": i.v.get("yol"), "sebep": sebep}
        self.asama = "red" if sebep else "tamam"

    def _deneme_bitti(self, i, durdu, sebep):
        oz, k = i.v.get("ozet"), i.v.get("kayit")
        kayit_ = None
        if k:
            kayit_ = "{}/{}".format(Path(k["klasor"]).parent.name, k["id"])
        if durdu and "hareket" not in i.v:       # kol daha oynamamisti
            self.asama = "hazir"
            return
        if oz and oz["kol_basta"]:
            e, a = oz["ozet"][-1]
            iyi = e == "basari"
            self.sonuc = {"iyi": iyi, "hedefe": k.get("kayma") if k and k.get("tasindi") else None, "sure": round(time.time() - i.t0),
                          "id": kayit_, "tasindi": bool(k and k.get("tasindi")), "sebep": "" if iyi else sade_sebep(a.split(";")[0]),
                          "duzeltilir": bool(i.v.get("hareket")), "deneme": len(i.denemeler)}
            self.asama = "bitti"
            return
        kola = "hareket" in i.v or "basa" in i.v
        self.asama = "calisiyor" if kola else "hazir"
        if durdu:
            sebep = "Siz durdurdunuz."
        elif not sebep:
            basa = (i.v.get("basa") or {}).get("sebep")
            if basa:
                sebep = durma_sebebi(basa)
            elif oz:
                sebep = durma_sebebi(oz["ozet"][-1][1])
            else:
                sebep = sade_sebep(i.son_satir) or "Deneme başlamadı."
        if self.asama == "hazir":                # kola hic dokunulmadi (kamera, kalibrasyon): yeniden bakilir
            self.plan = {"sebep": sebep}
            self.asama = "red"
        else:
            self.kol = {"sebep": sebep}

    def _kal_bitti(self, i, durdu, sebep):
        """Kalibrasyon adiminin sonucu: ekrandaki satirlar [[ad, deger, sinir, kotu]]."""
        v, ad, r = i.v, i.ad, {"durum": "tamam", "ozet": "uygun", "son": [], "not": "", "foto": i.v.get("fotolar")}
        if "hareket" in v and (durdu or i.kod != 0 or "Kol başlangıç konumuna dönmedi" in "\n".join(i.hepsi)):
            self.kol = {"sebep": "Siz durdurdunuz." if durdu else sebep or durma_sebebi(next(
                (s for s in reversed(i.hepsi) if "Çarpışma" in s or "KONTROLCU HATASI" in s or "BASARISIZ" in s), i.son_satir)) or "Kol durdu."}
        if durdu:
            sebep = "Siz durdurdunuz."
        eksik = (v.get("eksik") or {}).get("eksik")
        if ad == "tara" and v.get("koseler"):
            n = {k: sum(len(x) for x in v["koseler"][k].values()) for k in ("ust", "yan")}
            r.update(ozet="{} köşe".format(n["ust"] + n["yan"]), koseler={k: [p for x in v["koseler"][k].values() for p in x] for k in n},
                     son=[["Üst kamera", "{} köşe".format(n["ust"])], ["Yan kamera", "{} köşe".format(n["yan"])]])
        elif ad in ("coz", "yenile") and v.get("rapor"):
            s = PIKSEL_SINIR[ad]
            r["son"] = [["Üst kamera", tr(v["rapor"]["ust"] or 0, 2) + " px", "sınır " + _sayi(s[0]), (v["rapor"]["ust"] or 0) > s[0]],
                        ["Yan kamera", tr(v["rapor"]["yan"] or 0, 2) + " px", "sınır " + _sayi(s[1]), (v["rapor"]["yan"] or 0) > s[1]]]
            if v["rapor"].get("dokunus") is not None:
                r["son"].append(["Dokunuşlar", tr(v["rapor"]["dokunus"]) + " mm", "sınır " + _sayi(DOKUNUS_SINIR), v["rapor"]["dokunus"] > DOKUNUS_SINIR])
            if v["rapor"]["sorunlar"]:
                r["not"] = "Eski ayar duruyor: " + v["rapor"]["sorunlar"][0] + "."
        elif ad == "denetle" and v.get("piksel"):
            r["son"] = [[a, tr(v["piksel"][k], 2) + " px" if v["piksel"][k] is not None else "görülmedi", "sınır 3",
                         v["piksel"][k] is None or v["piksel"][k] > 3.0] for a, k in (("Üst kamera", "ust"), ("Yan kamera", "yan"))]
            if i.kod != 0 and not eksik:
                r["not"] = "Kamera kaymış olabilir: Kamera oynadı bölümünden yenileyin."
        elif ad == "dokun":
            geri = self.ayar.yarim_dokunusu_geri_al(i.yedek)
            d = self.ayar.dokunus()
            n = len(d.get("dokunuslar") or [])
            z = [x["z_tcp"] for x in d.get("dokunuslar") or []]
            if "kose" not in v or geri or i.kod != 0:
                r.update(durum="olmadi", ozet="", son=[], **{"not": sebep or ("Dokunuş yarıda kaldı, eski kayıt duruyor." if "kose" in v else
                                                                               sade_sebep(i.son_satir) or "Dokunuş başlamadı.")})
            else:
                r["ozet"] = "{} köşe".format(n)
                r["son"] = [["Dokunulan", "{} köşe".format(n)], ["Yükseklik farkı", tr(max(z) - min(z)) + " mm", "sınır 2", max(z) - min(z) > 2.0]]
                if d.get("uyarilar"):
                    r["not"] = "Kalem oynamış olabilir." if any("kalem kaçıklığı" in u for u in d["uyarilar"]) else \
                        "Masa eğik ya da kalem kaymış olabilir." if any("yükseklik" in u for u in d["uyarilar"]) else sade_sebep(d["uyarilar"][0])
        elif ad == "bilek":
            yaz = next((s for s in i.hepsi if s.startswith("Kaydedildi:")), None)
            if yaz:
                r.update(ozet="kayıtlı", son=[["Kayıt", "yazıldı"]])
            else:
                r.update(durum="olmadi", ozet="", **{"not": sebep or ("Kayıt yazılmadı." if "soru" in v else sade_sebep(i.son_satir) or "Başlamadı.")})
        if eksik:
            r["not"] = sade_sebep(eksik[0])
        if (i.kod != 0 or sebep) and ad not in ("dokun", "bilek"):
            r.update(durum="olmadi", ozet="")
            r["not"] = r["not"] or sebep or sade_sebep(i.son_satir) or "Olmadı."
        if r["durum"] == "tamam" and ad in ("coz", "yenile"):
            r["duzeltme"] = any(abs(x) > 0.05 for x in self.ayar.duzeltme())
        self.kal[i.adim] = r

    # ---- ekranin istekleri -------------------------------------------------------------
    def bak(self, g):
        """Bakis: kol oynamaz. Degerler denetlenir, sonra kol ancak bu degerlerle baslatilabilir."""
        p = {"gram": _sayi_oku(g.get("gram"), "Ağırlığı yazın."), "n": int(_sayi_oku(g.get("n", 3), "Deneme sayısını seçin.")), "hedef": None}
        if g.get("hedef") is not None:
            if not isinstance(g["hedef"], (list, tuple)) or len(g["hedef"]) != 2:
                raise Hata("Bırakma yerini yazın.")
            h = [round(_sayi_oku(v, "Bırakma yerini yazın."), 1) for v in g["hedef"]]
            if gv.hedef_sorunlari(h[0], h[1], bas.SEYAHAT_Z):
                raise Hata("Kol bırakma yerine yetişmiyor.")
            if bas.sise_engeli(h):
                raise Hata("Bırakma yeri kolun başlangıç yerine çok yakın.")
            p["hedef"] = h
        if not 1 <= p["n"] <= 3:
            raise Hata("En çok 3 deneme yapılır.")
        if p["gram"] <= 0 or gv.yuk_sorunlari(bas.TAKIM_KG, p["gram"] / 1000.0):
            raise Hata("Ağırlık en fazla {} gram olabilir.".format(round((gv.MAX_YUK_KG - bas.TAKIM_KG) * 1000)))
        with self.kilit:
            self._bos_mu()
            self.basla("plan", p)
            self.param, self.asama, self.plan, self.sonuc, self.akis["deneme"] = p, "bakiyor", {}, None, Akis()

    def _bos_mu(self):
        if self.is_ is not None:
            raise Hata("Başka bir iş sürüyor.")
        if self.kol is not None:
            raise Hata("Kol yolda duruyor. Önce başlangıca döndürün.")

    def baslat(self, _):
        with self.kilit:
            self._bos_mu()
            if self.asama != "tamam":
                raise Hata("Önce bakın, plan geçince kol başlar.")
            self.basla("dene", dict(self.param))
            self.asama, self.sonuc, self.akis["deneme"] = "calisiyor", None, Akis()

    def yeni(self, _):
        """Deneme ekranini basa alir. Kol yolda durduysa: kol elle getirilmis olabilir; yeni kosu bunu kendisi denetler."""
        with self.kilit:
            if self.is_ is not None:
                raise Hata("Başka bir iş sürüyor.")
            self.asama, self.plan, self.sonuc, self.kol = "hazir", {}, None, None
            self.akis["deneme"] = Akis()

    def durdur(self, _=None):
        with self.kilit:
            i = self.is_
            if i is None or not i.oynatir:
                return
            simdi = time.time()
            zorla = i.dur_t is not None and simdi - i.dur_t > DURDURMA_BEKLE
            i.dur_t = i.dur_t or simdi
        self._gonder(i, {"k": "dur"})
        if zorla:                                 # kol durduruldu ama betik bitmiyor (or. kamera takildi)
            time.sleep(0.5)
            i.surec.terminate()

    def _gonder(self, i, m):
        try:
            i.surec.stdin.write(json.dumps(m).encode("utf-8") + b"\n")
            i.surec.stdin.flush()
        except (OSError, ValueError):
            pass

    def don(self, g):
        """Kolu baslangic konumuna goturur; tutucunun bos oldugunu ekrandaki kisi isaretler."""
        if g.get("onay") is not True:
            raise Hata("Tutucu boş mu, işaretleyin.")
        with self.kilit:
            if self.is_ is not None:
                raise Hata("Başka bir iş sürüyor.")
            kal = g.get("sayfa") == "kalibrasyon"
            self.basla("baslangic", {}, adim="don" if kal else None)
            if not kal:
                self.asama = "calisiyor"

    def kalibre(self, g):
        adim = g.get("adim")
        if adim not in KAL_ADIMLARI:
            raise Hata("Bilinmeyen adım.")
        ad = "tara" if adim == "tara2" else adim
        if ad in kos.KOLU_OYNATAN and g.get("onay") is not True:
            raise Hata("Önce kutuyu işaretleyin.")
        with self.kilit:
            self._bos_mu()
            yedek = self.ayar.yedekle(ad + " öncesi") if ad in ("coz", "yenile", "dokun", "bilek") else None
            i = self.basla(ad, {"onay": True} if ad in kos.KOLU_OYNATAN else {}, adim=adim)
            i.yedek = yedek
            if adim in ("tara", "yenile"):
                self.akis["kalibrasyon"] = Akis()
            self.kal.pop(adim, None)

    def cevap(self, g):
        """Kalemle dokunma ve bilek yonundeki dugmeler: betigin klavyeden bekledigi yazi."""
        with self.kilit:
            i = self.is_
            if i is None or i.soru is None or g.get("no") != i.soru_no:
                raise Hata("Kol hâlâ oynuyor.")
            v = str(g.get("v", ""))
            gecerli = {"el": r"[xyz][+-]|[kqu]|10|[0-9](\.[0-9])?", "yon": r"[\\/b]"}[i.soru["tur"]]
            if not re.fullmatch(gecerli, v):
                raise Hata("Bilinmeyen düğme.")
            i.soru = None
        self._gonder(i, {"k": "cevap", "v": v})

    def sonuc_yaz(self, g):
        """Otomatik sonucu kisinin duzeltmesi (kayit.sonuc_duzelt): eskisi kayitta kalir."""
        if g.get("sonuc") not in SONUC_SEC:
            raise Hata("Bilinmeyen sonuç.")
        with self.kilit:
            kl = dict(gecmis.klasorler(self.deneme_kokleri[:1])).get(g.get("id"))
            if kl is None:
                raise Hata("Bu denemenin kaydı bulunamadı.")
            kayit.sonuc_duzelt(str(kl / "deneme.json"), *SONUC_SEC[g["sonuc"]])
            if self.sonuc and self.sonuc.get("id") == g["id"]:
                self.sonuc["secilen"] = g["sonuc"]
            self.surum += 1

    def ayara_don(self, g):
        with self.kilit:
            if self.is_ is not None:
                raise Hata("Başka bir iş sürüyor.")
            try:
                self.ayar.don(g.get("id"))
            except ValueError as e:
                raise Hata(str(e))
            self._ayar_degisti()

    def duzeltme_sifirla(self, _):
        with self.kilit:
            if self.is_ is not None:
                raise Hata("Başka bir iş sürüyor.")
            self.ayar.duzeltme_sifirla()
            for r in self.kal.values():
                r.pop("duzeltme", None)
            self._ayar_degisti()

    def _ayar_degisti(self):
        self.surum += 1
        if self.asama in ("tamam", "red"):        # eski ayarla yapilmis plan gecmez
            self.asama, self.plan = "hazir", {}

    # ---- ekrana verilenler ---------------------------------------------------------------
    def sabit(self):
        """Ustten cizim icin kamera ve sinirlar; kalibrasyon degisince yeniden istenir (surum)."""
        k = json.loads((self.kok / "kalibrasyon" / "iki_kamera.json").read_text(encoding="utf-8"))["kameralar"]["ust"]
        T = k["T_robot_kamera"]
        b = (list(k["bozulma"]) + [0.0] * 5)[:5]
        out = {"kamera": {"fx": k["K"][0][0], "fy": k["K"][1][1], "cx": k["K"][0][2], "cy": k["K"][1][2], "k": [b[0], b[1], b[4]],
                          "p": [b[2], b[3]], "R": [r[:3] for r in T[:3]], "t": [r[3] for r in T[:3]], "en": k["genislik"], "boy": k["yukseklik"]},
               "bas": list(bas.TCP[:2]), "masa": -9.3, "eris": gv.MAX_YARICAP, "taban": gv.MIN_YARICAP, "bos": bas.BOS_YARICAP,
               "takim": round(bas.TAKIM_KG * 1000), "yuk": round(gv.MAX_YUK_KG * 1000), "koseler": [], "sahte": bool(self.ortam.get("ARAYUZ_SAHTE"))}
        try:
            import masa_damalari as md
            import masa_kalibre as mk
            cfg = md.oku(self.kok / "kalibrasyon" / "masa_damalari.json")
            out["koseler"] = [[round(float(v), 1) for v in md.kose_robot(cfg, ad, [n])[0][:2]] for ad in cfg["tahtalar"] for n in mk.DOKUNULACAK[ad]]
        except Exception as e:                      # numpy yoksa: yalniz kose isaretleri cizilmez
            out["uyari"] = str(e)
        return out

    def durum(self, sayfa, no, s, f):
        with self.kilit:
            i = self.is_
            simdi = time.time()
            if self.ust_foto is None:
                p = gecmis.son_ust_foto(self.deneme_kokleri)
                self.ust_foto = self.foto_adresi(p) if p else ""
            out = {"surum": self.surum, "asama": self.asama, "param": self.param, "plan": self.plan, "sonuc": self.sonuc, "kol": self.kol and dict(self.kol, yer=self.yer),
                   "ust_foto": self.ust_foto, "kal": self.kal, "is": None,
                   "akis": self.akis["kalibrasyon" if sayfa == "kalibrasyon" else "deneme"].ver(no, s, f)}
            if i is not None:
                out["is"] = {"ad": i.ad, "adim": i.adim, "sure": simdi - i.t0, "oynatir": i.oynatir, "duruyor": i.dur_t is not None,
                             "durdurulamadi": i.durdurulamadi, "asama": i.asama, "deneme": len(i.denemeler), "sise": i.v.get("sise"),
                             "yol": i.v.get("yol"), "soru": dict(i.soru, no=i.soru_no) if i.soru else None, "not": i.not_, "kose": i.kose,
                             "yer": i.yer if i.hareket is None else None,
                             "hareket": {"a": i.hareket[0], "b": i.hareket[1], "sure": i.hareket[2], "gecen": simdi - i.hareket[3]} if i.hareket else None,
                             "fotolar": i.v.get("fotolar")}
            return out

    def kapat(self):
        """Program kapaniyor: calisan is varsa kol durdurulur (stdin kapaninca kos.py de ayni isi yapar)."""
        i = self.is_
        if i is None:
            return
        self.durdur()
        try:
            i.surec.stdin.close()
            i.surec.wait(timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            pass


def _sayi(v):
    return ("%g" % v).replace(".", ",")


def _sayi_oku(v, mesaj):
    try:
        v = float(v)
    except (TypeError, ValueError):
        raise Hata(mesaj)
    if v != v or abs(v) == float("inf"):
        raise Hata(mesaj)
    return v


class Istek(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    durum = None
    anahtar = ""
    adlar = ()

    def log_message(self, *a):
        pass

    def _izin(self):
        """Yalniz 127.0.0.1/localhost adiyla gelen istek: baska bir alan adi bu adrese cevrilmis olsa da gecmez."""
        if self.headers.get("Host", "") in self.adlar:
            return True
        self.close_connection = True
        self._ver(403, {"hata": "Bu ekran yalnız bu bilgisayarda açılır."})
        return False

    def _ver(self, kod, veri, tur="application/json; charset=utf-8", onbellek="no-store"):
        b = veri if isinstance(veri, bytes) else json.dumps(veri, ensure_ascii=False).encode("utf-8")
        self.send_response(kod)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", onbellek)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        try:
            self.wfile.write(b)
        except (BrokenPipeError, ConnectionError):
            pass

    def do_GET(self):
        if not self._izin():
            return None
        u = urlsplit(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        D = self.durum
        try:
            if u.path == "/":
                s = (BURASI / "sayfa" / "index.html").read_text(encoding="utf-8").replace("__ANAHTAR__", self.anahtar)
                return self._ver(200, s.encode("utf-8"), "text/html; charset=utf-8")
            if u.path in ("/ekran.js", "/stil.css"):
                p = BURASI / "sayfa" / u.path[1:]
                return self._ver(200, p.read_bytes(), ("text/javascript" if p.suffix == ".js" else "text/css") + "; charset=utf-8")
            if u.path == "/foto":
                p = D.foto_dosyasi(q.get("y"))
                if p is None:
                    return self._ver(404, {"hata": "Fotoğraf yok."})
                if q.get("g", "").isdigit() and 100 <= int(q["g"]) <= 1920:
                    p = D.kucuk(p, int(q["g"]))
                return self._ver(200, p.read_bytes(), mimetypes.guess_type(str(p))[0] or "image/png", "private, max-age=86400")
            if u.path == "/api/durum":
                return self._ver(200, D.durum(q.get("sayfa"), *(int(q.get(k, 0)) for k in ("no", "s", "f"))))
            if u.path == "/api/sabit":
                return self._ver(200, D.sabit())
            if u.path == "/api/denemeler":
                return self._ver(200, gecmis.liste(D.deneme_kokleri, D.foto_adresi, 0, min(int(q.get("adet", 40)), 1000)))
            if u.path == "/api/deneme":
                return self._ver(200, gecmis.ayrinti(D.deneme_kokleri, D.kosu_kokleri, q.get("id", ""), D.foto_adresi))
            if u.path == "/api/ayarlar":
                return self._ver(200, D.ayar.liste())
            return self._ver(404, {"hata": "Bulunamadı."})
        except (KeyError, ValueError, OSError) as e:
            return self._ver(400, {"hata": "Okunamadı: {}".format(e)})

    ISLEMLER = {"bak": "bak", "baslat": "baslat", "yeni": "yeni", "durdur": "durdur", "don": "don", "kalibre": "kalibre", "cevap": "cevap",
                "sonuc": "sonuc_yaz", "ayar": "ayara_don", "duzeltme": "duzeltme_sifirla"}

    def do_POST(self):
        if not self._izin():
            return None
        n = self.headers.get("Content-Length") or "0"
        if not n.isdigit() or int(n) > 20000:
            self.close_connection = True
            return self._ver(400, {"hata": "Olmadı."})
        govde = self.rfile.read(int(n))
        o = self.headers.get("Origin")
        if (o is not None and o not in ["http://" + a for a in self.adlar]) or \
                not secrets.compare_digest(self.headers.get("X-Anahtar", "").encode("utf-8", "replace"), self.anahtar.encode()):
            return self._ver(403, {"hata": "Sayfayı yenileyin."})
        ad = self.ISLEMLER.get(self.path[len("/api/"):] if self.path.startswith("/api/") else "")
        if ad is None:
            return self._ver(404, {"hata": "Bulunamadı."})
        try:
            g = json.loads(govde.decode("utf-8") or "{}")
            if not isinstance(g, dict):
                raise ValueError("beklenmeyen istek")
            getattr(self.durum, ad)(g)
            return self._ver(200, {"tamam": True})
        except Hata as e:
            return self._ver(409, {"hata": str(e)})
        except (ValueError, KeyError, TypeError, OSError) as e:
            return self._ver(400, {"hata": "Olmadı: {}".format(e)})


class Sunucu(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"          # Windows'ta ayni kapiyi iki program acabilir: orada kapali

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


def kur(durum, port=PORT):
    """(sunucu, adres). port=0: bos bir kapi secilir (testler)."""
    sinif = type("Istek_", (Istek,), {"durum": durum, "anahtar": secrets.token_urlsafe(24)})
    s = Sunucu(("127.0.0.1", port), sinif)
    p = s.server_address[1]
    sinif.adlar = ("127.0.0.1:{}".format(p), "localhost:{}".format(p))
    return s, "http://127.0.0.1:{}/".format(p)
