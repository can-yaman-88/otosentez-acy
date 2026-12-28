# -*- coding: utf-8 -*-
"""Onceki denemeler: veri/denemeler/*/*/deneme.json ve robot/kayitlar'dan ekranin gosterdigi bicim. Yalniz okur."""
import json
import math
from pathlib import Path

FOTOLAR = (("once", "ust_renk", "Önce, üst"), ("once", "yan", "Önce, yan"), ("yaklasma", "yan", "Yaklaştı"),
           ("kavra_once", "yan", "Kapanmadan önce"), ("kapali", "yan", "Kavradı"), ("kaldirma_sonrasi", "yan", "Kaldırdı"),
           ("sonra", "ust_renk", "Sonra, üst"), ("sonra", "yan", "Sonra, yan"))
HAREKET = {"baslangictan dik kalkis": "Başlangıçtan kalkış", "kabin ustu": "Şişenin üstü", "yaklasma": "Yaklaşma",
           "kapali dongu duzeltmesi": "Son düzeltme", "kavrama": "Kavrama", "dogrulama kaldirmasi": "Deneme kaldırması",
           "yerine koy": "Yerine koyma", "tasima yuksekligi": "Taşıma yüksekliği", "hedefin ustu": "Hedefin üstü",
           "hedefe birak": "Hedefe indirme", "hedeften cekil": "Hedeften çekilme", "cekil": "Çekilme",
           "baslangica dik inis": "Başlangıca iniş", "dik kalkis": "Dik kalkış"}
PROGRAM = {"basari": "Başarılı", "kayma": "Kaydı", "iska": "Tutamadı", "carpisma": "Çarptı", "iptal": "İptal",
           "dogrulanmadi": "Doğrulanmadı"}
HEDEF_PAYI = 10.0        # mm: deneme_dongusu.SISE_KAYMA_DUR; bundan uzaktaki "basari" oldugu gibi gosterilmez
DEVRILDI = "devrildi"


def tr(v, n=1):
    return "{:.{}f}".format(v, n).replace(".", ",").replace("-", "−")


def hareket_adi(e):
    if e in HAREKET:
        return HAREKET[e]
    for a, b in (("gidis", "Gidiş"), ("donus", "Dönüş"), ("tasi_ara", "Taşıma, ara nokta")):
        if e.startswith(a):
            return "{} {}".format(b, e.split()[-1])
    return e[:1].upper() + e[1:]


def _oku(yol):
    with open(yol, encoding="utf-8") as f:
        return json.load(f)


def klasorler(kokler):
    """Butun denemeler, en yeni once: [(kimlik, klasor)]. kimlik: '2026-12-24/130621_de7f09'."""
    out = {}
    for kok in kokler:
        for p in Path(kok).glob("*/*/deneme.json"):
            out.setdefault("{}/{}".format(p.parent.parent.name, p.parent.name), p.parent)
    return sorted(out.items(), reverse=True)


def sonuc_yazisi(d):
    """(baslik, aciklama, renk) kisaca: ne oldu."""
    s = d.get("sonuc") or {}
    e, a, u = s.get("etiket"), s.get("aciklama") or "", d.get("uygulanan") or {}
    kayma = u.get("sise_kaymasi_mm")
    uzak = "hedefe {} mm".format(tr(kayma)) if kayma is not None and u.get("tasindi") else ""
    if DEVRILDI in a.lower() and e != "iptal":
        return "Devrildi", uzak
    if e == "basari":
        if s.get("kaynak") != "insan" and uzak and kayma > HEDEF_PAYI:
            return "Hedefte değil", 'Program "başarılı" yazmış'
        if u.get("tasindi", True):
            return "Taşındı", uzak
        return "Kaldırdı", "aldığı yere koydu"
    if e != "iptal":
        return PROGRAM.get(e, "Belirsiz"), "" if s.get("kaynak") == "insan" else a.split(" | ")[0]
    b = d.get("algilama") or {}
    if "ekrandan durduruldu" in a:
        return "Durduruldu", "siz durdurdunuz"
    if b.get("tutarli") is False:
        yuk, yan = b.get("yukseklik_farki_mm") or 0.0, b.get("yan_sutun_farki_mm") or 0.0
        return "Olmadı", "Kameralar uyuşmadı, {} mm".format(tr(abs(yan if abs(yan) > 3 else yuk)))
    for ara, yaz in (("şişe bulunamadı", "Şişe bulunamadı"), ("düzeltme hareketi ön", "Son düzeltme geçmedi, şişeyi tutmadan döndü"),
                     ("ön kontrol ya da kuru", "Yol sınaması geçmedi, kol oynamadı"), ("görüntü gelmedi", "Kamera görüntüsü gelmedi")):
        if ara in a:
            return "Olmadı", yaz
    return "Olmadı", a.split(";")[0][:90]


