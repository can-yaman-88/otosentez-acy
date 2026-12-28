"""Ekran (arayuz/) testleri: durdurma, plan kurali, yerel sunucunun kapilari, kayitlar, yedekler ve sahte kolla bastan sona.

Robot, kamera ve tarayici gerekmez. Bastan sona testler cv2 ister (her biri ~30-60 s).
Çalıştırma: python -m unittest tests.test_arayuz
"""
import http.client
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _y in ("robot", "kalibrasyon", "tests", "arayuz"):
    sys.path.insert(0, os.path.join(KOK, _y))
os.environ.setdefault("BEHER_TASI_LOG", os.path.join(tempfile.mkdtemp(), "test.log"))

import baslangic as bas  # noqa: E402
import beher_tasi as bt  # noqa: E402
import gecmis  # noqa: E402
import kos  # noqa: E402
import sahte_kol as sk  # noqa: E402
import sunucu  # noqa: E402
from ayarlar import Ayarlar  # noqa: E402

CV2 = importlib.util.find_spec("cv2") is not None
PARAM = {"gram": 214.5, "n": 3, "hedef": [-213.0, -115.0]}


class Komutlar(unittest.TestCase):
    def test_yasak_bayrak_yok(self):
        """Ekrandan hicbir is guvenlik atlayan bir bayrakla baslatilamaz; istekte gelse bile gecmez."""
        for ad in kos.ISLER:
            betik, arg = kos.komut(ad, dict(PARAM, onay=True, kuru_atla="deneme", **{"yuk-asimi-izni": "deneme"}))
            for b in ("--kuru-atla", "--yuk-asimi-izni", "--eski-kalibrasyon", "cek", "git", "tutucu"):
                self.assertNotIn(b, arg)
            self.assertIn(betik, ("deneme_dongusu", "masa_kalibre", "adim", "yaw_denetle"))

    def test_kolu_oynatanlar_tam(self):
        for ad in kos.ISLER:
            arg = kos.komut(ad, PARAM)[1]
            self.assertEqual(ad in kos.KOLU_OYNATAN, "--calistir" in arg or arg[:1] == ["baslangic"], ad)

    def test_degerler(self):
        self.assertEqual(kos.komut("dene", PARAM), ("deneme_dongusu", ["--calistir", "--n", "3", "--kaldir", "--kg", "0.2145",
                                                                       "--hedef", "-213.0", "-115.0"]))
        self.assertNotIn("--hedef", kos.komut("plan", dict(PARAM, hedef=None))[1])
        self.assertRaises(ValueError, kos.komut, "tutucu", {})


