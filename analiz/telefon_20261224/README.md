# Telefonla üçüncü kamera denemesi (24 Aralık 2026)

Soru: masanın karşı tarafına üçüncü bir kamera koymak kapağın yerini daha doğru verir mi?
Telefon (Galaxy A55) sabitlendi, şişe altı yere kondu, her yerde üst kamera, yan kamera ve telefon
birer fotoğraf çekti. Kol hareket etmedi. Aynı iş telefon yükseltildikten sonra bir kez daha yapıldı.

| | Tur 1 (`tur1/`, 13:58) | Tur 2 (`tur2/`, 14:12) |
|---|---|---|
| Telefonun yeri (robot, mm) | (371, −627), masadan 23 cm | (400, −654), masadan 38 cm |
| Damalarda hata (telefon) | 1,5 piksel | 0,8 piksel |
| Kapak nasıl ölçüldü | kapağın kenarları (yan + telefon) | etiket (telefon, dört yerde yan kamera da) |
| Üst kameranın hatası, 24 Aralık'taki kalibrasyon (yalnız k1) | ort. 2,5 mm, en çok 3,8 mm | ort. 2,1 mm, en çok 2,8 mm |
| Mercek iki sayıyla, yalnız damalardan (k1 + k2) | ort. 0,6 mm | ort. 0,6 mm, en çok 1,0 mm |

## Sonuç

- Hata neredeyse tamamen x yönünde: damaların üstünde kapak gerçekte daha +x'te, sağ kenarda daha −x'te.
- Sebep üst kameranın merceği. `robot/masa_damalari.py` tek sayı (k1) çözüyor; k1 + k2 (≈ 0,106 ve −0,199)
  yalnız damalardan çözülünce damalarda hata 0,22'den 0,16 piksele, kapakta 0,6 mm'ye iniyor.
- Etiket kapağın ortasından yalnızca ≈ 0,65 mm kaçık.
- Telefon ölçümü robotun gövdesiyle sınandı: 0,3 mm içinde. Tutucuda fark ≈ 1 mm.
- Bu düzeltme için üçüncü kamera gerekmiyor.

## Düzeltme (24 Aralık, koda ve kalibrasyona eklendi)

Yalnız damalardan çözülen k1 + k2 damaların üstünde doğru, ama damaların görmediği görüntü kenarında,
bırakma köşesinde (−213, −115), 4-5 mm şaşıyor. Bu yüzden mercek (k1, k2, k3) damalarla birlikte, yeri
telefonla ölçülen 12 kapak ve bırakma köşesindeki 2 kapakla bir kez çözüldü: `betik/mercek_coz.py`, verisi
`mercek_noktalari.json`, sonucu `kalibrasyon/ust_mercek.json`. `masa_kalibre.py` artık merceği buradan alıyor
ve çözmüyor. Kalibrasyon 23 Aralık taraması ve kalem dokunuşlarıyla yeniden çözüldü, kamera pozları bugünün
12 fotoğrafının medyanıyla yenilendi.

| İki kameralı konumun hatası | Önce (yalnız k1) | Şimdi |
|---|---|---|
| Telefonla ölçülen 12 yer | ort. 2,6 mm, en çok 4,4 mm | ort. 1,0 mm, en çok 2,5 mm |
| Üst kamera tek başına, dışarıda bırakılan kapakta | | ort. 0,8 mm, en çok 2,0 mm |

Sınırlar:

- Bu 12 yer merceğin çözümünde de kullanıldı; bağımsız sınama, robotla yeni bir denemede yapılacak.
- Bırakma köşesinde iki kamera da görüntünün kenarında. Orada konum yalnız ±3 mm güvenilir (fotoğraflardan biri çözüm dışında bırakılınca 3,3 mm şaşıyor).
- Eski kalibrasyon: `veri/masa_kalibrasyon/iki_kamera_20261224_k1.json` ve `masa_damalari_20261224_k1.json`.

## Tur 2'de fotoğraf eşleşmesi

PC'nin 1. yeri `tel_0.jpg` (14:09'daki deneme fotoğrafı), 2 → `tel_1`, 3 → `tel_2`, 4 → `tel_3` (`tel_4` aynı yer),
5 → `tel_5`, 6 → `tel_6`.

## Betikler

`betik/kam3_cek.py` iki kameranın fotoğraflarını çeker. Ötekiler depo kökünden çalışır; önce
`python analiz/telefon_20261224/betik/tel.py <telefon fotoğrafı>` telefonun yerini bulur, sonra tur 1 için
`uc2.py`, `uc9.py`, `uc12.py`, tur 2 için `yk2b.py`, `yk2c.py`. Ara sonuçlar `ara/` klasörüne yazılır.
