# Test öncesi kayıt (20.12.2026)
Test (BSD68) açılmadan önce, yalnızca doğrulama (Set12) sonuçlarıyla verilen kararlar:
- Gürültü türüne göre filtreler ve tek filtre taban çizgisi sonuclar/secim.json'daki gibi dondurulmuştur.
- Tanıma ağacı ve öznitelik eşikleri değiştirilmeyecektir.
- Ana ölçüt: tüm test örneklerinde ortalama PSNR, adaptif sistem vs tek filtre (adaptif_medyan_11).
- Doğrulama beklentisi: adaptif 29,04 dB, tek filtre 26,64 dB, kâhin 29,08 dB, tanıma %94.
- Test sonucuna göre hiçbir filtre, eşik ya da öznitelik değiştirilmeyecektir.
