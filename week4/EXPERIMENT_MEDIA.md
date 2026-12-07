# Deney kayıtları ve ölçüm kataloğu

[+20 derece X, iki strateji](media/rigid_plus20deg_X_prealign_vs_hold_tilt.mp4), [yumuşak merkez kontrolü](media/soft_center_120Hz_coarse_control_2160592_0.mp4), [yumuşak 3 mm kayma ve ağ karşılaştırması](media/soft_offset3mm_120Hz_coarse_vs_fine_quality_limits.mp4), [yumuşak 1 mm hafif temas](media/soft_offset1mm_240Hz_fine_contact_accuracy_pending_2160635_7.mp4)

UR5 rijit hareketlerini betikli kontrolcü üretiyor. Büyük açı karşılaştırmasında ön hizalama ve eğimi koruma stratejileri var. Her koşul tek deneme. Kamera bakışını değiştirmek aynı koşulun başka görünümünü üretir.

Yumuşak videolarda kinematik pim kullanılıyor. Ağ ters dönmesi ve geometrik girişim sınırlamaları [yapılabilirlik raporunda](SOFT_FEASIBILITY.md). Videonun üretilmiş olması fizik doğrulama ölçütlerini tek başına sağlamıyor.

## Büyük açı koşulları

Tüm ham PNG kayıtları VALAR’da yeniden kontrol edildi. Her koşulun ayrı videosu [34 koşulluk video kataloğunda](../angle-study/media/conditions/README.md) bulunur. Ham kareler VALAR’daki açı arşivindedir. Buradaki media klasörü seçilmiş teknik karşılaştırma kayıtlarını içerir. [10 LIBERO referans kaydı](../audit/2026-11-15/libero-10/README.md) ve [üç yerçekimi modu](../gravity-lab/README.md) ayrıca erişilebilir.

| Koşu | X / Y derece | Strateji | Son derinlik mm | Ham net normal tepe N | Görev sonucu |
| --- | --- | --- | ---: | ---: | --- |
| 2088847 | +0 / +0 | Önce hizala | 20.00 | 0.00 | Başarılı |
| 2088850 | +5 / +0 | Önce hizala | 20.00 | 0.00 | Başarılı |
| 2088855 | +5 / +0 | Eğimi koru | 14.98 | 5.73 | Eşikte hedef tutuldu |
| 2088861 | +10 / +0 | Önce hizala | 20.00 | 0.00 | Başarılı |
| 2088873 | +15 / +0 | Önce hizala | 20.00 | 0.00 | Başarılı |
| 2102346 | +20 / +0 | Önce hizala | 20.00 | 0.00 | Başarılı |
| 2102348 | +0 / -15 | Önce hizala | 20.00 | 0.00 | Başarılı |
| 2102350 | +0 / -20 | Önce hizala | 20.00 | 0.00 | Başarılı |
| 2102351 | +0 / +0 | Eğimi koru | 20.00 | 0.00 | Başarılı |
| 2102352 | -5 / +0 | Eğimi koru | 15.18 | 15.26 | Eşikte hedef tutuldu |
| 2102354 | +0 / +5 | Eğimi koru | 9.32 | 20.56 | Eşikte hedef tutuldu |
| 2102355 | +0 / -5 | Eğimi koru | 10.24 | 15.08 | Eşikte hedef tutuldu |
| 2102356 | -5 / +0 | Önce hizala | 20.00 | 0.00 | Başarılı |
| 2102357 | +0 / +5 | Önce hizala | 20.00 | 0.00 | Başarılı |
| 2102361 | +20 / +0 | Eğimi koru | 4.13 | 6.08 | Eşikte hedef tutuldu |
| 2102362 | +0 / -5 | Önce hizala | 20.00 | 0.00 | Başarılı |
| 2102363 | -20 / +0 | Eğimi koru | 3.96 | 5.16 | Eşikte hedef tutuldu |
| 2102370 | +10 / +0 | Eğimi koru | 8.49 | 6.51 | Eşikte hedef tutuldu |
| 2102371 | -10 / +0 | Eğimi koru | 8.15 | 10.20 | Eşikte hedef tutuldu |
| 2102374 | +0 / +10 | Eğimi koru | 8.49 | 5.41 | Eşikte hedef tutuldu |
| 2102375 | +0 / -10 | Eğimi koru | 8.37 | 5.30 | Eşikte hedef tutuldu |
| 2102376 | -10 / +0 | Önce hizala | 20.00 | 0.00 | Başarılı |
| 2102377 | +0 / +10 | Önce hizala | 20.00 | 0.00 | Başarılı |
| 2102378 | +0 / +20 | Eğimi koru | 4.03 | 5.14 | Eşikte hedef tutuldu |
| 2102379 | +0 / -20 | Eğimi koru | 4.02 | 7.08 | Eşikte hedef tutuldu |
| 2102380 | +0 / -10 | Önce hizala | 20.00 | 0.00 | Başarılı |
| 2102381 | +15 / +0 | Eğimi koru | 5.61 | 5.62 | Eşikte hedef tutuldu |
| 2102382 | -15 / +0 | Eğimi koru | 5.37 | 5.45 | Eşikte hedef tutuldu |
| 2102384 | +0 / +15 | Eğimi koru | 5.58 | 5.04 | Eşikte hedef tutuldu |
| 2102385 | +0 / -15 | Eğimi koru | 5.52 | 5.01 | Eşikte hedef tutuldu |
| 2102392 | -15 / +0 | Önce hizala | 20.00 | 0.00 | Başarılı |
| 2102394 | +0 / +15 | Önce hizala | 20.00 | 0.00 | Başarılı |
| 2102395 | -20 / +0 | Önce hizala | 20.00 | 0.00 | Başarılı |
| 2102417 | +0 / +20 | Önce hizala | 20.00 | 0.00 | Başarılı |

Ham net normal vektör karşıt temas katkıları nedeniyle küçük görünebilir. Eşik durumu, kuvvetin her zaman 5 N altında kaldığını göstermez. Sonucu ölçülen derinlik, açı, eşik ve geometrik başarı koşullarıyla birlikte oku.