class Durdurma(unittest.TestCase):
    """kos.Izlenen + kos.Kanal, sahte kolla: basildiktan sonra ne hareket ne tutucu komutu gider."""

    def setUp(self):
        self.eski = (bt.Tasiyici, bt.time, bt.log)
        bt.time = types.SimpleNamespace(sleep=lambda s: None, strftime=time.strftime)
        bt.log = lambda *a: None
        self.cikis = io.StringIO()
        self.kanal = kos.Kanal(self.cikis)
        kos.tasiyici_kancasi(self.kanal, bt)
        self.kol = sk.SahteKol()
        self.kol.baslangica_koy()

    def tearDown(self):
        bt.Tasiyici, bt.time, bt.log = self.eski

    def _duraklar(self):
        return bas.cikis((60.0, -280.0), 230.0, -160.0, 100.0, 25.0)

    def _olaylar(self, tur):
        return [o for o in (json.loads(s[2:]) for s in self.cikis.getvalue().splitlines()) if o["t"] == tur]

    def test_her_harekette_basilinca(self):
        """Kacinci harekette basilirsa basilsin arkasindan hicbir hareket baslamaz."""
        for n in range(3):
            self.setUp()
            t = bt.Tasiyici(self.kol)
            self.assertTrue(t.init())
            eski, say = self.kol.set_position, {"n": 0}

            def set_position(**kw):
                if not self.kol._only_check_type:
                    if say["n"] == n:
                        self.kanal.durdur()
                    say["n"] += 1
                return eski(**kw)

            self.kol.set_position = set_position
            self.assertTrue(t.guvenli_kontrol(self._duraklar()))
            self.assertIn(kos.DURDURMA, t.duraklari_git(self._duraklar()) or "")
            self.assertEqual(say["n"], n + 1)
            self.assertFalse(t.move("x", (60.0, -280.0), 200.0, 10.0))
            self.assertEqual(say["n"], n + 1)
            self.assertFalse(t.grip("ac"))
            self.assertEqual(self.kol.tutucu, [])
            self.assertEqual(self.kol.state, 4)
            self.tearDown()
        self.setUp()

    def test_kuru_calistirmada_basilinca(self):
        """_hard_reset kontrolcuyu yeniden hazir eder (state=0); durdurma yine de unutulmaz."""
        t = bt.Tasiyici(self.kol)
        t.init()
        eski, say = self.kol.set_position, {"n": 0}

        def set_position(**kw):
            say["n"] += 1
            if say["n"] == 2:
                self.kanal.durdur()
            return eski(**kw)

        self.kol.set_position = set_position
        t.guvenli_kontrol(self._duraklar())
        self.assertEqual(self.kol.state, 4)
        self.assertIsNotNone(t.engel())
        self.assertIsNotNone(t.duraklari_git(self._duraklar()))
        self.assertEqual(self.kol.hareketler, [])

    def test_hata_temizlenince_unutulmaz(self):
        """_recover 'acil durdurma' notunu silebilir; ekrandan durdurmayi silmez."""
        t = bt.Tasiyici(self.kol)
        t.init()
        self.kanal.durdur()
        self.kol.error_code = 24
        t._recover()
        self.assertEqual(t.engel(), kos.DURDURMA)

    def test_baglanmadan_basilinca(self):
        self.kanal.durdur()
        t = bt.Tasiyici(self.kol)
        self.assertFalse(t.init())
        self.assertFalse(t.move("x", (60.0, -280.0), 200.0, 10.0))
        self.assertEqual(self.kol.hareketler, [])

    def test_durdurulamazsa_soyler(self):
        t = bt.Tasiyici(self.kol)
        t.init()
        self.kol.set_state = lambda s: 1
        eski, kos.time.sleep = kos.time.sleep, lambda s: None
        try:
            self.kanal.durdur()
        finally:
            kos.time.sleep = eski
        self.assertEqual([o["tamam"] for o in self._olaylar("durdur")], [False])
        self.assertIsNotNone(t.engel())

    def test_giris_kapaninca_durur(self):
        """Ekran programi kapanirsa (stdin biter) kol durdurulur."""
        t = bt.Tasiyici(self.kol)
        t.init()
        r, w = os.pipe()
        ip = threading.Thread(target=self.kanal.dinle, args=(r,))
        ip.start()
        os.write(w, b'{"k": "cevap", "v": "x+"}\n')
        os.close(w)
        ip.join(5)
        os.close(r)
        self.assertEqual(self.kanal.cevaplar.get_nowait(), "x+")
        self.assertTrue(self.kanal.durdu)
        self.assertEqual(self.kol.state, 4)

    def test_sorular(self):
        self.kanal.cevaplar.put("z-")
        self.assertEqual(self.kanal.giris("  [x=1.0 y=-2.5 z=30.0 adım=0.2] > "), "z-")
        s = self._olaylar("soru")[0]
        self.assertEqual((s["tur"], s["x"], s["y"], s["z"], s["adim"]), ("el", 1.0, -2.5, 30.0, 0.2))
        self.assertEqual(self.kanal.giris("Tutucu boş mu (kalem çıkarıldı mı)? (e/h) "), "h")          # isaretlenmedi
        self.assertEqual(self.kanal.giris("Tutucu boş mu (kalem çıkarıldı mı)? (e/h) ", True), "e")
        self.kanal.durdur()
        self.assertEqual(self.kanal.giris("  [x=1.0 y=-2.5 z=30.0 adım=0.2] > "), "q")
        self.assertEqual(self.kanal.giris("Tutucu boş mu? (e/h) ", True), "h")
        self.assertEqual(self.kanal.giris("hangi yönde parmak çizgisi: "), "b")

    def test_ekran_kapaliysa_is_bozulmaz(self):
        class Kapali:
            def write(self, s):
                raise BrokenPipeError()
        self.kanal.cikis = Kapali()
        self.kanal.yay("satir", m="x")
        t = bt.Tasiyici(self.kol)
        self.assertTrue(t.init())
        self.assertTrue(t.move("x", (60.0, -280.0), 230.0, 100.0))


