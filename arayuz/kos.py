#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ekranin baslattigi tek is: var olan betigi ayri surecte calistirir, olanlari ekrana bildirir.

Betikler degismez, hareket kodu burada yoktur. Bu dosya yalnizca dinler ve durdurur:
  - betigin yazdigi her satir, cektigi her fotograf, basladigi her hareket stdout'a bir JSON satiri olarak gider
  - stdin'den gelen {"k": "dur"} kolu durdurur, {"k": "cevap", "v": "x+"} betigin sordugu soruya cevaptir
  - stdin kapanirsa (ekran programi kapandi) kol yine durdurulur

Durdurma: once Tasiyici.mudahale yazilir, sonra kontrolcuye state=4 gonderilir. Yalniz state=4 yetmez: kuru
calistirmanin sonundaki _hard_reset kontrolcuyu yeniden etkinlestirir. mudahale ise silinmez, engel() her hareketten
once ona bakar. Durdurulduktan sonra hareket ve tutucu komutu da gonderilmez: tutulan sise birakilmaz.

  python arayuz/kos.py IS '{"gram": 214.5, ...}'      (elle calistirmak icin degil; arayuz/sunucu.py cagirir)
"""
import contextlib
import json
import os
import queue
import re
import sys
import threading
import time
import traceback
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
for _y in ("robot", "kalibrasyon", "arayuz"):
    sys.path.insert(0, str(KOK / _y))

DURDURMA = "ekrandan durduruldu"
ISARET = "@@"                    # JSON satirlarinin basi; isaretsiz satir = baska kutuphanenin ham ciktisi
KOLU_OYNATAN = ("dene", "baslangic", "dokun", "bilek")
ISLER = ("plan", "tara", "coz", "yenile", "denetle") + KOLU_OYNATAN
_EL_SORUSU = re.compile(r"\[x=(-?[\d.]+) y=(-?[\d.]+) z=(-?[\d.]+) adım=([\d.]+)\]")


def goreli(yol):
    try:
        return Path(os.path.relpath(str(yol), str(KOK))).as_posix()
    except ValueError:                           # Windows: baska surucu
        return str(yol)


def komut(ad, p):
    """Is adi ve ekrandaki degerler -> (betik, argumanlar). Ekrandan verilebilen her sey buradadir.

    Bilerek yok: --kuru-atla, --yuk-asimi-izni, --eski-kalibrasyon, iki_kamera_kalibre cek, adim git/tutucu.
    """
    if ad in ("plan", "dene"):
        a = ["--n", str(int(p["n"])), "--kaldir", "--kg", "{:.4f}".format(float(p["gram"]) / 1000.0)]
        if p.get("hedef"):
            a += ["--hedef", "{:.1f}".format(float(p["hedef"][0])), "{:.1f}".format(float(p["hedef"][1]))]
        return "deneme_dongusu", (["--calistir"] if ad == "dene" else []) + a
    if ad == "baslangic":
        return "adim", ["baslangic", "--tutucu-bos", "--etiket", "ekran"]
    if ad == "bilek":
        return "yaw_denetle", ["--calistir"]
    if ad in ("tara", "coz", "yenile", "denetle"):
        return "masa_kalibre", [ad]
    if ad == "dokun":
        return "masa_kalibre", ["dokun", "--calistir"]
    raise ValueError("bilinmeyen is: " + str(ad))


class Kanal:
    """Ust surecle konusma: olay yazar, cevap ve durdurma bekler."""

    def __init__(self, cikis):
        self.cikis = cikis
        self.kilit = threading.Lock()
        self.cevaplar = queue.Queue()
        self.durdu = False
        self.tasiyici = None

    def yay(self, olay, /, **veri):
        """Ekrana bir olay. Hicbir zaman hata vermez: ekranin derdi kolun isini yarida birakmasin."""
        try:
            s = ISARET + json.dumps(dict(veri, t=olay), ensure_ascii=False, default=_sade) + "\n"
            with self.kilit:
                self.cikis.write(s)
                self.cikis.flush()
        except (OSError, ValueError, TypeError):
            pass                                 # ust surec kapandiysa stdin de kapanir: dinle() kolu durdurur

    # ---- durdurma ------------------------------------------------------
    def durdur(self):
        self.durdu = True
        t = self.tasiyici
        if t is None:                            # kola henuz baglanilmadi: Izlenen.init hareketi baslatmaz
            self.yay("durdur", tamam=True)
            return
        t.mudahale = DURDURMA
        tamam = False
        for _ in range(30):
            try:
                t.arm.set_state(4)
                if t.arm.state == 4:
                    tamam = True
                    break
            except Exception as e:
                self.yay("satir", m="DURDURMA GÖNDERİLEMEDİ: {}".format(e))
            time.sleep(0.1)
        self.yay("durdur", tamam=tamam)

    def dinle(self, fd):
        """stdin'i okur (ayri is parcacigi). Tamponsuz okunur: kapanista tampon kilidi kalmasin."""
        kalan = b""
        while True:
            try:
                b = os.read(fd, 4096)
            except OSError:
                b = b""
            if not b:
                self.durdur()
                return
            kalan += b
            while b"\n" in kalan:
                s, kalan = kalan.split(b"\n", 1)
                try:
                    m = json.loads(s.decode("utf-8"))
                except ValueError:
                    continue
                if m.get("k") == "dur":
                    threading.Thread(target=self.durdur, daemon=True).start()
                elif m.get("k") == "cevap":
                    self.cevaplar.put(str(m.get("v", "")))

    # ---- betigin sorulari ------------------------------------------------
    def giris(self, soru, onayli=False):
        """input() yerine. onayli: ekrandaki isaret kutusu bu (e/h) sorusunun cevabidir."""
        el = _EL_SORUSU.search(soru)
        yon = "parmak çizgisi" in soru
        if not el and not yon:
            c = "e" if onayli and not self.durdu else "h"
            print(soru.strip(), c)
            return c
        if el:
            x, y, z, adim = (float(v) for v in el.groups())
            self.yay("soru", tur="el", x=x, y=y, z=z, adim=adim)
        else:
            self.yay("soru", tur="yon", m=soru.strip())
        while True:
            if self.durdu:
                c = "q" if el else "b"
                break
            try:
                c = self.cevaplar.get(timeout=0.1)
                break
            except queue.Empty:
                pass
        self.yay("cevap", v=c)
        print("{} {}".format(soru.rstrip(), c))
        return c


