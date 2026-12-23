
import json
import re
from pathlib import Path

DOSYA = Path.cwd() / "alisveris.json"

YARDIM = """Komutlar:
  3 süt ekle          Listeye 3 süt ekle
  1 süt sil           Miktarı 1 azalt
  süt sil             Ürünü tamamen sil
  süt fiyat 20,50     Birim fiyatı gir
  süt öncelik 1       1: gerekli, 2: normal, 3: bekleyebilir
  süt alındı          Ürünün tamamını alındı işaretle
  süt geri al        Alındı işaretini kaldır
  bütçe 50            Bütçeyi 50 TL yap
  liste              Tüm ürünleri göster
  kalan              Alınmamış ürünleri göster
  toplam             Harcamayı ve bütçeyi göster
  plan               Yalnızca tam miktarı sığan ürünleri öner
  plan esnek         Bütçeye sığan miktarı öner
  yardım             Komutları göster
  çık                Programı kapat"""


def yeni_urun(miktar):
    return {
        "miktar": miktar,
        "alindi": False,
        "fiyat": None,
        "oncelik": 2,
    }


def yukle():
    if not DOSYA.exists():
        return {"urunler": {}, "butce": None}

    ham = json.loads(DOSYA.read_text(encoding="utf-8"))
    if not isinstance(ham, dict):
        raise ValueError("Kayıt biçimi tanınmadı.")

    if isinstance(ham.get("urunler"), dict):
        eski_urunler = ham["urunler"]
        butce = ham.get("butce")
    else:
        eski_urunler = ham
        butce = None

    if butce is not None and (type(butce) is not int or butce < 0):
        raise ValueError("Kayıttaki bütçe geçersiz.")

    urunler = {}
    for ad, bilgi in eski_urunler.items():
        if type(bilgi) is int:
            urun = yeni_urun(bilgi)
        elif isinstance(bilgi, dict) and "miktar" in bilgi:
            urun = yeni_urun(bilgi["miktar"])
            for alan in ("alindi", "fiyat", "oncelik"):
                if alan in bilgi:
                    urun[alan] = bilgi[alan]
        else:
            raise ValueError(f"Kayıttaki ürün tanınmadı: {ad}")

        miktar = urun["miktar"]
        fiyat = urun["fiyat"]
        if (
            type(miktar) is not int
            or miktar < 1
            or type(urun["alindi"]) is not bool
            or urun["oncelik"] not in (1, 2, 3)
            or (fiyat is not None and (type(fiyat) is not int or fiyat < 0))
        ):
            raise ValueError(f"Kayıttaki ürün bilgisi geçersiz: {ad}")

        urunler[ad] = urun

    return {"urunler": urunler, "butce": butce}