class SahteSurec:
    """Alt surec yerine: verilen olaylari yazar ve biter."""

    def __init__(self, olaylar, kod=0, bekle=None):
        self.stdin, self.bekle, self.kod = io.BytesIO(), bekle, kod
        self.satirlar = [("@@" + json.dumps(o)).encode() + b"\n" for o in olaylar] + [
            ("@@" + json.dumps({"t": "bitti", "kod": kod, "durduruldu": False})).encode() + b"\n"]

    @property
    def stdout(self):
        if self.bekle:
            self.bekle.wait(10)
        return iter(self.satirlar)

    def wait(self, timeout=None):
        return self.kod

    def terminate(self):
        self.bitirildi = True


def bos_kok():
    """kalibrasyon dosyalari olan, kaydi olmayan gecici depo."""
    y = Path(tempfile.mkdtemp())
    (y / "kalibrasyon").mkdir()
    for p in (Path(KOK) / "kalibrasyon").glob("*.json"):
        shutil.copy2(str(p), str(y / "kalibrasyon"))
    return y


IYI_PLAN = [{"t": "bilek_kaydi", "var": True}, {"t": "denetim", "iyi": True, "eksik": []},
            {"t": "bulma", "xyz": [60.0, -280.0, 182.0], "tutarli": True, "sorun": None}]


