# 6. hafta: temas sonrası haptik veri ve VLA değerlendirmesi

Hazırlık: 23 Aralık toplantısı. Hocanın 5. hafta e-postasındaki isteklere göre düzenlendi:

> Kontak verilerinin zamana, relative başlangıç pose'una (position + orientation) ve hareket hızına (linear and angular velocity) bağlı değişimi.
> Kontak verileri: (1) normal ve tanjant kuvvetler, (2) μ = √(Ftx² + Fty²) / Fn, (3) pime göre torklar.

Komut sözlüğü bu aşamada kapsam dışı bırakıldı.

## Özet

**22 Aralık nihai değerlendirme:** 36.000 adımlık OpenVLA-OFT modeli aynı 25 doğrulama başlangıcında 20/25 (%80) başarılı insertion yaptı. 111 ana haptik koşu tamamlandı, 220.182 fizik örneği ve 54.888 temas sonrası zaman örneği analiz edildi. İki önceki 5.000 adım modelinin başarısı 0/25. Frozen seen/unseen testleri sonraki aşama.

| İstek | Nerede | Durum |
|---|---|---|
| Temas sonrası zamana bağlı değişim | `evidence/grafikler/zaman_*.png` | ✅ 120 Hz, ilk temas anına hizalı |
| Başlangıç **konumu** | `zaman_kayma.png` | ✅ X: 0,25 / 0,5 / 0,75 / 1 mm; Y: 0,5 / 0,75 mm |
| Başlangıç **yönelimi** | `zaman_egim_aci.png`, `zaman_egim_eksen.png` | ✅ X: 5°, 10°, 15°, 20°; Y: 10°, 20°; çapraz 10° |
| **Doğrusal hız** | `zaman_hiz.png` | ✅ 2 / 5 / 10 mm/s |
| **Açısal hız** | `zaman_donme.png` | ✅ temastan sonra ±2 °/s dönme (10° ve 20° eğimde) |
| (1) Fn ve iki teğetsel bileşen | `bilesen_*.png`, `kuvvet_derinlik.png` | ✅ her temas bölgesi için ayrı |
| (2) μ = √(Ft₁² + Ft₂²) / Fn | `evidence/grafikler/mu_ve_moment_dogrulama.png` | ✅ kayarken 0,300 ölçülüyor (simülasyon dinamik μ = 0,3) |
| (3) Pim ucuna göre 3 eksenli tork | `bilesen_*.png` (sağ sütun) | ✅ τx, τy, τz ayrı; iki hesap yolu birbirini tutuyor |
| Pim girerken derinliğe karşı kuvvet | `kuvvet_derinlik.png` | ✅ |
| Kuvvet vektörlerini ve bileşkeyi görmek | `evidence/temas_vektorleri_*.mp4` | ✅ |

İlk analiz: 5. hafta 43 koşu + 6. hafta 42 koşu. 5. haftadaki tek 4,5 mm/s pilot koşusu hız serisine uymadığı için analizden çıkarıldı; analiz 84 koşu. Her koşul 3 tekrar. Simülasyon deterministik olduğu için 5. haftanın 3 tekrarı birebir aynı sonucu veriyor (saçılım bilgisi taşımaz). 6. haftada 2. ve 3. tekrarlara ±0,05 mm konum ve ±0,25° açı sapması eklendi; saçılım yalnızca bu koşullarda anlamlı.

**Kuvvet koruması:** ölçülen kuvvet 5 N'u geçince robot bir sonraki 20 Hz adımında o anki pozu kilitliyor. 84 koşunun 61'inde devreye girdi; temastan sonra ortanca ~1,2 s. Bu andan sonraki eğriler giriş hareketini değil, tutulan pozdaki yükü gösterir (`bilesen_*.png` içinde soluk çizgi).

## 1. μ neden önce ölçülemiyordu, şimdi nasıl ölçülüyor

PhysX iki farklı temas verisi veriyor:

- **Toplam normal kuvvet** (`get_contact_force_matrix`): tüm temasların toplamı, güvenilir.
- **Nokta bazında veri** (`get_contact_data`, `get_friction_data`): her temas noktasının normali ve sürtünmesi.

