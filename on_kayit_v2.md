# Ön kayıt 2: Tanıma düzeltmesi ve bağımsız doğrulama (20.12.2026)
Kodak24 kümesi açılmadan önce yazılmıştır.

## Bulgu (BSD68 test hata analizi)
- Tanıma ağacının kuralı: oran_255 > 0,045 -> "tuz". Ağaç yalıtılmış beyaz piksellere bakmıyor.
- Temiz hâlinde %5'ten fazla parlak (>225) alanı olan görüntülerde Gauss/düzgün gürültünün %46,5'i
  "tuz" sanıldı; diğer görüntülerde %0. BSD68'de böyle 19/68, Set12'de 1/12 görüntü var (alan kayması).
- Mekanizma: 255 değerleri gürültüden değil görüntünün doymuş bölgelerinden geliyor (kısayol).
- Gauss/düzgün ayrımında da oran_0 (görüntüde siyah piksel var mı) kullanılıyor; benzer içerik bağımlılığı.

## Düzeltme (v2 tanıyıcı)
- oran_255 ve oran_0 öznitelikleri çıkarılır. Kalanlar: yalitik_255, yalitik_0, sigma, basiklik, tepe_skor.
- Ağaç ayarları aynı (derinlik 5, yaprakta en az 3 örnek, tohum 42); yalnızca Set12 doğrulama
  öznitelikleriyle eğitilir. Filtre seçimleri (on_kayit_secim.json) değişmez.

## Bağımsız küme ve ölçütler
- Kodak24: 24 görüntü, gri tona çevrilmiş; 7 gürültü x 3 şiddet x 1 tekrar = 504 örnek; tohum 7.
- Birincil ölçüt: Kodak24'te ortalama PSNR, adaptif v2 vs adaptif v1.
- İkincil: tanıma doğruluğu v1 vs v2; parlak görüntülerde Gauss/düzgün -> tuz oranı v1 vs v2;
  v2 vs tek filtre.
- Kodak24 bir kez açılır; sonuç ne olursa olsun raporlanır.
- BSD68 test sonuçları değişmez ve ana sonuç olarak kalır (adaptif v1: 28,59 dB, tek filtre: 26,42 dB).
- Açıklık: Çıkarılacak öznitelikler BSD68 test analizine bakılarak seçilmiştir; bu yüzden düzeltme
  BSD68'de değil, hiç kullanılmamış Kodak24'te değerlendirilir.
