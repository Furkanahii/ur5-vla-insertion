# Rijit pim ve yumuşak delik yapılabilirliği

7 Aralık 2026 tarihinde 16 koşuluk matris ve beş ek geometri/temas denemesi tamamlandı. Fizik kayıtları ve deformasyon üretildi. Genel fiziksel güvenilirlik kapısı açık kaldı. Bu rapor, başlangıç planındaki ayrı 4. hafta yapılabilirlik teslimidir.

## Deney düzeni

40 × 40 × 15 mm elastomer blok, 9,5 mm açık delik ve 8 mm çaplı kinematik pim kullanıldı. Pim yüzeyin 2 mm üzerinden başlayıp 3 mm nominal derinliğe indirildi, bekletildi ve geri çekildi. Alt dış sınır düğümleri sabit, bu izole testte yerçekimi sıfır. Malzeme varsayımları E=100 kPa, Poisson=0,4 ve yoğunluk 1000 kg/m³. Gerçek numune kalibrasyonu açık.

Ana matris, merkez/3 mm X kayması, 120/240 Hz, kaba/ince tetrahedral ağ ve iki tekrarı kapsıyor. Ana koşularda çözücü pozisyon iterasyonu 64 ve contact offset 0,1 mm. Aynı açık tetrahedral topoloji simülasyon ve çarpışma ağına verildi. Her tetrahedronun deliği köprülemediği yerel bir yarı-uzay sınırıyla kontrol edildi.

Kaba ağ 800 düğüm ve 3.072 tetrahedron, ince ağ 2.352 düğüm ve 10.368 tetrahedron içeriyor. 16 koşunun hepsi kayıt bütünlüğü denetimini geçti. Her koşulda 80 gözlem örneği ve gerçek PNG kaydı var.

## Ölçülen sonuçlar

| Koşu | Temas | Hz | Ağ | Tekrar | Tepe kenar deformasyonu mm | En büyük geometrik girişim mm | Örneklenen elemanlar |
| --- | --- | ---: | --- | ---: | ---: | ---: | --- |
| 2160592_0 | clear | 120 | coarse | 0 | 0.000 | 0.000 | Pozitif hacim |
| 2160592_1 | rim | 120 | coarse | 0 | 4.230 | 0.258 | Pozitif hacim |
| 2160592_2 | clear | 240 | coarse | 0 | 0.000 | 0.000 | Pozitif hacim |
| 2160592_3 | rim | 240 | coarse | 0 | 4.152 | 0.191 | Pozitif hacim |
| 2160592_4 | clear | 120 | fine | 0 | 0.000 | 0.000 | Pozitif hacim |
| 2160592_5 | rim | 120 | fine | 0 | 4.074 | 0.191 | Ters dönen eleman var |
| 2160592_6 | clear | 240 | fine | 0 | 0.000 | 0.000 | Pozitif hacim |
| 2160592_7 | rim | 240 | fine | 0 | 3.676 | 0.121 | Ters dönen eleman var |
| 2160592_8 | clear | 120 | coarse | 1 | 0.000 | 0.000 | Pozitif hacim |
| 2160592_9 | rim | 120 | coarse | 1 | 4.212 | 0.258 | Pozitif hacim |
| 2160592_10 | clear | 240 | coarse | 1 | 0.000 | 0.000 | Pozitif hacim |
| 2160592_11 | rim | 240 | coarse | 1 | 4.149 | 0.164 | Pozitif hacim |
| 2160592_12 | clear | 120 | fine | 1 | 0.000 | 0.000 | Pozitif hacim |
| 2160592_13 | rim | 120 | fine | 1 | 3.953 | 0.477 | Ters dönen eleman var |
| 2160592_14 | clear | 240 | fine | 1 | 0.000 | 0.000 | Pozitif hacim |
| 2160592_15 | rim | 240 | fine | 1 | 3.725 | 0.215 | Ters dönen eleman var |

Merkez kontrollerinde kayda değer deformasyon veya geometrik girişim görülmedi. 3 mm kayık temasın dört ince-ağ koşusunda ters dönen tetrahedronlar oluştu. İki tekrarın en büyük düğüm yörüngesi farkı yaklaşık 1.792 mm. Bu sonuçlar sayısal ayarlara ve temas çözümüne duyarlılığı gösteriyor.

İlk tekrarda kaba ağın 120/240 Hz tepe deformasyon farkı yaklaşık %1,83, ince ağda yaklaşık %9,75. Kaba/ince ağ tepe deformasyon farkı 120 Hz için yaklaşık %3,83, 240 Hz için %12,95. İnce ağdaki ters elemanlar bu sayıları fiziksel yakınsama kanıtı olarak kullanmayı sınırlıyor.

