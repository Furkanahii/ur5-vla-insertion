# Proje durumu

22 Aralık 2026 — [6. hafta teknik sonuçları](../week6/README.md). 84 ana haptik koşu analiz edildi, 27 ek birleşik konum/yönelim ve açısal hız koşusu tamamlandı; analiz 2322849 tamamlandı (52.206 ek fizik örneği); 111 koşunun 15 grafiği üretildi, temas sonrası 54.888 örnek analiz edildi. Tam kare ve kırpmalı modeller 25’er doğrulama senaryosunda 0/25 başarılı. Dört eğitim senaryosuna özel ezberleme kontrolünde 2/4 başarılı, dört senaryoda da yanal hata 0,5 mm altında. 36.000 adımlık uzun eğitim 2322238 tamamlandı (L1 0,01544). İlk doğrulama checkpoint seçim hatasıyla başlamadan durdu; düzeltilen 2323086 ve denetim 2323090 tamamlandı. Sonuç **20/25 (%80) katı insertion**, medyan son yanal hata 0,44 mm, tüm 25 durumda yanal iyileşme, 1.875 model sorgusu ve 3.750 kontrol eylemi doğrulandı. Seen/unseen 98 test bölümü ayrı. Haptik koşullu model ve fiziksel sensör kalibrasyonu açık.

21 Aralık 2026 güncellemesi — [5–6. hafta teknik sonuçları](../week5/README.md). V2 veri seti (323 bölüm), 200/2.000/5.000 adım eğitimleri ve üç öğrenilmiş kapalı çevrim denemesi tamamlandı. Son doğrulama kaybı 0,15552. Öğrenilmiş politika henüz başarılı insertion yapamadı. 14 koşul × 3 tekrar içeren 42 koşulu dinamik kuvvet ve tork matrisi tamamlandı (86.400 fizik örneği). Kuvvet vektörleri ve dinamik uç momenti zaman, göreli poz ve hızla birlikte kaydedildi. Bağımsız temas momenti doğrulaması ve fiziksel UR5 kalibrasyonu açık.

## 7 Aralık 2026 tarihsel teslimi

Rijit görev ve veri hattı teknik kontrolleri tamamlandı. 4. haftanın ayrı yumuşak delik yapılabilirlik çalışması ve raporu üretildi. Yumuşak temasın fiziksel kalite kapısı açık.

| Kapsam | Güncel kanıt |
| --- | --- |
| LIBERO / hazır OpenVLA-OFT | 10 görevde birer başarılı referans denemesi, videolar yeniden çözüldü |
| UR5 hareket ve yerçekimi | Kayıt ve delta replay yeniden kontrol edildi, telafili Z hatası yaklaşık 0,18 mm |
| Rijit fizik kontrolleri | Açık/kenar/kapalı delik koşulları, üç beklenen sonuç geçti |
| Gösterim ve bağımsız replay | 12 gösterim ve 12 replay, 7 Aralık CPU denetimi 2160583 geçti |
| Veri adaptörü | 2160626 yeni TFDS oluşturdu, 1.812 gözlem ve 1.800 eylem, gerçek processor/collator kontrolü geçti |
| Veri ayrımı | 8 eğitim / 2 doğrulama / 2 test, normalizasyon eğitimden hesaplandı |
| Büyük açılar | 34 kayıt ve VALAR’daki 11.546 ham görüntü doğrulandı, yerel sunum klasöründe 53 MP4 çözüldü |
| Yumuşak temas | 16 matris koşulu ve 5 ek deneme tamamlandı, kararlılık/tekrar/girişim sınırları raporlandı |
| Kaynak testleri | Yedi ana test grubunda 66 CPU testi geçti |
| 5. hafta teknik devri | Temiz GitHub klonu, 23 kaynak hash eşleşmesi, VALAR gerçek batch denetimi 2161587 geçti. Başlangıç rehberi `week4/HANDOFF_WEEK5.md` |
| Öğrenilmiş UR5 politikası | Fine-tuning ve kapalı çevrim değerlendirme 5-6. hafta aşamasında |
| Fiziksel UR5 | Flanş/tool ve kamera kalibrasyonu ile laboratuvar denemeleri sonraki aşamada |

## Yumuşak testin anlamı

Merkez kontrolleri ve temasla oluşan gerçek düğüm deformasyonu ölçüldü. Ağ/zaman ayarı ve tekrarlar arasında farklar görüldü. Zor temasın bazı ince-ağ koşullarında tetrahedronlar ters döndü. Hafif temastaki son iki denemede elemanlar pozitif kaldı, yaklaşık 0,219 mm geometrik girişim ölçüldü. Bu inceleme için seçilen 0,200 mm eşiği aşılıyor. Kuvvet okuması ve gerçek malzeme kalibrasyonu açık. [Ayrıntılı yapılabilirlik raporu](../week4/SOFT_FEASIBILITY.md)

## Yorum sınırları

- UR5 gösterimlerini delik pozunu bilen betikli uzman üretiyor. Hazır VLA referansı Panda ile LIBERO’da çalışıyor.
- Görev başına tek LIBERO denemesi ve tek büyük-açı koşuları geniş bir başarı oranı belirlemiyor.
- İlk 12 senaryoda başlangıç eğimi yaklaşık 1-2,69 derece. Sonraki 34 koşuda 5-20 derece ve iki kontrol stratejisi karşılaştırılıyor.
- Kuvvet eşiği ölçülen pozu tutuyor, temas sonrasında geri çekilip yeniden hizalanan bir recovery algoritması henüz geliştirilmedi.
- Ham net normal ve ham bilek tepkisi kendi ölçüm anlamlarıyla saklanıyor. 7 Aralık tarihinde dinamik dış temas wrench doğrulaması açıktı. 21 Aralıkta bilinen hareketli yük referansı ve dinamik kuvvet kontrolü tamamlandı. Bağımsız temas momenti doğrulaması açık.
- Küçük veri setinin test örneklerinde normalizasyon clipping var. Daha geniş gösterim kapsamı sonraki eğitim aşamasında gerekli.
- Mac’teki açı klasörü hafif bir sayısal/video kopyası içeriyor. Ham görüntülerin tam kopyası VALAR’da yeniden denetlendi ve kalıcı yedeğe alındı.
- İki öğrencinin ve danışmanın ortak şema incelemesi insan araştırma görüşmesi olarak sürdürülmeli.

## Sürüm ve kaynak düzeni

Ana deney kampanyaları Isaac Lab 2.3.0 / Isaac Sim 5.1.0 ortamını kullanıyor. 27 Kasımda ayrı bir Isaac Sim 6.2 hizalı giriş kaydı 2114159 tamamlandı. Tarihsel 15 Kasım kaynakları kendi hashleriyle korunuyor, güncel rijit kaynaklar week4/ altında bulunuyor.

[4. hafta paketi](../week4/README.md), [veri şeması](../ur5-pilot/EPISODE_SCHEMA.md), [araştırma planı](../PROJECT_ROADMAP.md), [açı deneyi](../angle-study/README.md)