class PlanKurali(unittest.TestCase):
    """Kol, ayni degerlerle gecmis bir plan olmadan baslamaz; ayni anda tek is."""

    def setUp(self):
        self.isler, self.siradaki = [], []

        def baslat(ad, param):
            self.isler.append((ad, param))
            return self.siradaki.pop(0)

        self.D = sunucu.Durum(bos_kok(), baslat=baslat)

    def _bekle(self):
        t = time.time()
        while self.D.is_ is not None and time.time() - t < 10:
            time.sleep(0.01)
        self.assertIsNone(self.D.is_)

    def _plan(self, olaylar, kod=0):
        self.siradaki.append(SahteSurec(olaylar, kod))
        self.D.bak(dict(PARAM))
        self._bekle()
        return self.D.asama, self.D.plan["sebep"]

    def test_plansiz_baslamaz(self):
        self.assertRaises(sunucu.Hata, self.D.baslat, {})
        self.assertEqual(self.isler, [])

    def test_gecen_planla_baslar_ve_bir_kez(self):
        self.assertEqual(self._plan(IYI_PLAN), ("tamam", ""))
        self.siradaki.append(SahteSurec([{"t": "ozet", "ozet": [["basari", "x"]], "kol_basta": True}]))
        self.D.baslat({"gram": 999, "hedef": [0, 0]})                # istekteki degerler degil, plandakiler gider
        self._bekle()
        self.assertEqual(self.isler[-1], ("dene", PARAM))
        self.assertEqual(self.D.asama, "bitti")
        self.assertRaises(sunucu.Hata, self.D.baslat, {})            # yeni deneme yeni plan ister

    def test_gecmeyen_planlar(self):
        def degis(i, **v):
            p = [dict(o) for o in IYI_PLAN]
            p[i].update(v)
            return p
        for olay, kod, soz in ((degis(2, tutarli=False), 0, "uyuşmadı"), (degis(2, sorun="etiket yok", xyz=None), 2, "bulunamadı"),
                               (degis(1, iyi=False), 0, "Kalibrasyon"), (degis(1, iyi=False, eksik=["üst (RealSense) kameradan görüntü gelmedi"]), 0, "görüntü"),
                               (degis(0, var=False), 0, "Bilek yönü"), (IYI_PLAN, 3, "gidemez"), (IYI_PLAN, 1, "tamamlanmadı")):
            a, s = self._plan(olay, kod)
            self.assertEqual(a, "red", soz)
            self.assertIn(soz, s)
            self.assertRaises(sunucu.Hata, self.D.baslat, {})

    def test_degerler_denetlenir(self):
        for g in (dict(PARAM, hedef=[-390, -200]), dict(PARAM, hedef=[50, -50]), dict(PARAM, hedef=[199, -20]), dict(PARAM, gram=400),
                  dict(PARAM, gram=0), dict(PARAM, gram=float("nan")), dict(PARAM, gram="x"), dict(PARAM, n=9), dict(PARAM, hedef=[1])):
            self.assertRaises(sunucu.Hata, self.D.bak, g)
        self.assertEqual(self.isler, [])

    def test_ayni_anda_tek_is(self):
        dur = threading.Event()
        self.siradaki.append(SahteSurec(IYI_PLAN, bekle=dur))
        self.D.bak(dict(PARAM))
        for f, g in ((self.D.bak, dict(PARAM)), (self.D.baslat, {}), (self.D.kalibre, {"adim": "tara"}), (self.D.don, {"onay": True}),
                     (self.D.yeni, {}), (self.D.duzeltme_sifirla, {})):
            self.assertRaises(sunucu.Hata, f, g)
        dur.set()
        self._bekle()
        self.assertEqual(len(self.isler), 1)

    def test_kol_yolda_durunca(self):
        """Yolda duran kolla ne bakilir ne kalibre edilir; donus icin tutucunun bos oldugu isaretlenmeli."""
        self._plan(IYI_PLAN)
        self.siradaki.append(SahteSurec([{"t": "hareket", "ad": "gidis 1", "x": 150.0, "y": -150.0, "z": 230.0, "hiz": 100.0}, {"t": "ozet", "ozet": [
            ["dur", "taşıma hareketi başarısız (hedefin ustu); tutucu KAPALI, şişe tutuluyor olabilir; kol olduğu yerde durdu [carpisma/sinir (kod 31)]"]],
            "kol_basta": False}]))
        self.D.baslat({})
        self._bekle()
        self.assertEqual(self.D.kol["sebep"], "Kol bir yere değdi ya da bastırdı. Şişe tutucuda olabilir.")
        self.assertRaises(sunucu.Hata, self.D.bak, dict(PARAM))
        self.assertRaises(sunucu.Hata, self.D.kalibre, {"adim": "tara"})
        self.assertRaises(sunucu.Hata, self.D.don, {})
        self.siradaki.append(SahteSurec([]))
        self.D.don({"onay": True})
        self._bekle()
        self.assertEqual((self.isler[-1][0], self.D.kol, self.D.asama), ("baslangic", None, "hazir"))

    def test_kolu_oynatan_adim_isaretsiz_baslamaz(self):
        for adim in ("dokun", "bilek"):
            self.assertRaises(sunucu.Hata, self.D.kalibre, {"adim": adim})
        self.assertRaises(sunucu.Hata, self.D.kalibre, {"adim": "cek"})
        self.assertEqual(self.isler, [])

    def test_ayar_degisince_plan_dusar(self):
        self._plan(IYI_PLAN)
        self.D.duzeltme_sifirla({})
        self.assertRaises(sunucu.Hata, self.D.baslat, {})