def _sade(v):
    """numpy degerleri JSON'a."""
    if hasattr(v, "tolist"):
        return v.tolist()
    if hasattr(v, "item"):
        return v.item()
    return str(v)


class Yazici:
    """sys.stdout yerine: her satir bir olay."""
    encoding = "utf-8"
    errors = "replace"

    def __init__(self, kanal):
        self.kanal = kanal
        self.kalan = ""
        self.kilit = threading.Lock()

    def write(self, s):
        with self.kilit:
            self.kalan += s
            satirlar = self.kalan.split("\n")
            self.kalan = satirlar.pop()
        for x in satirlar:
            self.kanal.yay("satir", m=durma_metni(self.kanal, x))
        return len(s)

    def flush(self):
        pass

    def isatty(self):
        return False

    def bosalt(self):
        if self.kalan:
            self.write("\n")


def durma_metni(kanal, s):
    """Kaldirma yarida kalinca betik 'tutucu acildi' der; ekrandan durdurulunca tutucuya dokunulmaz."""
    return s.replace("tutucu açıldı", "tutucuya dokunulmadı") if kanal.durdu else s


# --- kancalar -----------------------------------------------------------------
def tasiyici_kancasi(kanal, bt):
    class Izlenen(bt.Tasiyici):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            kanal.tasiyici = self

        def init(self):
            if kanal.durdu:
                bt.log("Durduruldu; kola komut gönderilmedi.")
                return False
            ok = super().init()
            if kanal.durdu:                      # init sirasinda basildi: init state=0 yazmis olabilir
                self.mudahale = DURDURMA
                self.arm.set_state(4)
                return False
            return ok

        def _hard_reset(self, after):
            ok = super()._hard_reset(after)
            if kanal.durdu:
                self.arm.set_state(4)
            return ok

        def move(self, label, xy, z, speed, yaw=None, ivme=None):
            if not self._check_only:
                if kanal.durdu:
                    return False
                kanal.yay("hareket", ad=label, x=xy[0], y=xy[1], z=z, hiz=speed)
            ok = super().move(label, xy, z, speed, yaw, ivme)
            return ok and (self._check_only or not kanal.durdu)     # bu hareket surerken basildi: tamamlandi sayilmaz

        def grip(self, action):
            if kanal.durdu and not self._check_only:
                bt.log("Durduruldu; tutucuya dokunulmadı.")
                return False
            return super().grip(action)

    bt.Tasiyici = Izlenen