Sorun: pim delik **ağzının kenarına** dayandığında PhysX o noktalar için normal kuvveti 0 bildiriyor, sürtünmeyi ise bildirmeye devam ediyor. Nokta verisinden μ hesaplanınca 4'e kadar anlamsız değerler çıkıyordu; toplam kuvvetten hesaplanınca da iki zıt temas birbirini götürüyordu. Hocanın e-postasındaki 6,26 N normal / 6,19 N teğetsel değerleri de bu yüzden μ değil: aynı anda ölçülmüşler ama neredeyse zıt yönlü, bileşke yalnızca 0,63 N.

Çözüm (`contact_patches.py`):

1. Temas noktaları deliğin hangi **tarafında** olduklarına göre (delik eksenine göre azimut, 25° bağlantı) bölgelere ayrılıyor. Tipik sıkışmada iki bölge oluyor: **kenar** (ağız kenarı) ve **duvar** (karşı iç duvar).
2. Toplam normal ile noktaların normallerinin toplamı arasındaki fark (artık) normali eksik bölgeye atanıyor. Birden çok aday varsa sürtünmesi yeni normale en dik olan bölge seçiliyor (sürtünme normale dik olmalı); skor 0,1'in altında değilse örnek "atanamadı" sayılıp μ istatistiğine alınmıyor.
3. Her bölgede: Fn, birim normal, teğetsel kuvvet iki bileşene ayrılıyor: **eksenel** (pim ekseninin temas düzlemine izdüşümü) ve **çevresel** (n × eksenel). μ = |Ft| / Fn.
4. Kayma/yapışma: temas noktasındaki kayma hızı > 0,5 mm/s ise kayma.

**Doğrulama (84 koşu, 120 Hz):**

| Ölçüt | Sonuç | Beklenen |
|---|---|---|
| μ, kayma anında | medyan **0,300** (5.–95. yüzdelik 0,299–0,306; n = 5800) | 0,3 (dinamik) |
| μ, yapışma anında | medyan 0,19, 95. yüzdelik 0,33; 0,42'yi aşan %0,15 (n = 33417) | ≤ 0,4 (statik) |
| μ, kayma; yalnızca PhysX'in tüm normalleri kendisinin bildirdiği örnekler | kenar 0,300 (n = 3027), duvar 0,300 (n = 268) | 0,3; atama adımından bağımsız kontrol |
| Bölgelerden hesaplanan tork − Newton–Euler tork | medyan fark 0,52 mN·m, 95. yüzdelik 2,1 mN·m (tipik \|τ\| 26 mN·m) | ≈ 0 |
| Bölgelere ayrılamayan temas örneği | %1,7 (614 / 35236); μ istatistiğine alınmadı | |

Tork için iki bağımsız yol var: (a) her bölgenin kuvveti × pim ucuna olan kolu, (b) pimi bileğe bağlayan eklemin tepki kuvvetinden Newton–Euler ile geri çözülen dış yük. İkisi de aynı simülasyondan geliyor; yani bu bir iç tutarlılık kontrolü, gerçek sensör doğrulaması değil.

## 2. Bulgular

Grafiklerde çizgi = nominal tekrar, gölge = tekrarların aralığı. Başarı ölçütü: ≥ 18 mm derinlik, ≤ 1° eğim ve pim 0,1 mm emniyet payıyla delik içinde (yani merkez hatası ≤ 0,65 mm).

