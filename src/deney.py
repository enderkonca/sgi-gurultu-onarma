"""Deney düzeneği.

  Doğrulama:  python -m src.deney dogrulama --veri data/Set12 --cikti sonuclar
     - Her görüntüye 7 gürültü sınıfı x 3 şiddet x T tekrar uygulanır.
     - Her bozuk görüntüde tüm aday filtreler denenir (PSNR, SSIM).
     - Her gürültü sınıfı için ortalama PSNR'ı en yüksek filtre seçilir (secim.json).
     - "Tek filtre" taban çizgisi: tüm sınıflarda ortalaması en yüksek TEK filtre.
     - Tanıma ağacı eğitilir; başarısı görüntü bazlı GroupKFold ile (OOF) ölçülür.

  Test (bir kez):  python -m src.deney test --veri data/BSD68 --cikti sonuclar
     - Doğrulamadan bağımsız görüntüler ve farklı tohum.
     - Kilit dosyası: ikinci kez çalıştırılırsa hata verir.
"""
import argparse
import glob
import json
import os
import time
from multiprocessing import Pool

import joblib
import numpy as np
import pandas as pd
from PIL import Image
from skimage.metrics import peak_signal_noise_ratio, structural_similarity

from .filtreler import ADAYLAR, uygula
from .gurultu import SEVIYELER, SINIFLAR, gurultu_ekle
from .tanima import OZNITELIKLER, oznitelik, siniflandirici_olustur

TOHUM = {"dogrulama": 42, "test": 2026}