def _foto(d):
    g = d.get("goruntuler") or {}
    return [(g[an][kam], ad) for an, kam, ad in FOTOLAR if (g.get(an) or {}).get(kam)]


def liste(kokler, yol_yap, ilk=0, adet=40):
    """Listedeki satirlar. yol_yap(dosya) -> ekranin isteyecegi adres (dosya yoksa None)."""
    out, hepsi = [], klasorler(kokler)
    for kimlik, kl in hepsi[ilk:ilk + adet]:
        try:
            d = _oku(kl / "deneme.json")
            baslik, not_ = sonuc_yazisi(d)
            fot = _foto(d)
            f = next((x for x, ad in fot if ad == "Önce, yan"), fot[0][0] if fot else None)
            out.append({"id": kimlik, "zaman": d["zaman"][:19], "ad": baslik, "not": not_, "foto": yol_yap(kl / f) if f else None})
        except (OSError, ValueError, KeyError, TypeError) as e:
            out.append({"id": kimlik, "zaman": "", "ad": "Okunamadı", "not": str(e)[:80], "foto": None})
    return {"denemeler": out, "toplam": len(hepsi)}


def _kosu_olaylari(kosu_kokleri, d, ayni_kosu):
    """Bu denemeye ait olaylar: ayni kosunun oteki denemelerinin zamanlarina gore bolunur."""
    kid = d.get("kosu_id")
    dosya = next((p for k in kosu_kokleri for p in Path(k).glob("*/{}.jsonl".format(kid))), None) if kid else None
    if dosya is None:
        return []
    with open(dosya, encoding="utf-8") as f:
        ol = []
        for s in f:
            try:
                ol.append(json.loads(s))
            except ValueError:                # yarida kesilmis son satir
                pass
    ilk = not any(z < d["zaman"] for z in ayni_kosu)
    son = min((z for z in ayni_kosu if z > d["zaman"]), default=None)
    return [e for e in ol if (ilk or e["zaman"] >= d["zaman"]) and (son is None or e["zaman"] < son)]