def kayit_kancasi(kanal, kayit):
    K, D = kayit.KosuKaydi, kayit.DenemeKaydi

    class Kosu(K):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            kanal.yay("kosu", id=self.kosu_id, yol=goreli(self.yol))

    class Deneme(D):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            kanal.yay("deneme", id=self.deneme_id, klasor=goreli(self.klasor))

        def goruntu_ekle(self, an, kamera, veri, yazici):
            ad = super().goruntu_ekle(an, kamera, veri, yazici)
            kanal.yay("foto", an=an, kam="ust" if kamera == "ust_renk" else "yan", yol=goreli(os.path.join(self.klasor, ad)))
            return ad

        def sonuc_belirle(self, etiket, kaynak="otomatik", aciklama=""):
            return super().sonuc_belirle(etiket, kaynak, durma_metni(kanal, aciklama))

        def kaydet(self):
            yol = super().kaydet()
            kanal.yay("kayit", id=self.deneme_id, klasor=goreli(self.klasor), sonuc=self.sonuc,
                      kayma=self.uygulanan.get("sise_kaymasi_mm"), tasindi=bool(self.uygulanan.get("tasindi")))
            return yol

    kayit.KosuKaydi, kayit.DenemeKaydi = Kosu, Deneme


def kare_yaz(kanal, kareler, an):
    """Bakis karelerini gecici klasore yazar (git'e girmez) ve ekrana bildirir."""
    import cv2
    kl = KOK / "arayuz" / "gecici" / "bakis"
    kl.mkdir(parents=True, exist_ok=True)
    for kam in ("ust", "yan"):
        img = kareler.get(kam)
        if img is None or not getattr(img, "size", 0):
            continue
        p = kl / "{}_{:03d}_{}_{}.jpg".format(time.strftime("%Y%m%d_%H%M%S"), int(time.time() * 1000) % 1000, an, kam)
        ok, b = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 90])
        if ok:
            p.write_bytes(b.tobytes())           # cv2.imwrite Windows'ta Turkce harfli yola yazamaz
            kanal.yay("foto", an=an, kam=kam, yol=goreli(p))


def sar(modul, ad, sonra):
    """modul.ad'i calistirir, sonucu (degistirmeden) sonra(sonuc, *args) ile bildirir."""
    eski = getattr(modul, ad)

    def yeni(*a, **k):
        r = eski(*a, **k)
        try:
            sonra(r, *a, **k)
        except Exception as e:                   # yalniz ekrandaki gosterim eksik kalir
            print("[ekran] {} gösterilemedi: {}: {}".format(ad, type(e).__name__, e))
        return r

    setattr(modul, ad, yeni)
    return eski


def kancala(kanal, ad, p):
    """Betik modullerini yukler ve dinleyicileri takar. Doner: calistirilacak main()."""
    import beher_tasi as bt
    import kameralar as km
    import kayit
    betik, arg = komut(ad, p)
    sys.argv = [betik + ".py"] + arg
    tasiyici_kancasi(kanal, bt)
    kayit_kancasi(kanal, kayit)
    if ad != "dene":                             # denemede kareler zaten deneme kaydina yaziliyor
        sar(km, "kareler", lambda r, *a: kare_yaz(kanal, r, ad))
    onayli = bool(p.get("onay"))

    def giris(soru=""):
        return kanal.giris(soru, onayli)

    if betik == "deneme_dongusu":
        import deneme_dongusu as dd
        import kavrama
        import sise_bul
        kanal.yay("bilek_kaydi", var=kavrama.yaw_dogrulamasi() is not None)
        sar(sise_bul, "bul", lambda r, *a, **k: kanal.yay("bulma", **{x: r.get(x) for x in (
            "sorun", "uyari", "xyz", "kaynak", "tutarli", "yukseklik_farki_mm", "yan_sutun_farki_mm")}))
        sar(dd, "kalibrasyon_denetimi", lambda r, *a: kanal.yay(
            "denetim", iyi=bool(r[0]), eksik=[s.split(":", 1)[1].strip() for s in r[1] if s.startswith("EKSİK")]))
        sar(dd, "tam_yollar", lambda r, *a: kanal.yay("yol", **yol_noktalari(r[-1])))
        sar(dd, "basa_getir", lambda r, *a, **k: kanal.yay("basa", sebep=r))
        sar(dd, "kosu", lambda r, de, *a, **k: kanal.yay("ozet", ozet=[list(x) for x in r], kol_basta=bool(de.kol_basta)))
        return dd.main
    if betik == "masa_kalibre":
        import masa_kalibre as mk
        sar(mk, "tespit_et", lambda r, *a: kanal.yay(
            "koseler", **{kam: {t: [[k[1], k[2]] for k in v] for t, v in r[0][kam].items()} for kam in r[0]}))
        sar(mk, "eksikler", lambda r, *a: r and kanal.yay("eksik", eksik=list(r)))
        sar(mk, "denetim", lambda r, *a: kanal.yay("piksel", **{k: r[0][k]["rms_px"] for k in ("ust", "yan")}))
        sar(mk, "_rapor_yaz", lambda r, x: kanal.yay(
            "rapor", ust=x["kameralar"]["ust"]["rms_px"], yan=x["kameralar"]["yan"]["rms_px"],
            dokunus=(x["dokunus"] or {}).get("rms_mm"), sorunlar=list(x["sorunlar"])))
        if ad == "dokun":
            sayac = {"n": 0}
            eski_el, eski_dokun = mk.el_ile_in, mk.dokun
            plan = mk.dokunus_plani(mk.md.oku())

            def el_ile_in(*a, **k):
                n = sayac["n"]
                kanal.yay("kose", no=n, tahta=plan[n][0], id=int(plan[n][1]), aci=n % 2 + 1)
                r = eski_el(*a, **k)
                if r is not None:
                    sayac["n"] = n + 1
                    kanal.yay("kose_tamam", no=n)
                return r

            mk.el_ile_in = el_ile_in
            mk.dokun = lambda a: eski_dokun(a, giris=giris)
        return mk.main
    import adim
    sar(adim, "foto", lambda r, etiket: [kanal.yay("foto", an=etiket, kam=k, yol=goreli(v)) for k, v in r.items()])
    if betik == "adim":
        return adim.main
    import yaw_denetle
    return lambda: yaw_denetle.main(giris=giris)


