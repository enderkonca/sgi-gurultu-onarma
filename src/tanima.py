"""Gürültü türü tanıma: elle tasarlanmış, yorumlanabilir öznitelikler + karar ağacı.

Öznitelikler ders konularına dayanır:
- Histogram: 0 ve 255 düzeylerindeki yığılma (dürtü gürültüsü).
- Sıra istatistiği: 3x3 medyandan çok farklı olan yalıtılmış uç pikseller.
- Düz bölge analizi (Gonzalez'in "küçük düz şerit" yöntemi): düz bölgelerdeki komşu piksel
  farklarının basıklığı (kurtosis) Gauss ile düzgün dağılımı ayırır.
- Gürültü std kestirimi (Immerkær 1996, Laplasyen tabanlı maske).
- Frekans alanı: Fourier spektrumundaki keskin tepeler (periyodik gürültü).
"""
import numpy as np
from scipy import ndimage as ndi
from scipy.stats import kurtosis

from .filtreler import tepe_bul

OZNITELIKLER = ["oran_255", "oran_0", "yalitik_255", "yalitik_0", "sigma", "basiklik", "tepe_skor"]

# v2 (ön kayıt 2): görüntü içeriğine bağlı oran_255 ve oran_0 çıkarıldı. Sebep: doymuş (255) bölgesi
# olan görüntülerde oran_255 > 0,045 kuralı Gauss/düzgün gürültüyü "tuz" sanıyordu (BSD68 hata analizi).
OZNITELIKLER_V2 = ["yalitik_255", "yalitik_0", "sigma", "basiklik", "tepe_skor"]
SURUMLER = {"v1": OZNITELIKLER, "v2": OZNITELIKLER_V2}

_IMMERKAER = np.array([[1, -2, 1], [-2, 4, -2], [1, -2, 1]], dtype=np.float64)


def sigma_kestir(g):
    """Immerkær (1996) hızlı gürültü std kestirimi."""
    H, W = g.shape
    t = np.abs(ndi.convolve(g, _IMMERKAER, mode="reflect"))[1:-1, 1:-1]
    return float(np.sqrt(np.pi / 2) * t.sum() / (6 * (W - 2) * (H - 2)))


def oznitelik(g, uc_fark=40.0, duz_yuzde=20):
    g = g.astype(np.float64)
    med = ndi.median_filter(g, 3, mode="reflect")
    yal255 = (g >= 255) & (g - med > uc_fark)
    yal0 = (g <= 0) & (med - g > uc_fark)

    # Dürtü pikselleri medyanla değiştirilip kalan gürültünün std'si kestirilir
    temiz = np.where(yal255 | yal0, med, g)
    sigma = sigma_kestir(temiz)

    # Düz bölgeler: hafif yumuşatılmış görüntüde gradyanı en düşük %duz_yuzde pikseller
    s = ndi.gaussian_filter(temiz, 2.0)
    grad = np.hypot(ndi.sobel(s, 0), ndi.sobel(s, 1))
    duz = grad <= np.percentile(grad, duz_yuzde)
    fark = temiz[:, 1:] - temiz[:, :-1]
    gecerli = duz[:, 1:] & duz[:, :-1] & (g[:, 1:] > 0) & (g[:, 1:] < 255) & (g[:, :-1] > 0) & (g[:, :-1] < 255)
    f = fark[gecerli]
    basiklik = float(kurtosis(f, fisher=True)) if f.size > 100 else 0.0

    _, tepe = tepe_bul(g)
    return {
        "oran_255": float((g >= 255).mean()),
        "oran_0": float((g <= 0).mean()),
        "yalitik_255": float(yal255.mean()),
        "yalitik_0": float(yal0.mean()),
        "sigma": sigma,
        "basiklik": basiklik,
        "tepe_skor": tepe,
    }


def siniflandirici_olustur():
    from sklearn.tree import DecisionTreeClassifier
    return DecisionTreeClassifier(max_depth=5, min_samples_leaf=3, random_state=42)