def goruntu_oku(yol, kucult=None):
    im = Image.open(yol).convert("L")
    if kucult:
        im = im.resize((im.width // kucult, im.height // kucult), Image.BILINEAR)
    return np.asarray(im, dtype=np.float64)


def _isle(is_):
    yol, gi, sinif, li, tekrar, taban, kucult, filtreler = is_
    f = goruntu_oku(yol, kucult)
    rng = np.random.default_rng([taban, gi, SINIFLAR.index(sinif), li, tekrar])
    g = gurultu_ekle(f, sinif, SEVIYELER[sinif][li], rng)
    anahtar = dict(goruntu=os.path.basename(yol), sinif=sinif, seviye=li, tekrar=tekrar)
    satirlar = []
    for ad in filtreler:
        h = uygula(g, ad)
        satirlar.append(dict(**anahtar, filtre=ad,
                             psnr=peak_signal_noise_ratio(f, h, data_range=255),
                             ssim=structural_similarity(f, h, data_range=255)))
    return satirlar, dict(**anahtar, **oznitelik(g))


def calistir(yollar, taban, tekrar, kucult, is_sayisi, filtreler=None):
    filtreler = filtreler or list(ADAYLAR)
    isler = [(y, gi, s, li, t, taban, kucult, filtreler)
             for gi, y in enumerate(yollar) for s in SINIFLAR
             for li in range(len(SEVIYELER[s])) for t in range(tekrar)]
    print(f"{len(yollar)} görüntü, {len(isler)} bozuk örnek, {len(filtreler)} filtre "
          f"-> {len(isler) * len(filtreler)} onarım")
    t0 = time.time()
    with Pool(is_sayisi or os.cpu_count()) as p:
        sonuc = []
        for i, r in enumerate(p.imap_unordered(_isle, isler, chunksize=4), 1):
            sonuc.append(r)
            if i % max(1, len(isler) // 10) == 0:
                print(f"  {i}/{len(isler)}  ({time.time() - t0:.0f} sn)", flush=True)
    filtre_df = pd.DataFrame([s for r, _ in sonuc for s in r])
    ozn_df = pd.DataFrame([o for _, o in sonuc])
    return filtre_df, ozn_df


def _yollar(veri, en_fazla):
    yollar = sorted(glob.glob(os.path.join(veri, "*.png")))
    if not yollar:
        raise SystemExit(f"{veri} içinde .png bulunamadı")
    return yollar[:en_fazla] if en_fazla else yollar


def dogrulama(a):
    os.makedirs(a.cikti, exist_ok=True)
    fdf, odf = calistir(_yollar(a.veri, a.en_fazla), TOHUM["dogrulama"], a.tekrar, a.kucult, a.is_sayisi)
    fdf.to_csv(os.path.join(a.cikti, "dogrulama_filtre.csv"), index=False)
    odf.to_csv(os.path.join(a.cikti, "dogrulama_oznitelik.csv"), index=False)

    # 1) Filtre seçimi (yalnızca doğrulama verisiyle)
    tablo = fdf.groupby(["sinif", "filtre"])[["psnr", "ssim"]].mean().reset_index()
    secim = {s: tablo[tablo.sinif == s].sort_values("psnr").iloc[-1].filtre for s in SINIFLAR}
    tek = fdf.groupby("filtre").psnr.mean().idxmax()
    tablo.pivot(index="filtre", columns="sinif", values="psnr")[SINIFLAR].round(2).to_csv(
        os.path.join(a.cikti, "dogrulama_psnr_tablosu.csv"))

    # 2) Tanıma ağacı: görüntü bazlı katlarla OOF başarı, sonra tüm doğrulamayla eğitim
    from sklearn.metrics import accuracy_score, confusion_matrix
    from sklearn.model_selection import GroupKFold
    from sklearn.tree import export_text
    X, y, grup = odf[OZNITELIKLER].values, odf.sinif.values, odf.goruntu.values
    oof = np.empty(len(y), dtype=object)
    n_kat = min(5, len(set(grup)))
    for tr, va in GroupKFold(n_kat).split(X, y, grup):
        oof[va] = siniflandirici_olustur().fit(X[tr], y[tr]).predict(X[va])
    oof_basari = accuracy_score(y, oof)
    km = pd.DataFrame(confusion_matrix(y, oof, labels=SINIFLAR), index=SINIFLAR, columns=SINIFLAR)
    km.to_csv(os.path.join(a.cikti, "dogrulama_karisiklik_oof.csv"))
    model = siniflandirici_olustur().fit(X, y)
    joblib.dump(model, os.path.join(a.cikti, "tanima_agaci.joblib"))
    with open(os.path.join(a.cikti, "tanima_agaci.txt"), "w") as fp:
        fp.write(export_text(model, feature_names=OZNITELIKLER, decimals=3))

    json.dump({"sinif_filtre": secim, "tek_filtre": tek, "oof_tanima_basarisi": oof_basari,
               "kat_sayisi": n_kat, "goruntu_sayisi": int(len(set(grup))), "tekrar": a.tekrar},
              open(os.path.join(a.cikti, "secim.json"), "w"), indent=2, ensure_ascii=False)

    print("\n=== DOĞRULAMA ÖZETİ ===")
    for s in SINIFLAR:
        print(f"  {s:10s} -> {secim[s]:38s} PSNR {tablo[(tablo.sinif == s) & (tablo.filtre == secim[s])].psnr.iloc[0]:.2f}")
    print(f"  Tek filtre taban çizgisi: {tek}")
    print(f"  Tanıma OOF başarısı ({n_kat} kat, görüntü bazlı): {oof_basari:.3f}")
    print("  OOF karışıklık matrisi (satır gerçek, sütun tahmin):")
    print(km.to_string())


def test(a):
    kilit = os.path.join(a.cikti, "test.kilit")
    if os.path.exists(kilit):
        raise SystemExit(f"Test daha önce açılmış ({kilit}). Test yalnızca bir kez çalıştırılır.")
    secim = json.load(open(os.path.join(a.cikti, "secim.json")))
    model = joblib.load(os.path.join(a.cikti, "tanima_agaci.joblib"))
    open(kilit, "w").write(time.strftime("%Y-%m-%d %H:%M:%S") + "\n")

    fdf, odf = calistir(_yollar(a.veri, a.en_fazla), TOHUM["test"], 1, a.kucult, a.is_sayisi)
    fdf.to_csv(os.path.join(a.cikti, "test_filtre.csv"), index=False)
    odf["tahmin"] = model.predict(odf[OZNITELIKLER].values)
    odf.to_csv(os.path.join(a.cikti, "test_oznitelik.csv"), index=False)

    k = ["goruntu", "sinif", "seviye", "tekrar"]
    df = odf[k + ["tahmin"]].copy()
    sec = secim["sinif_filtre"]

    def _al(filtre_sutun, ad):
        m = df.merge(fdf, left_on=k + [filtre_sutun], right_on=k + ["filtre"], how="left")
        return m[["psnr", "ssim"]].add_suffix("_" + ad).set_index(df.index)

    df["f_gurultulu"], df["f_tek"] = "yok", secim["tek_filtre"]
    df["f_adaptif"], df["f_kahin"] = df.tahmin.map(sec), df.sinif.map(sec)
    parcalar = [_al("f_gurultulu", "gurultulu"), _al("f_tek", "tek_filtre"),
                _al("f_adaptif", "adaptif"), _al("f_kahin", "kahin")]
    tavan = fdf.groupby(k)[["psnr", "ssim"]].max().add_suffix("_tavan").reset_index()
    df = pd.concat([df] + parcalar, axis=1).merge(tavan, on=k)
    df["dogru"] = df.sinif == df.tahmin
    df.to_csv(os.path.join(a.cikti, "test_ornek_bazli.csv"), index=False)

    yontemler = ["gurultulu", "tek_filtre", "adaptif", "kahin", "tavan"]
    def _ozet(gr):
        r = {f"psnr_{y}": gr[f"psnr_{y}"].mean() for y in yontemler}
        r.update({f"ssim_{y}": gr[f"ssim_{y}"].mean() for y in yontemler})
        r["tanima"] = gr.dogru.mean()
        r["n"] = len(gr)
        return pd.Series(r)
    ozet = df.groupby("sinif").apply(_ozet).reindex(SINIFLAR)
    ozet.loc["TUMU"] = _ozet(df)
    ozet.round(4).to_csv(os.path.join(a.cikti, "test_ozet.csv"))
    df.groupby(["sinif", "seviye"]).apply(_ozet).round(4).to_csv(os.path.join(a.cikti, "test_ozet_seviye.csv"))

    from sklearn.metrics import confusion_matrix
    km = pd.DataFrame(confusion_matrix(df.sinif, df.tahmin, labels=SINIFLAR), index=SINIFLAR, columns=SINIFLAR)
    km.to_csv(os.path.join(a.cikti, "test_karisiklik.csv"))
    pd.set_option("display.width", 200)
    print("\n=== TEST ÖZETİ (PSNR dB) ===")
    print(ozet[[f"psnr_{y}" for y in yontemler] + ["tanima", "n"]].round(2).to_string())
    print("\nKarışıklık matrisi (satır gerçek, sütun tahmin):")
    print(km.to_string())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("asama", choices=["dogrulama", "test"])
    p.add_argument("--veri", required=True)
    p.add_argument("--cikti", default="sonuclar")
    p.add_argument("--tekrar", type=int, default=2, help="doğrulamada her örneğin tekrar sayısı")
    p.add_argument("--en_fazla", type=int, default=None, help="yalnızca deneme için: ilk N görüntü")
    p.add_argument("--kucult", type=int, default=None, help="yalnızca deneme için: görüntüyü N kat küçült")
    p.add_argument("--is_sayisi", type=int, default=None, help="paralel süreç sayısı (varsayılan: tüm çekirdekler)")
    a = p.parse_args()
    dogrulama(a) if a.asama == "dogrulama" else test(a)


if __name__ == "__main__":
    main()