def yol_noktalari(st):
    """Planlanan yol, ustten: sise oncesi ve tasima [[x, y]]. Donus yolu cizilmez."""
    once, tasima, tuttu = [], [], False
    for s in st:
        if s[0] == "donus":
            break
        (tasima if tuttu else once).append([round(float(s[2][0]), 1), round(float(s[2][1]), 1)])
        if s[0] == "kavra":
            tuttu = True
            tasima.append(once[-1])
    return {"once": once, "tasima": tasima}


def calistir(ad, p, kanal):
    """Isi yapar, cikis kodunu dondurur."""
    yazici = Yazici(kanal)
    kod = 1
    with contextlib.redirect_stdout(yazici):
        try:
            if os.environ.get("ARAYUZ_SAHTE"):
                import sahte
                sahte.kur()
            kod = kancala(kanal, ad, p)()
        except SystemExit as e:
            kod = e.code if isinstance(e.code, int) else 1
        except KeyboardInterrupt:
            kanal.durdur()
            kod = 8
        except Exception as e:
            print(traceback.format_exc())
            kanal.yay("hata", m="{}: {}".format(type(e).__name__, e), kola="xarm" in traceback.format_exc().lower())
        yazici.bosalt()
    return int(kod or 0)


def giris_ayir():
    """stdin'in kopyasini dondurur, 0 numarali girisi bos aygita baglar.

    Windows'ta bir is parcacigi stdin borusunu okurken yuklenen DLL'ler (numpy, cv2, pyrealsense2) ayni boruya
    bakip kilitlenebiliyor; kopyayi yalniz dinle() okur, standart giriste bekleyen kimse kalmaz.
    """
    fd = os.dup(0)
    bos = os.open(os.devnull, os.O_RDONLY)
    os.dup2(bos, 0)
    os.close(bos)
    if os.name == "nt":
        import ctypes
        import msvcrt
        k = ctypes.WinDLL("kernel32")
        k.SetStdHandle.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
        k.SetStdHandle(0xFFFFFFF6, msvcrt.get_osfhandle(0))      # STD_INPUT_HANDLE (-10)
    return fd


def main():
    ad, p = sys.argv[1], json.loads(sys.argv[2])
    if ad not in ISLER:
        raise SystemExit("bilinmeyen is: " + ad)
    kanal = Kanal(sys.stdout)
    threading.Thread(target=kanal.dinle, args=(giris_ayir(),), daemon=True).start()
    kod = calistir(ad, p, kanal)
    kanal.yay("bitti", kod=kod, durduruldu=kanal.durdu)
    return kod


if __name__ == "__main__":
    sys.exit(main())