| Başlangıç pozu | Hız [mm/s] | Dönme [°/s] | n | Başarı | Derinlik [mm] (min–maks) | Kalan Fn [N] | Kalan \|τ\| [N·m] | μ kayma | μ yapışma |
|---|---|---|---|---|---|---|---|---|---|
| dik, merkez | 2 | +0 | 3 | 3/3 | 20,0 | 0,0 | 0,000 | – | – |
| dik, merkez | 5 | +0 | 3 | 3/3 | 20,0 | 0,0 | 0,000 | – | – |
| dik, merkez | 10 | +0 | 3 | 3/3 | 20,0 | 0,0 | 0,000 | – | – |
| dik, X 0,25 mm | 5 | +0 | 3 | 3/3 | 20,0 | 0,0 | 0,000 | – | – |
| dik, X 0,50 mm | 5 | +0 | 3 | 3/3 | 20,0 | 0,0 | 0,000 | – | – |
| dik, Y 0,50 mm | 5 | +0 | 3 | 3/3 | 20,0 | 0,0 | 0,000 | – | – |
| dik, X 0,75 mm | 5 | +0 | 3 | 0/3 | 13,4 (0,1–20,0) | 0,0 | 0,001 | 0,30 | 0,16 |
| dik, Y 0,75 mm | 5 | +0 | 3 | 0/3 | 20,0 | 0,0 | 0,001 | 0,30 | 0,30 |
| dik, X 1,00 mm | 2 | +0 | 3 | 0/3 | 0,0 | 0,0 | 0,000 | 0,33 | – |
| dik, X 1,00 mm | 5 | +0 | 3 | 0/3 | 0,0 | 0,0 | 0,000 | 0,23 | 0,17 |
| dik, X 1,00 mm | 10 | +0 | 3 | 0/3 | 0,0 | 0,0 | 0,000 | 0,24 | 0,28 |
| 5° X | 5 | +0 | 3 | 0/3 | 15,7 (14,7–16,3) | 0,8 | 0,009 | 0,30 | 0,25 |
| 10° X | 2 | +0 | 3 | 0/3 | 8,5 | 5,5 | 0,029 | 0,30 | 0,17 |
| 10° X | 5 | -2 | 3 | 0/3 | 13,1 | 0,8 | 0,006 | 0,30 | 0,30 |
| 10° X | 5 | +0 | 3 | 0/3 | 8,5 | 5,6 | 0,027 | 0,30 | 0,26 |
| 10° X | 5 | +2 | 3 | 0/3 | 7,4 | 9,3 | 0,048 | 0,30 | 0,23 |
| 10° X | 10 | +0 | 3 | 0/3 | 8,5 | 6,7 | 0,032 | 0,30 | 0,17 |
| 10° X+Y çapraz | 5 | +0 | 3 | 0/3 | 8,3 | 0,7 | 0,004 | 0,30 | 0,30 |
| 10° Y | 5 | +0 | 3 | 0/3 | 8,5 | 3,0 | 0,012 | 0,30 | 0,22 |
| 15° X | 5 | +0 | 3 | 0/3 | 5,6 | 10,0 | 0,033 | 0,30 | 0,20 |
| 20° X | 2 | +0 | 3 | 0/3 | 4,1 | 11,2 | 0,027 | 0,30 | 0,19 |
| 20° X | 5 | -2 | 3 | 0/3 | 4,8 (4,7–4,8) | 5,5 | 0,015 | 0,30 | 0,19 |
| 20° X | 5 | +0 | 3 | 0/3 | 4,1 | 9,6 | 0,022 | 0,30 | 0,18 |
| 20° X | 5 | +2 | 3 | 0/3 | 3,8 | 3,1 | 0,007 | 0,30 | 0,28 |
| 20° X | 10 | +0 | 3 | 0/3 | 4,1 | 2,5 | 0,016 | 0,30 | 0,22 |
| 20° Y | 2 | +0 | 3 | 0/3 | 4,1 | 1,1 | 0,003 | 0,30 | 0,27 |
| 20° Y | 5 | +0 | 3 | 0/3 | 4,1 | 0,5 | 0,001 | 0,30 | 0,27 |
| 20° Y | 10 | +0 | 3 | 0/3 | 4,0 (3,9–4,1) | 7,4 | 0,016 | 0,30 | 0,23 |

"Kalan" = son 1 s ortalaması (sıkışma sonrası yük). μ sütunları koşu medyanlarının medyanı; temas yoksa "–".

**Yönelim (eğim):**
- Derinlik eğimle düzenli azalıyor: 0° → 20 mm, 5° → ~16 mm, 10° → 8,5 mm, 15° → 5,6 mm, 20° → 4,1 mm.
- Bu derinlikler **geometriden de çıkıyor**. Pimin ağız kenarına ve karşı duvara aynı anda değdiği derinlik (2R·cosθ − r(1+cos²θ))/sinθ; R = 4,75, r = 4 mm:

  | Eğim | Hesap [mm] | Ölçüm [mm] |
  |---|---|---|
  | 10° | 8,50 | 8,48 |
  | 15° | 5,58 | 5,58 |
  | 20° | 4,08 | 4,12 |
  | 5° | 17,14 | 14,7–16,3 (sınıra varmadan çarpma darbeleri 5 N korumasını tetikledi) |

  X ekseninde eğimde yük bu derinliğe kadar ~1 N civarında kalıyor, sınırda dik biçimde yükseliyor (`kuvvet_derinlik.png`).