## Beş ek deneme

Açıkça modellenmiş 64 yüzlü konveks pimle bir 3 mm kayık ağır temas koşulu ve dört 1 mm kayık hafif temas koşulu çalıştırıldı. Son iki hafif temasta contact offset 0,5 mm, pozisyon iterasyonu 128 seçildi. Bu iki parametre birlikte değiştiği için tek tek etkileri ayrıştırılmadı. Hafif uç nokta denemeleri 120 Hz/kaba ve 240 Hz/ince ayarlarını birlikte değiştiriyor.

| Koşu | X kayması mm | Hz / ağ | Contact offset mm / iterasyon | Tepe deformasyon mm | Geometrik girişim mm | Eleman hacimleri |
| --- | ---: | --- | --- | ---: | ---: | --- |
| 2160616 | 3 | 240 / fine | 0.1 / 64 | 4.084 | 1.082 | Ters dönen var |
| 2160623_1 | 1 | 120 / coarse | 0.1 / 64 | 0.697 | 0.227 | Pozitif |
| 2160623_7 | 1 | 240 / fine | 0.1 / 64 | 0.895 | 0.223 | Pozitif |
| 2160635_1 | 1 | 120 / coarse | 0.5 / 128 | 0.438 | 0.219 | Pozitif |
| 2160635_7 | 1 | 240 / fine | 0.5 / 128 | 0.719 | 0.219 | Pozitif |

Son hafif temas koşullarında eleman hacimleri pozitif kaldı. Ölçülen yaklaşık 0,219 mm girişim, bu incelemede önceden seçilen 0,200 mm geometri eşiğinin biraz üzerinde. Eşik bir inceleme tercihidir. Gerçek malzeme ölçümlerine göre kalibre edilmesi gerekiyor.

## Geometri ve kuvvetin yorumlanması

Geometrik girişim, çarpışma yüzeyi üçgenleri ile uçları kapalı ideal pim silindiri arasında hesaplandı. Silindir her yönden bir miktar küçültülerek yüzeyle kesişme ikili aramayla sınandı. Böylece yalnız yanal uzaklıkla ölçüldüğünde uç yüzeyine yakın temasın olduğundan büyük görünmesi önlendi. İkili arama çözünürlüğü yaklaşık 3,9 mikrometre, kayıt örneklemesi 20 Hz. Fizik adımları arasındaki daha büyük girişimler bu örneklemeden ayrıca sınırlandırılmadı.

Kuvvet alanı null. Mevcut sürümde doğrulanmış rijit-yumuşak kuvvet okuması bulunmuyor. Kuvvet-yer değiştirme eğrisi ve gerçek elastomer doğruluğu için ek ölçüm yöntemi gerekiyor. [NVIDIA fizik sınırlamaları](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/107.0/dev_guide/guides/current_limitations.html), [Isaac Lab kuvvet raporlama konusu](https://github.com/isaac-sim/IsaacLab/issues/806)

Özel ağla yapılan koşuların günlüğünde deformable cooking uyarısı da var. Açık düğüm/tetrahedron topolojisi çalışma anında karşılaştırıldı ve ölçüm kayıtları elde edildi. Uyarının nedeni ayrıca incelenmeli. Kayıt üretiminin tamamlanması fiziksel kalite onayına eşitlenmiyor.

## 4. hafta sonucu

Rijit görev, gösterim/replay, yeni TFDS üretimi ve gerçek OpenVLA veri arayüzü kontrolleri tamamlandı. Yumuşak delik için çalışır minimal sahne, sayısal karşılaştırma, videolar ve bu yapılabilirlik raporu üretildi. Yumuşak temasın genel güvenilirlik kapısı geçilmedi. Başlangıç planı bu durumda rijit VLA hattının ana teslim olarak sürdürülmesini öngörüyor.

Kapanış ölçütleri ve açık araştırma işleri, temas geometrisinin iyileştirilmesi, ters elemanların giderilmesi, tekrarlı/yakınsama deneyleri, kuvvet erişimi ve malzeme kalibrasyonudur.

[Makine sonuçları](evidence/2026-12-07/soft-results.json), [CSV](evidence/2026-12-07/soft-results.csv), [ek denemeler](evidence/2026-12-07/soft-followup-results.json), [ana kaynak](../soft-contact-week4/README.md), [iyileştirme kaynakları](../soft-contact-refined/README.md)
