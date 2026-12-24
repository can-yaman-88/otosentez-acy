import sys, os, time, zipfile, cv2
sys.path[:0] = ["robot"]
import kameralar as km
yol = os.path.expanduser("~/Downloads/kam3.zip")
with zipfile.ZipFile(yol, "w") as z:
    for i in range(1, 7):
        if input(f"{i}. yer: siseyi koyun, telefonla cekin, Enter (bitirmek icin q): ").strip() == "q":
            break
        for ad, img in km.kareler().items():
            if img is None:
                print(ad, "kamera goruntu vermedi")
            else:
                z.writestr(f"{i}_{time.strftime('%H%M%S')}_{ad}.jpg", cv2.imencode(".jpg", img, [1, 95])[1].tobytes())
                print(ad, "tamam")
print("Hazir:", yol)