- **Tork eğimin eksenini söylüyor:** X ekseninde eğimde yük τx'te, Y ekseninde eğimde τy'de, çaprazda ikisinde birden; τz hep küçük (`bilesen_egim_eksen.png`).
- X ve Y eksenleri **derinlik açısından simetrik** (10°: 8,48 / 8,54 mm; 20°: 4,12 / 4,09 mm). Ama sıkışma sonrası kalan kuvvet farklı: 5 mm/s'de X'te belirgin şekilde daha yüksek (10°: 5,6 / 3,0 N; 20°: 9,6 / 0,5 N). Kol sertliğinin yöne göre değişmesi olası bir neden, ama kalan kuvvet korumanın pozu hangi anda kilitlediğine de bağlı; nedeni henüz ayrıştırmadık.
- Sıkışma ~1–1,4 s içinde oluşuyor: Fn sıçrıyor, μ kayma değeri 0,30'dan yapışma değerlerine (0,05–0,27) düşüyor, |τ| ~0,02–0,03 N·m'de sabitleniyor.
- 5°'de pim takılmadan ilerliyor ama duvara tekrar tekrar çarpıyor; anlık tork tepeleri (~1 N·m) bu çarpmalar.

**Konum (yanal kayma, radyal boşluk 0,75 mm):**
- ≤ 0,5 mm: hiç temas yok, tam giriş.
- 0,75 mm (= boşluk): duvara hafif sürtünerek giriyor; sürtünme tamamen kayma (μ = 0,300), kuvvetler küçük (giren koşularda anlık en fazla 3,9 N). 20 mm'ye ulaşıyor ama 0,1 mm emniyet payı nedeniyle başarı sayılmıyor. X yönünde 0,769 mm'lik bir tekrar ağız kenarına takıldı: eşik tam bu civarda.
- 1 mm: ağız kenarında bloke, derinlik 0. İlk çarpmada çok kısa süren 110–281 N'luk darbeler var. Bunlar büyük olasılıkla tam rijit temas modelinin ürünü; gerçek robotta beklenecek kuvvet olarak okunmamalı. 5 N koruması bir sonraki kontrol adımında devreye girdiği için bu darbeyi önlemiyor.

**Doğrusal hız:** 20° eğimde derinlik hızdan neredeyse bağımsız (~4,1 mm); geometrik sınırla tutarlı. Kalan kuvvet hıza bağlı değişiyor ama tekrarlar arasında da dağınık; 5 N kuvvet korumasının pozu hangi anda kilitlediğine bağlı.

**Açısal hız (temastan sonra dönme, en fazla 5°):**
- 10° X eğimde pimi dikeye doğru döndürmek (−2 °/s) derinliği 8,5 → 13,1 mm'ye çıkarıyor, kalan kuvveti 5,6 → 0,8 N'a düşürüyor. Ters yöne döndürmek (+2 °/s) kötüleştiriyor (7,4 mm, 9,3 N).
- 20°'de 5° düzeltme yetmiyor; derinlik 3,8–4,8 mm arasında kalıyor.
- Bu, haptik bilgiyle bir düzeltme politikasının ne yapması gerektiğini doğrudan gösteriyor: kuvvet/tork işaretinden eğim yönünü çıkarıp pimi dikeye çevirmek.

## 3. Videolar

`evidence/temas_vektorleri_20deg_2mms.mp4` ve `evidence/temas_vektorleri_10deg_donme_eksi2.mp4`. Her karede:

- kameranın yakın plan görüntüsü,
- deliğin gerçek ölçekli kesiti (eğim düzleminde): pim, kenar ve duvar temasları,
- her bölgede normal (Fn) ve sürtünme (Ft) okları, bileşke kuvvet ve moment,
- bölge bazında Fn, Ft eksenel/çevresel, μ ve kayma/yapışma; konum ve derinlik,
- altta ilk temasa hizalı zaman şeridi (Fn kenar/duvar, μ, |τ|) ve imleç.

Hocanın "vektörleri ve bileşkeyi canlı görebiliyor muyuz" sorusunun cevabı: evet. Ayrıca `week5/viewer/index.html` VALAR'dan canlı akışla normal, teğetsel, bileşke ve moment oklarını çiziyor; bölge ayrıştırması oraya henüz eklenmedi.

## 4. VLA: ilk 5.000 adım modelleri deliğin yerini yeterince kullanmadı

Aynı 25 doğrulama senaryosunda iki model denendi: tam kareyle eğitilen (2319951) ve delik çevresinden 160×160 sabit pencereyle eğitilen (2321101). Veri, adım sayısı ve eğitim ayarları aynı.