def _gunluk_ve_yol(d, olaylar):
    """Kayitlardan gunluk satirlari, hareket tablosu ve kolun gercekten gittigi yol (ustten)."""
    a, u, s = d.get("algilama") or {}, d.get("uygulanan") or {}, d.get("sonuc") or {}
    olc, kal, duz = u.get("olcumler") or [], u.get("kalkis") or {}, u.get("duzeltmeler") or []
    gun, har, once, tasima = [], [], [], []
    tuttu = birakti = False
    onk = kuru = 0
    sise = None
    if a.get("xyz"):
        sise = "Şişe: X {} · Y {} · Z {} mm, {}".format(*(tr(v) for v in a["xyz"]), "iki kamerayla" if a.get("tutarli") else "yalnız üst kamerayla")

    def saat(e):
        return "[{}] ".format(e["zaman"][11:19])

    for e in olaylar:
        t = e.get("tur")
        if t == "kosu_basladi":
            gun.append(saat(e) + "Koşu başladı: en çok {} deneme{}".format(e.get("n", "?"), ", şişe {} g".format(tr(e["kg"] * 1000)) if e.get("kg") else ""))
            continue
        if t == "baglanti":
            gun.append(saat(e) + "Kola bağlandı: hata {}, uyarı {}, takım {} g".format(e.get("error"), e.get("warn"), tr((e.get("takim_kg") or 0) * 1000, 0)))
            continue
        if sise:
            gun.append(sise)
            sise = None
        if t == "on_kontrol" and e.get("sonuc") == "tamam":
            onk += 1
            continue
        if t == "komut" and e.get("kuru"):
            kuru += 1
            if e.get("kod") or e.get("error"):
                gun.append(saat(e) + "Yol sınamasında reddedildi: {}".format(hareket_adi(e["etiket"])))
            continue
        if onk and t == "kuru_calistirma":
            gun.append(saat(e) + "Ön kontrol: {} nokta uygun".format(onk))
        if t == "kuru_calistirma":
            onk = 0
            if e.get("sonuc") == "tamam":
                gun.append(saat(e) + "Yol sınaması: kontrolcü {} kabul etti".format("hareketi" if kuru == 1 else "{} hareketin hepsini".format(kuru)))
            else:
                gun.append(saat(e) + "Yol sınaması geçmedi" + (": " + e["atlama_sebebi"] if e.get("atlama_sebebi") else ""))
            kuru = 0
        elif t == "tutucu":
            tuttu = e.get("eylem") == "kapat"
            gun.append(saat(e) + ("Tutucu kapandı" if tuttu else "Tutucu açıldı") + ("" if not e.get("kod") else " (kod {})".format(e["kod"])))
        elif t == "yuk":
            gun.append(saat(e) + "Yük: {} g ({})".format(tr(e["toplam_kg"] * 1000), "şişeyle" if e.get("nesne_kg") else "tutucu boş"))
        elif t == "on_kontrol":
            gun.append(saat(e) + "Ön kontrol geçmedi: {} ({})".format(hareket_adi(e.get("etiket", "")), e.get("sonuc")))
        elif t == "kontrolcu_hatasi":
            gun.append(saat(e) + "Kontrolcü hatası {}{}".format(e.get("kod"), ": " + e["aciklama"] if e.get("aciklama") else ""))
        elif t == "komut":
            ad, etk = hareket_adi(e["etiket"]), e["etiket"]
            iyi = not e.get("kod") and not e.get("error")
            har.append([e["zaman"][11:19], ad] + [round(float(e[k]), 1) for k in ("x", "y", "z", "yaw", "speed")])
            gun.append(saat(e) + ad + (": tamam" if iyi else ": OLMADI (kod {}, hata {})".format(e.get("kod"), e.get("error"))))
            p = [round(float(e["x"]), 1), round(float(e["y"]), 1)]
            if tuttu:
                if not tasima and once:
                    tasima.append(once[-1])
                tasima.append(p)
            elif not birakti and not tasima and not etk.startswith(("donus", "baslangica", "cekil")):
                once.append(p)
            birakti = birakti or bool(tasima and not tuttu)
            i = {"yaklasma": 0}.get(etk, 1 + sum(h[1] == ad for h in har[:-1]) if etk == "kapali dongu duzeltmesi" else None)
            if i is not None and i < len(olc):
                o = olc[i]
                if o.get("kapanma_mm") is not None:
                    gun.append("Parmaklar kapaktan {} mm kaçık{}".format(tr(o["kapanma_mm"]), ", düzeltiliyor" if i < len(duz) else ", düzeltme gerekmiyor"))
                else:
                    gun.append("Parmaklar yan kamerada görülmedi" + (": " + o["parmak_sebep"] if o.get("parmak_sebep") else ""))
            if etk == "dogrulama kaldirmasi" and kal.get("olculen_px") is not None:
                gun.append("Kalkış: ölçülen {} px, beklenen {} px".format(tr(kal["olculen_px"]), tr(kal["beklenen_px"])))
    if sise:
        gun.append(sise)
    if a.get("tutarli") is False:
        gun.append("Kameralar uyuşmadı: yükseklik {} mm, yan {} mm".format(tr(a["yukseklik_farki_mm"]), tr(a["yan_sutun_farki_mm"])))
    gun.append("Sonuç: {}{}".format(PROGRAM.get(s.get("etiket"), s.get("etiket")), " | " + s["aciklama"] if s.get("aciklama") else ""))
    return gun, har, {"once": once, "tasima": tasima}