def kaydet(veri):
    gecici = DOSYA.with_suffix(".tmp")
    gecici.write_text(
        json.dumps(veri, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    gecici.replace(DOSYA)


def kurus(metin):
    if not re.fullmatch(r"[0-9]+(?:[,.][0-9]{1,2})?", metin):
        raise ValueError("Tutarı 20 veya 20,50 gibi yaz.")
    lira, _, ondalik = metin.replace(",", ".").partition(".")
    return int(lira) * 100 + int(ondalik.ljust(2, "0"))


def tl(tutar):
    isaret = "-" if tutar < 0 else ""
    lira, kalan = divmod(abs(tutar), 100)
    return f"{isaret}{lira},{kalan:02d} TL"


def maliyet(urun):
    return urun["miktar"] * (urun["fiyat"] or 0)


def liste_goster(urunler, sadece_kalan=False):
    gosterilen = False

    for ad, urun in sorted(urunler.items()):
        if sadece_kalan and urun["alindi"]:
            continue

        gosterilen = True
        isaret = "✓" if urun["alindi"] else "○"
        fiyat = urun["fiyat"]
        fiyat_yazisi = "fiyat yok" if fiyat is None else f"{tl(fiyat)}/adet"
        print(
            f"{isaret} {urun['miktar']} × {ad} — "
            f"{fiyat_yazisi}, öncelik {urun['oncelik']}"
        )

    if not gosterilen:
        print("Alınacak ürün kalmadı." if sadece_kalan else "Liste boş.")


def toplam_goster(veri):
    urunler = veri["urunler"]
    alinan = sum(maliyet(u) for u in urunler.values() if u["alindi"])
    kalan = sum(maliyet(u) for u in urunler.values() if not u["alindi"])
    toplam = alinan + kalan

    print(f"Alınanlar: {tl(alinan)}")
    print(f"Kalanlar: {tl(kalan)}")
    print(f"Bilinen toplam: {tl(toplam)}")

    butce = veri["butce"]
    if butce is not None:
        fark = butce - toplam
        if fark < 0:
            print(f"Tüm liste alınırsa bütçe aşımı: {tl(-fark)}")
        else:
            print(f"Tüm liste alınırsa bütçeden kalan: {tl(fark)}")

    fiyatsiz = [ad for ad, u in urunler.items() if u["fiyat"] is None]
    if fiyatsiz:
        print("Toplama katılmayan fiyatsız ürünler: " + ", ".join(fiyatsiz))


def plan_goster(veri, esnek=False):
    butce = veri["butce"]
    urunler = veri["urunler"]

    if butce is None:
        print("Önce bütçe gir. Örnek: bütçe 50")
        return

    harcanan = sum(maliyet(u) for u in urunler.values() if u["alindi"])
    kalan_para = max(0, butce - harcanan)
    print(f"Plan için kullanılabilir bütçe: {tl(kalan_para)}")

    if harcanan > butce:
        print(f"Bütçe zaten {tl(harcanan - butce)} aşıldı.")

    if any(u["alindi"] and u["fiyat"] is None for u in urunler.values()):
        print("Uyarı: Alınmış bazı ürünlerin fiyatı bilinmiyor; plan tahminidir.")

    bekleyenler = [(ad, u) for ad, u in urunler.items() if not u["alindi"]]
    if not bekleyenler:
        print("Planlanacak ürün yok.")
        return

    for ad, urun in sorted(bekleyenler, key=lambda x: (x[1]["oncelik"], x[0])):
        miktar = urun["miktar"]
        fiyat = urun["fiyat"]

        if fiyat is None:
            print(f"? {ad}: fiyat girilmediği için plana alınmadı.")
            continue

        alinabilir = miktar
        if miktar * fiyat > kalan_para:
            alinabilir = kalan_para // fiyat if esnek else 0

        if alinabilir:
            tutar = alinabilir * fiyat
            kalan_para -= tutar
            print(f"✓ {alinabilir} × {ad}: {tl(tutar)}")

        if alinabilir < miktar:
            print(f"– {miktar - alinabilir} × {ad} sonraya kaldı.")

    print(f"Plan sonrası kalan: {tl(kalan_para)}")


def komut_isle(komut, veri):
    urunler = veri["urunler"]

    if komut == "yardım":
        print(YARDIM)
        return False
    if komut in ("liste", "kalan"):
        liste_goster(urunler, sadece_kalan=(komut == "kalan"))
        return False
    if komut == "toplam":
        toplam_goster(veri)
        return False
    if komut in ("plan", "plan esnek"):
        plan_goster(veri, esnek=(komut == "plan esnek"))
        return False

    if komut.startswith("bütçe "):
        veri["butce"] = kurus(komut.split(" ", 1)[1])
        return True

    eslesme = re.fullmatch(r"(.+) (fiyat|öncelik) (\S+)", komut)
    if eslesme:
        ad, islem, deger = eslesme.groups()
        if ad not in urunler:
            raise ValueError(f"Listede {ad} yok.")
        if islem == "fiyat":
            urunler[ad]["fiyat"] = kurus(deger)
        else:
            if deger not in ("1", "2", "3"):
                raise ValueError("Öncelik 1, 2 veya 3 olmalı.")
            urunler[ad]["oncelik"] = int(deger)
        return True

    eslesme = re.fullmatch(r"(.+) (alındı|geri al)", komut)
    if eslesme:
        ad, islem = eslesme.groups()
        if ad not in urunler:
            raise ValueError(f"Listede {ad} yok.")
        urunler[ad]["alindi"] = islem == "alındı"
        return True

    eslesme = re.fullmatch(r"(?:(-?[0-9]+) )?(.+) (ekle|sil)", komut)
    if eslesme:
        adet, ad, islem = eslesme.groups()
        miktar = int(adet) if adet is not None else 1
        if miktar < 1:
            raise ValueError("Miktar en az 1 olmalı.")

        if islem == "ekle":
            if ad not in urunler:
                urunler[ad] = yeni_urun(miktar)
            elif urunler[ad]["alindi"]:
                raise ValueError("Önce 'ürün geri al' yaz, sonra miktarı artır.")
            else:
                urunler[ad]["miktar"] += miktar
        else:
            if ad not in urunler:
                raise ValueError(f"Listede {ad} yok.")
            if adet is None or miktar >= urunler[ad]["miktar"]:
                del urunler[ad]
            else:
                urunler[ad]["miktar"] -= miktar
        return True

    raise ValueError("Komut tanınmadı. Örnekler için 'yardım' yaz.")


def main():
    try:
        veri = yukle()
    except (OSError, ValueError) as hata:
        print(f"Kayıt açılamadı: {hata}")
        print("Mevcut dosya değiştirilmedi.")
        return

    print("Alışveriş listesi — komutlar için 'yardım' yaz.")

    while True:
        try:
            metin = input("\n> ")
        except (EOFError, KeyboardInterrupt):
            break

        komut = " ".join(metin.translate(str.maketrans("Iİ", "ıi")).lower().split())
        if komut == "çık":
            break
        if not komut:
            continue

        try:
            if komut_isle(komut, veri):
                kaydet(veri)
                print("Kaydedildi.")
        except ValueError as hata:
            print(hata)
        except OSError as hata:
            print(f"Değişiklik bu oturumda var ama dosyaya kaydedilemedi: {hata}")


if __name__ == "__main__":
    main()