class YerelSunucu(unittest.TestCase):
    """Baska bir web sayfasi ya da bilgisayar bu ekrandan kola komut gonderemez."""

    @classmethod
    def setUpClass(cls):
        cls.D = sunucu.Durum(bos_kok(), baslat=lambda *a: SahteSurec([]))
        cls.s, cls.adres = sunucu.kur(cls.D, 0)
        cls.port = cls.s.server_address[1]
        threading.Thread(target=cls.s.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.s.shutdown()
        cls.s.server_close()

    def _iste(self, yontem, yol, govde=None, **baslik):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request(yontem, yol, body=govde, headers={k.replace("_", "-"): v for k, v in baslik.items()})
        r = c.getresponse()
        b = r.read()
        c.close()
        return r.status, b

    def test_yalniz_bu_bilgisayar(self):
        self.assertEqual(self.s.server_address[0], "127.0.0.1")
        self.assertEqual(self._iste("GET", "/api/durum")[0], 200)
        self.assertEqual(self._iste("GET", "/api/durum", Host="kotu.example:{}".format(self.port))[0], 403)

    def test_anahtarsiz_komut_gecmez(self):
        an = self.s.RequestHandlerClass.anahtar
        self.assertIn(an.encode(), self._iste("GET", "/")[1])
        self.assertEqual(self._iste("POST", "/api/yeni", "{}")[0], 403)
        self.assertEqual(self._iste("POST", "/api/yeni", "{}", X_Anahtar="yanlis")[0], 403)
        self.assertEqual(self._iste("POST", "/api/yeni", "{}", X_Anahtar=an, Origin="http://kotu.example")[0], 403)
        self.assertEqual(self._iste("POST", "/api/yeni", "{}", X_Anahtar=an, Origin="http://127.0.0.1:{}".format(self.port))[0], 200)
        self.assertEqual(self._iste("POST", "/api/baslat", "{}", X_Anahtar=an)[0], 409)
        self.assertEqual(self._iste("POST", "/api/_surec_ac", "{}", X_Anahtar=an)[0], 404)

    def test_yalniz_fotograflar_verilir(self):
        k = self.D.kok
        (k / "veri" / "denemeler" / "g" / "d").mkdir(parents=True, exist_ok=True)
        (k / "veri" / "denemeler" / "g" / "d" / "once_yan.png").write_bytes(b"png")
        self.assertEqual(self._iste("GET", "/foto?y=0:veri/denemeler/g/d/once_yan.png"), (200, b"png"))
        for y in ("0:kalibrasyon/iki_kamera.json", "0:veri/denemeler/../../kalibrasyon/iki_kamera.json", "0:/etc/passwd", "1:x.png", "0:veri/denemeler/yok.png", ""):
            self.assertEqual(self._iste("GET", "/foto?y=" + y)[0], 404, y)
        for y in ("/../robot/adim.py", "/sunucu.py", "/ekran.js/../../ac.py"):
            self.assertEqual(self._iste("GET", y)[0], 404)


class Yedekler(unittest.TestCase):
    def test_eskiye_don_ve_sifirla(self):
        k = bos_kok()
        a = Ayarlar(k)
        ilk = (k / "kalibrasyon" / "iki_kamera.json").read_bytes()
        self.assertEqual([x["kullanilan"] for x in a.liste()["ayarlar"]], [True])
        y = a.yedekle("test")
        self.assertEqual(a.yedekle("yine"), y)                       # ayni icerik ikinci kez yedeklenmez
        d = json.loads(ilk)
        d["tarih"] = "2026-12-29 10:00"
        (k / "kalibrasyon" / "iki_kamera.json").write_text(json.dumps(d), encoding="utf-8")
        l = a.liste()["ayarlar"]
        self.assertEqual([(x["tarih"], x["kullanilan"]) for x in l], [("2026-12-29 10:00", True), (json.loads(ilk)["tarih"], False)])
        a.don(l[1]["id"])
        self.assertEqual((k / "kalibrasyon" / "iki_kamera.json").read_bytes(), ilk)
        self.assertEqual(len(a.liste()["ayarlar"]), 2)               # donmeden onceki de duruyor
        self.assertRaises(ValueError, a.don, "../..")
        self.assertTrue(any(a.duzeltme()))
        a.duzeltme_sifirla()
        self.assertEqual(a.duzeltme(), [0.0, 0.0, 0.0])
        import deneme_dongusu as dd
        self.assertEqual(dd.duzeltme_oku(k / "kalibrasyon" / "duzeltme.json")["dx"], 0.0)

    def test_yarim_dokunus_eskisini_silmez(self):
        k = bos_kok()
        a = Ayarlar(k)
        p = k / "kalibrasyon" / "masa_dokunuslar.json"
        ilk, y = p.read_bytes(), a.yedekle("dokun")
        p.write_text(json.dumps({"dokunuslar": [{"id": 1}] * 2}), encoding="utf-8")
        self.assertTrue(a.yarim_dokunusu_geri_al(y))
        self.assertEqual(p.read_bytes(), ilk)
        self.assertFalse(a.yarim_dokunusu_geri_al(y))


class OncekiDenemeler(unittest.TestCase):
    K = [os.path.join(KOK, "veri", "denemeler")]
    R = [os.path.join(KOK, "robot", "kayitlar")]

    def test_depodaki_butun_kayitlar_acilir(self):
        j = gecmis.liste(self.K, lambda p: p.name, 0, 1000)
        self.assertGreater(j["toplam"], 10)
        for x in j["denemeler"]:
            self.assertNotEqual(x["ad"], "Okunamadı", x)
            a = gecmis.ayrinti(self.K, self.R, x["id"], lambda p: p.name)
            d = json.loads(a["ham"])
            self.assertEqual(len(a["foto"]), sum(len(v) for v in d["goruntuler"].values()))
            self.assertTrue(a["gunluk"][-1].startswith("Sonuç: "))
            self.assertEqual(a["yaw"], d["hesaplanan"].get("yaw"))

    def test_24_aralik_ornekleri(self):
        L = {x["id"]: x for x in gecmis.liste(self.K, lambda p: None, 0, 1000)["denemeler"]}
        self.assertEqual((L["2026-12-24/135137_a7ce47"]["ad"], L["2026-12-24/135137_a7ce47"]["not"]), ("Taşındı", "hedefe 5,9 mm"))
        self.assertEqual(L["2026-12-24/134222_2198c3"]["not"], "Kameralar uyuşmadı, 6,6 mm")
        self.assertEqual(L["2026-12-24/122541_85c7c5"]["ad"], "Hedefte değil")       # "basari" yazilmis, sise 450 mm uzakta
        a = gecmis.ayrinti(self.K, self.R, "2026-12-24/123609_6af865", lambda p: None)
        self.assertEqual(len(a["gunluk"]), 4)                                        # ayni kosunun ilk denemesi karismaz

    def test_kisinin_duzeltmesi(self):
        k = bos_kok()
        kl = k / "veri" / "denemeler" / "2026-12-24" / "122541_85c7c5"
        kl.mkdir(parents=True)
        shutil.copy2(os.path.join(self.K[0], "2026-12-24", "122541_85c7c5", "deneme.json"), str(kl))
        D = sunucu.Durum(k)
        D.sonuc_yaz({"id": "2026-12-24/122541_85c7c5", "sonuc": "devrildi"})
        x = gecmis.liste(D.deneme_kokleri, lambda p: None)["denemeler"][0]
        self.assertEqual(x["ad"], "Devrildi")
        d = json.loads((kl / "deneme.json").read_text(encoding="utf-8"))
        self.assertEqual((d["sonuc"]["kaynak"], d["sonuc_gecmisi"][0]["etiket"]), ("insan", "basari"))
        self.assertRaises(sunucu.Hata, D.sonuc_yaz, {"id": "../../x", "sonuc": "devrildi"})


@unittest.skipUnless(CV2, "cv2 yok")
class BastanSona(unittest.TestCase):
    """Gercek alt surecler, gercek betikler; kol ve kameralar sahte (arayuz/sahte.py)."""

    def setUp(self):
        import sahte
        self.kok, ortam = sahte.kopya(hiz=8.0)
        self.D = sunucu.Durum(self.kok, ortam)
        self.addCleanup(lambda: (self.D.kapat(), shutil.rmtree(str(self.kok), ignore_errors=True)))

    def _bekle(self, sn=120, kosul=None):
        t = time.time()
        while not (kosul() if kosul else self.D.is_ is None):
            self.assertLess(time.time() - t, sn, "\n".join(self.D.akis["deneme"].satirlar[-15:]))
            time.sleep(0.02)

    def _kol(self):
        return json.loads((self.kok / "arayuz" / "gecici" / "sahte_durum.json").read_text(encoding="utf-8"))

    def test_tasirken_durdur_sonra_dondur(self):
        """Plan, deneme, tasirken Durdur: kol oldugu yerde kalir, sise tutucuda kalir. Sonra baslangica doner."""
        D = self.D
        D.bak(dict(PARAM))
        self._bekle()
        self.assertEqual((D.asama, D.plan["sebep"]), ("tamam", ""))
        D.baslat({})
        self._bekle(kosul=lambda: D.is_ is None or (D.is_.hareket and D.is_.hareket[1][:2] == [-213.0, -115.0]))
        time.sleep(0.1)
        D.durdur()
        self._bekle(20)
        k = self._kol()
        self.assertEqual(D.kol["sebep"], "Siz durdurdunuz.")
        self.assertTrue(k["tutuyor"])
        self.assertGreater(k["konum"][0], -200.0)                    # hedefe varmadan durdu
        self.assertGreater(k["konum"][2], 225.0)
        d = json.loads(next((self.kok / "veri" / "denemeler").glob("*/*/deneme.json")).read_text(encoding="utf-8"))
        self.assertIn(kos.DURDURMA, d["sonuc"]["aciklama"])
        time.sleep(0.5)
        self.assertEqual(self._kol()["konum"], k["konum"])
        k.update(tutuyor=False, kapali=False, kapak=[60.0, -280.0, 182.4])     # biri siseyi aldi, masaya koydu
        (self.kok / "arayuz" / "gecici" / "sahte_durum.json").write_text(json.dumps(k), encoding="utf-8")
        D.don({"onay": True})
        self._bekle(60)
        self.assertIsNone(D.kol)
        self.assertIsNone(bas.konum_farki(self._kol()["konum"], self._kol()["eklem"]))
        self.assertAlmostEqual(self._kol()["kg"], bas.TAKIM_KG)

    def test_ekran_programi_olunce_kol_durur(self):
        """Ekran programi birden kapanirsa (kapat() bile calismadan) is sureci kolu durdurur, siseyi birakmaz ve biter."""
        kod = ("import sys, time; sys.path.insert(0, sys.argv[1]); import sunucu; D = sunucu.Durum(sys.argv[2], {!r})\n"
               "D.bak({!r})\nwhile D.is_: time.sleep(0.05)\nD.baslat({{}})\n"
               "while D.is_ and D.is_.asama < 5: time.sleep(0.02)\nprint(D.is_.surec.pid, flush=True); time.sleep(60)").format(self.D.ortam, PARAM)
        p = subprocess.Popen([sys.executable, "-c", kod, os.path.join(KOK, "arayuz"), str(self.kok)], stdout=subprocess.PIPE)
        self.addCleanup(p.stdout.close)
        self.assertGreater(int(p.stdout.readline()), 0)
        p.kill()
        p.wait()
        time.sleep(2.0)
        k = self._kol()
        time.sleep(1.0)
        self.assertEqual(self._kol()["konum"], k["konum"])
        self.assertTrue(k["tutuyor"])
        self.assertGreater(k["konum"][0], -200.0)
        d = json.loads(next((self.kok / "veri" / "denemeler").glob("*/*/deneme.json")).read_text(encoding="utf-8"))
        self.assertIn(kos.DURDURMA, d["sonuc"]["aciklama"])

    def test_dokun_hesapla_yarida_birak(self):
        """Yarida kesilen dokunus eski kaydi bozmaz; tam dokunus + tarama + hesap yeni ayari yazar, eskisi listede kalir."""
        D, p = self.D, self.kok / "kalibrasyon" / "masa_dokunuslar.json"
        ilk = p.read_bytes()

        def soru():
            return D.is_ is None or D.is_.soru is not None

        def dokun(kac):
            D.kalibre({"adim": "dokun", "onay": True})
            for n in range(kac):
                self._bekle(60, soru)
                self.assertIsNotNone(D.is_, D.kal)
                D.cevap({"no": D.is_.soru_no, "v": "k"})
                self._bekle(60, lambda: D.is_ is None or D.is_.soru is not None or D.is_.v.get("kose_tamam", {}).get("no") == n)

        dokun(3)
        self._bekle(60, soru)
        self.assertRaises(sunucu.Hata, D.cevap, {"no": D.is_.soru_no, "v": "rm"})
        D.cevap({"no": D.is_.soru_no, "v": "q"})
        self._bekle(60)
        self.assertEqual((D.kal["dokun"]["durum"], p.read_bytes(), D.kol), ("olmadi", ilk, None))
        dokun(16)
        self._bekle(60)
        self.assertEqual((D.kal["dokun"]["durum"], D.kal["dokun"]["ozet"]), ("tamam", "8 köşe"))
        for adim in ("tara2", "coz", "denetle"):
            D.kalibre({"adim": adim})
            self._bekle(120)
            self.assertEqual(D.kal[adim]["durum"], "tamam", D.kal[adim])
        self.assertTrue(D.kal["coz"]["duzeltme"])                    # eski ogrenilen duzeltme: sifirlama onerilir
        self.assertEqual([x["kullanilan"] for x in D.ayar.liste()["ayarlar"]], [True, False])


if __name__ == "__main__":
    unittest.main()