| 25 senaryo | Tam kare | Kırpmalı |
|---|---|---|
| Başarılı yerleştirme | 0 | 0 |
| Deliğe 1 mm'den fazla giren | 3 | 0 |
| Yüzeye inmeden yukarıda kalan (> 2 mm) | 0 | 9 |
| Deliğe yanal uzaklık, medyan: başlangıç → adım 30 → son [mm] | 7,25 → 7,23 → 6,56 | 7,26 → 7,01 → 7,44 |
| Eğim, medyan: başlangıç → adım 30 → son | 3,5° → 3,6° → 5,1° | 3,5° → 2,1° → 3,8° |
| Gereken harekete göre yapılan hareket (X / Y eğimi; ideal 1) | 0,04 / 0,00 | −0,17 / 0,08 |
| Doğrulama L1 hatası | 0,156 | 0,122 |

**Bulgu:** İki model de delik nerede olursa olsun benzer bir yolu izliyor (`evidence/politika/politika_karsilastirma.png`). Uzman hizalamayı ilk 30 adımda bitiriyor; modeller bu sürede yanal olarak neredeyse hiç yaklaşmıyor. Tam kare modelin deliğe girdiği 3 senaryo, deliğin başlangıç noktasına en yakın olduğu 3 senaryo (1,6–3,2 mm); yani bunlar hizalama başarısı sayılmamalı.

**En güçlü neden adayı: eğitim çok kısa.** Batch 1 ile 5.000 adım, 28.600 eğitim chunk’ının yaklaşık %17,5’i kadar örnek çekimi demek; yeniden örnekleme nedeniyle bu, benzersiz örnek kapsaması değildir. Destekleyen iki ölçüm:

- Deliği hiç görmeyen, her adımda eğitim verisinin medyan hareketini söyleyen basit bir tahmincinin doğrulama hatası 0,064. İki model de bundan kötü (0,156 ve 0,122).
- Kırpmalı modelin eğitim hatası son adımlarda hâlâ düşüyordu (ilk 500 adımda ort. 0,42, son 500 adımda 0,18).

Not: modellerin hatası 120 s sınırı nedeniyle 3.575 doğrulama örneğinin ~960'ında, basit tahmincininki tamamında ölçüldü.

**Çözünürlük hipotezi henüz sınanmış sayılmaz.** Tam kare girişte 1 mm yalnızca 0,60 piksel, kırpmada 2,2 piksel (`evidence/model_girisi_cozunurluk.png`). Kırpma eğitim ve doğrulama hatasını düşürdü ama robotu deliğe götürmedi. İki model de yeterince eğitilmeden kırpmanın faydalı ya da faydasız olduğu söylenemez.

### Ezberleme testi: eğitim hattı çalışıyor

Uzun eğitimden önce model yalnızca 4 eğitim senaryosuyla eğitildi (2322235; kırpmalı giriş, 4.000 adım, batch 4) ve aynı 4 senaryoda kapalı çevrimde denendi (2322236). Amaç başarı oranı ölçmek değil; görüntü, eylem ölçekleme ve kontrol hattında hata olup olmadığını ucuza ayıklamak.

| Eğitim senaryosu | Yanal hata: başlangıç → son [mm] | Son eğim | Derinlik [mm] | Sonuç |
|---|---|---|---|---|
| 1 | 3,6 → 0,10 | 0,04° | 19,8 | ✅ yerleşti |
| 2 | 9,3 → 0,47 | 1,16° | 18,8 | eğim sınırı (1°) aşıldı |
| 3 | 9,7 → 0,45 | 1,84° | 11,7 | yarıda kaldı |
| 4 | 5,4 → 0,24 | 0,12° | 20,1 | ✅ yerleşti |

Ezberlenen senaryolarda L1 hatası 0,009; geçme sınırı 0,024 (deliği görmeyen tahmincinin aynı senaryolardaki hatasının yarısı). Model dört senaryoda da deliği buldu. Bu senaryolar eğitimde görüldüğü için **genelleme hakkında bir şey söylemez**.

