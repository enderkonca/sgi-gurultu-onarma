"""Gürültü modelleri (Gonzalez & Woods, Bölüm 5; ders slaytı "Noise Models").

Model: g(x, y) = f(x, y) + eta(x, y)  (dürtü gürültüsünde piksel değeri doğrudan 0/255 olur)
Çıktı 8 bitlik görüntü gibi davranır: [0, 255] aralığına kırpılır ve yuvarlanır.
"""
import numpy as np

SINIFLAR = ["gauss", "duzgun", "tuz", "biber", "tuz_biber", "periyodik", "karma"]

# Her sınıf için 3 şiddet düzeyi (hafif / orta / ağır).
# gauss, duzgun: standart sapma (gri düzey). Düzgün gürültüde aynı std için yarı genişlik a = std * sqrt(3).
# tuz, biber, tuz_biber: bozulan piksel oranı (yoğunluk).
# periyodik: her sinüs bileşeninin genliği.
# karma: (gauss std, tuz-biber yoğunluğu).
SEVIYELER = {
    "gauss": [10, 20, 30],
    "duzgun": [10, 20, 30],
    "tuz": [0.05, 0.10, 0.20],
    "biber": [0.05, 0.10, 0.20],
    "tuz_biber": [0.10, 0.25, 0.40],
    "periyodik": [20, 40, 60],
    "karma": [(10, 0.05), (15, 0.10), (20, 0.15)],
}


def _dürtü(g, rng, p_tuz, p_biber):
    u = rng.random(g.shape)
    g = g.copy()
    g[u < p_biber] = 0.0
    g[(u >= p_biber) & (u < p_biber + p_tuz)] = 255.0
    return g


def _periyodik(shape, genlik, rng):
    """1-2 adet rastgele yön ve frekanslı sinüs. Frekans 0,05-0,30 devir/piksel aralığında."""
    M, N = shape
    y, x = np.mgrid[0:M, 0:N].astype(np.float64)
    eta = np.zeros(shape)
    for _ in range(rng.integers(1, 3)):
        r = rng.uniform(0.05, 0.30)
        aci = rng.uniform(0, np.pi)
        u, v = r * np.cos(aci), r * np.sin(aci)
        eta += genlik * np.sin(2 * np.pi * (u * x + v * y) + rng.uniform(0, 2 * np.pi))
    return eta


def gurultu_ekle(f, sinif, seviye, rng):
    """f: float64 [0,255] temiz görüntü. Dönen: float64, tamsayı değerli, [0,255]."""
    f = f.astype(np.float64)
    if sinif == "gauss":
        g = f + rng.normal(0, seviye, f.shape)
    elif sinif == "duzgun":
        a = seviye * np.sqrt(3)
        g = f + rng.uniform(-a, a, f.shape)
    elif sinif == "tuz":
        g = _dürtü(f, rng, seviye, 0.0)
    elif sinif == "biber":
        g = _dürtü(f, rng, 0.0, seviye)
    elif sinif == "tuz_biber":
        g = _dürtü(f, rng, seviye / 2, seviye / 2)
    elif sinif == "periyodik":
        g = f + _periyodik(f.shape, seviye, rng)
    elif sinif == "karma":
        std, p = seviye
        g = np.clip(np.round(f + rng.normal(0, std, f.shape)), 0, 255)
        g = _dürtü(g, rng, p / 2, p / 2)
    else:
        raise ValueError(f"bilinmeyen sınıf: {sinif}")
    return np.clip(np.round(g), 0, 255)