def ayrinti(kokler, kosu_kokleri, kimlik, yol_yap):
    """Tek denemenin butun ayrintilari."""
    hepsi = dict(klasorler(kokler))
    kl = hepsi[kimlik]
    d = _oku(kl / "deneme.json")
    ayni = []
    for kid, k in hepsi.items():
        if kid.split("/")[0] == kimlik.split("/")[0] and kid != kimlik:
            try:
                o = _oku(k / "deneme.json")
            except (OSError, ValueError):
                continue
            if o.get("kosu_id") == d.get("kosu_id"):
                ayni.append(o["zaman"])
    olaylar = _kosu_olaylari(kosu_kokleri, d, ayni)
    gun, har, yol = _gunluk_ve_yol(d, olaylar)
    cikti = kl / "cikti.txt"                      # ekrandan baslatilan denemede programin kendi yazdigi
    if cikti.exists():
        gun = cikti.read_text(encoding="utf-8").splitlines()
    a, h, u, s = d.get("algilama") or {}, d.get("hesaplanan") or {}, d.get("uygulanan") or {}, d.get("sonuc") or {}
    kal, sure = u.get("kalkis") or {}, None
    if har:
        def sn(z):
            return int(z[:2]) * 3600 + int(z[3:5]) * 60 + int(z[6:8])
        sure = (sn(har[-1][0]) - sn(d["zaman"][11:19])) % 86400
    baslik, not_ = sonuc_yazisi(d)
    kavra = next((x for x in h.get("duraklar") or [] if x[0] == "kavra"), None)
    kg = next((e["kg"] for e in olaylar if e.get("tur") == "kosu_basladi" and e.get("kg")), None)
    return {
        "id": kimlik, "zaman": d["zaman"][:19], "ad": baslik, "not": not_, "etiket": s.get("etiket"), "devrildi": baslik == "Devrildi",
        "program": PROGRAM.get(((d.get("sonuc_gecmisi") or [s])[0] or {}).get("etiket")), "kaynak": s.get("kaynak"),
        "sise": a.get("xyz"), "uzaklik": math.hypot(a["xyz"][0], a["xyz"][1]) if a.get("xyz") else None,
        "yukseklik_farki": a.get("yukseklik_farki_mm"), "yan_farki": a.get("yan_sutun_farki_mm"),
        "yaw": h.get("yaw"), "kavrama_z": kavra[3] if kavra else None, "ogrenilen": h.get("duzeltme"), "hedef": h.get("hedef"),
        "parmak": [o.get("kapanma_mm") for o in u.get("olcumler") or []],
        "duzeltme": u.get("dongu_toplam") if any(u.get("duzeltmeler") or []) else None,
        "kalkis": round(100 * kal["oran"]) if kal.get("oran") is not None else None,
        "hedefe": u.get("sise_kaymasi_mm") if u.get("tasindi") else None, "sure": sure, "gram": kg * 1000 if kg else None,
        "surum": (d.get("git_surumu") or "").replace("+degisik", ""),
        "foto": [{"yol": yol_yap(kl / f), "ad": ad} for f, ad in _foto(d)],
        "yol": yol, "hareketler": har, "gunluk": gun, "ham": json.dumps(d, ensure_ascii=False, indent=1)}


def son_ust_foto(kokler):
    """Kayitlardaki en yeni ust kamera fotografi (ekran ilk acildiginda masayi gostermek icin) ya da None."""
    for _, kl in klasorler(kokler)[:20]:
        for ad in ("sonra_ust_renk.png", "once_ust_renk.png"):
            if (kl / ad).exists():
                return kl / ad
    return None