**Uzun eğitim (2322238):** kırpmalı giriş, 36.000 adım, batch 4 (144.000 örnek çekimi, yaklaşık 5 nominal tur) tamamlandı. 36.001 adım metrik kaydı ve nihai checkpoint doğrulandı. Son doğrulama L1 **0,01544** (894 batch); önceki kısa kırpmalı model 0,1222 ve delik bilgisiz tahminci 0,0635. Eğitim sonu normalizasyon SHA256 önceki checkpoint ile aynı. İlk değerlendirme 2322239, numaralı checkpoint seçimi hatasıyla herhangi bir senaryo başlamadan durdu. Düzeltilmiş değerlendirme 2323086 aynı 25 doğrulama senaryosunun tamamını başarıyla çalıştırdı. Bağımsız kayıt denetimi 2323090 geçti. **20/25 (%80) katı insertion başarısı.** [Eğitim metrikleri ve grafik](evidence/politika/long-2322238/training-36000-summary.json). Karar ölçütü: hedefe göre yanal hareket eğiminin 1’e yaklaşması ve görev başarısı.

### 36.000 adım: eşleştirilmiş 25 doğrulama senaryosu (tamamlandı)

| Ölçüt | Uzman gösterimleri | Tam kare 5k | Kırpma 5k | Kırpma 36k |
|---|---:|---:|---:|---:|
| Katı insertion başarısı | 25/25 | 0/25 | 0/25 | **20/25 (%80)** |
| Son yanal hata medyanı (mm) | 0,00 | 6,56 | 7,44 | **0,44** |
| 30. adım yanal hata medyanı (mm) | 0,23 | 7,23 | 7,01 | **0,48** |
| Son eğim medyanı (°) | 0,00 | 5,09 | 3,75 | **0,04** |
| Gereken/yapılan X hareket doğrusal eğimi | 1,000 | 0,037 | -0,169 | **1,005** |
| Gereken/yapılan Y hareket doğrusal eğimi | 1,000 | -0,001 | 0,084 | **1,005** |
| Normalize eylem L1 | – | 0,1555 | 0,1222 | **0,01544** |

25 uzman gösteriminin seçilmiş başarılı V2 bölümleri olduğunu ve öğrenilmiş politikanın 25 doğrulama başlangıcında değerlendirildiğini belirtmek gerekir. Bu değerler dondurulmuş 50 seen ve 48 unseen test bölümünün sonuçları değildir. Uzun modelin 25 koşusunun tümünde yanal hata azaldı. Aynı uzman koşularıyla eşleşen gerçek başlangıç TCP konumunun en büyük farkı 0,000 mm. Medyan son derinlik 19,984 mm, 23/25 koşu en az 18 mm derinliğe ulaştı. Başarılı 20 koşuda ilk 10 ardışık başarı adımının medyan zamanı 6,875 s (6,55–7,40 s, simülasyon zamanı).

| Başarısız koşu | Son derinlik mm | Son yanal hata mm | Son eğim ° | Son durum |
|---:|---:|---:|---:|---|
| 2 | 19,757 | 0,654 | 0,145 | Son bore clearance aşıldı (daha önce 18 ardışık başarılı adım) |
| 3 | 0,881 | 0,439 | 1,543 | Derinlik/eğim sınırı, temas engeli |
| 4 | 20,203 | 0,676 | 0,364 | Son bore clearance aşıldı |
| 8 | 20,160 | 0,657 | 0,252 | Son bore clearance aşıldı (daha önce 11 ardışık başarılı adım) |
| 13 | 4,264 | 0,674 | 1,819 | Derinlik/eğim/bore clearance sınırı, temas engeli |

Nihai ölçüt ≥18 mm derinlik (≤25 mm), ≤1° eğim, pimin tüm kesitinin güvenlik payıyla delikte kalması ve son 10 ardışık kontrol adımının başarılı olmasıdır. 2 ve 8 numaralı koşular ara bir anda yeterli başarı serisine ulaşsa da son durumda kaybetti. Koşu 3'te 145,23 N ham normal kuvvet darbesi görülüyor; katı temas simülasyonu değeri, fiziksel donanım kuvvet tahmini değildir. Temas kuvveti veya moment modeli yöneten girdiler arasında değildir.

Denetim 2323090, 25 × 150 = 3.750 kontrol eylemi, 25 × 75 = 1.875 model sorgusunu ve yanıtların uygulanan eylemlerle eşleşmesini doğruladı. Gerçek pozdan başarı ölçütü yeniden hesaplandı; kaynak hashleri, doğru numaralı checkpoint, 160×160 crop, veri kimlikleri, eğitimden ayrılan split ve 0 hareket clamp adımı kontrol edildi. Sabit tool kanalı 3.750 kez sıfırlandı. Ortalama model sorgu süresi 0,09523 s (duvar saati); simülasyon 20 Hz kontrol kullanır. Eğitim 2322238, değerlendirme 2323086, denetim 2323090.

- [25 koşu denetimi ve sonuçları](evidence/politika/long-2322238/long-validation-audit.json)
- [Koşu bazlı tablo](evidence/politika/long-2322238/long-validation-cases.csv)
- [Üç model ve uzman karşılaştırması](evidence/politika/long-2322238/politika_karsilastirma.png)
- [Derinlik, yanal hata ve eğim karşılaştırması](evidence/politika/long-2322238/long-validation-case-results.png)
- [Tamamlama zamanları](evidence/politika/long-2322238/completion-times.json)
- [Başarılı learned insertion (case 0)](evidence/politika/long-2322238/UR5_36k_case00_success.mp4)
- [Toleransı sınırda aşan insertion (case 2)](evidence/politika/long-2322238/UR5_36k_case02_clearance_threshold.mp4)
- [Eğim/derinlik başarısızlığı (case 3)](evidence/politika/long-2322238/UR5_36k_case03_tilt_and_depth_failure.mp4)
- [İngilizce temas vektörleri +20° 2 mm/s](evidence/contact_20deg_2mms_en.mp4) ve [−2°/s düzeltici dönüş](evidence/contact_10deg_turn_minus2_en.mp4)

## 22 Aralık ek deneyleri ve durum

Anlık denetimde 2322793 dizisinin 27 koşusu tamamlandı. 9 yeni konfigürasyon × 3 tekrar; +10°/+20° X eğimiyle birlikte ±0,5 mm Y ofseti, +10° X eğimiyle +0,5 mm X ofseti ve +10° eğimde ±1/±4°/s temas sonrası dönme. İki ayrı T4 kontrolü (2322794) matrise dahil edilmez. 84 + 27 = 111 ana koşu. Yeni 27 kayıt için analiz 2322849 tamamlandı: 52.206 fizik örneği, 27/27 koruma tetiklendi ve 0/27 başarılı giriş. İlk grafik işi 2322850 eksik pandas nedeniyle başarısız oldu; 15 birleşik grafik ARM uyumlu yerel ortamda başarıyla yeniden üretildi. [111 koşuluk grafikler ve istatistikler](evidence/grafikler-111/haptic_stats.json). 54.888 ilk temas sonrası örnekte kayma μ medyanı 0,30037 (8.955 bölge gözlemi; %5–95: 0,29385–0,30688). Moment karşılaştırması medyan 0,573 mN·m, %95 yüzdelik 2,825 mN·m. Bölge atanması belirsiz 1.827 örnek ayrı tutuldu. +10° eğimde −4°/s dönüş 8,14–16,01 mm, −1°/s 9,96–10,08 mm, +1°/s 7,76–8,01 mm ve +4°/s 6,65–6,77 mm maksimum derinlik verdi. +10° X eğimiyle birlikte ±0,5 mm Y kayma ~8,41–8,83 mm, +20° X eğiminde ~4,04–4,22 mm. Bu sonuçlar koruma ve başlangıç sapmasının etkisini gösterir. Uzun eğitim 2322238 ve düzeltilen 25 koşulu doğrulama 2323086 tamamlandı, bağımsız denetim 2323090 geçti. Son checkpoint hazır ve görev değerlendirmesi tamam: 20/25 başarılı. 5. haftadaki 5.000 adım checkpoint yedeği 2320986 tamamlandı ve SHA256 dosyası doğrulandı. 6. hafta matris ve kısa model yedeği 2323046 tamamlandı. Bilimsel sonuç denetimi 2323090 tamamlandı. Uzun eğitim ve doğrulama yedeği 2323089 tamamlandı. Kalıcı `~/research-backups/ur5-week6-long-2323089.tar.gz` arşivi (3,7 GiB) gzip ve SHA256 doğrulamasından geçti; içerik listesinde 25 koşunun özeti ve 36.000 adım action head dosyası var. [Yedek makbuzu](evidence/politika/long-2322238/archive-receipt.json).

## 5. Shanghai ekibine sorular

1. Model girişine 6 eksenli kuvvet-tork (pim ucunda, TCP çerçevesinde) mi, yoksa bölge bazında Fn/Ft/μ mı verilmeli? Bizim önerimiz: 6-D wrench + kısa geçmiş; bölge bazlı veriler analiz ve etiket için.
2. Geçmiş penceresi: kontrol 20 Hz, fizik 120 Hz. Her model adımı için son 6 fizik örneği (50 ms) mı, yoksa daha uzun bir pencere mi?
3. Gerçek robotta F/T sensörü bileğe mi monte olacak? Öyleyse pim ucuna taşımak için bizim kullandığımız Newton–Euler dönüşümü gerekecek.
4. Hareket çıktısı: haptik dalda düzeltici dönme (bkz. açısal hız bulgusu) ayrı bir çıktı başı mı olmalı?

## Dosyalar

| Dosya | İş |
|---|---|
| `contact_patches.py` | bölge ayrıştırması, μ, kayma/yapışma, tork kontrolü |
| `haptic_dataset.py` | koşu klasörlerinden 120 Hz analiz tablosu + koşu özeti |
| `plot_haptics.py` | zaman ve özet grafikleri |
| `render_patch_video.py` | vektör videosu |
| `policy_resolution.py` | çözünürlük şekli |
| `haptic-matrix/` | 6. hafta deney matrisi (Isaac Lab, VALAR Slurm dizisi) |
| `v2-crop/` | kırpmalı eğitim ve sıralı değerlendirme |
| `evaluate_validation.slurm` | eski modelin doğrulama değerlendirmesi |
| `compare_policies.py` | iki modelin 25 senaryoda karşılaştırması |
| `hole_blind_baseline.py` | deliği görmeyen basit tahmincinin hatası |
| `evidence/politika/` | senaryo bazında yörüngeler, karşılaştırma figürü ve sayıları |
| `evidence/grafikler/` | zaman ve özet grafikleri, `haptic_stats.json` |
| `evidence/veri/` | 120 Hz analiz tabloları ve koşu özetleri (5. ve 6. hafta) |
| `evidence/*.mp4`, `*.png` | vektör videoları, çözünürlük şekli |

`haptic-matrix/matrix_rerun_note.json`: 5 koşu, rastgele açı sapması yuvarlamada 20° sınırını 1e-6 derece aştığı için ilk denemede başlamadan durdu; 19,999°'ye sınırlanıp yeniden koşuldu.

---

## English summary (for the Shanghai team)

- **Data:** 111 main Isaac Lab insertion runs (84 initial + 27 combined pose and rotation runs) (UR5, 8 mm peg diameter, 9.5 mm hole diameter, 0.75 mm radial clearance), 3 repeats per condition, 220,182 physics samples and 54,888 post-contact time samples at 120 Hz. Varied: tilt 0–20° about X, Y and diagonal; lateral offset 0–1 mm in X and Y; descent speed 2–10 mm/s; post-contact rotation 0, ±1, ±2 and ±4 °/s.
- **Per-contact-patch decomposition:** PhysX reports zero normal force at rim contacts while still reporting friction. We cluster contact points by side of the hole and assign the missing normal from the aggregate contact-force matrix. Across 111 runs, median sliding μ = 0.30037 (5–95 %: 0.29385–0.30688, n = 8,955 patch observations); simulated dynamic μ = 0.3. Sticking μ above 0.42 in 0.166 % of eligible patch observations.
- **Torque check:** patch-based tip torque vs. Newton–Euler tip torque, median difference 0.573 mN·m (p95 2.825 mN·m, n = 32,640 matched samples), an internal simulator consistency check.
- **Findings:** insertion depth falls monotonically with tilt and is symmetric in X/Y, but the load remaining after the 5 N guard latches the pose is not. Measured jam depths match the two-point contact geometry within 0.04 mm at 10–20°. Tip torque separates the tilt axis (τx vs. τy). Offsets up to 0.5 mm enter without contact; at 0.75 mm (= clearance) the peg rubs the wall and one of six runs was blocked at the rim. Rotating toward vertical after contact at 10° recovers depth (8.5 → 13 mm). This is the corrective behaviour a haptic policy should learn.
- **VLA:** 0/25 validation insertions for both short 5k models; the completed 36,000-step cropped model achieved 20/25 (80%) on the same validation cases, median final lateral error 0.44 mm, and target-motion slopes 1.005/1.005. The frozen 98 test cases remain separate. The two short policies had target-motion slopes near zero and validation L1 (0.156 / 0.122) above the hole-blind per-step median (0.064); the long model's validation L1 was 0.01544. The short models drew samples equivalent to 17.5% of one nominal epoch (batch 1, 5,000 steps; unique coverage is unknown). The long run drew 144,000 samples with phase-balanced sampling.
- **Open questions:** see section 5 (wrench input format and frame, history window, sensor mounting, corrective-rotation output).
