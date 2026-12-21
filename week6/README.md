# 6. hafta: temas sonrası haptik veri ve VLA çözünürlük analizi

Hazırlık: 23 Aralık toplantısı. Hocanın 5. hafta e-postasındaki isteklere göre düzenlendi:

> Kontak verilerinin zamana, relative başlangıç pose'una (position + orientation) ve hareket hızına (linear and angular velocity) bağlı değişimi.
> Kontak verileri: (1) normal ve tanjant kuvvetler, (2) μ = √(Ftx² + Fty²) / Fn, (3) pime göre torklar.

Komut sözlüğü bu aşamada kapsam dışı bırakıldı.

## Özet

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

Veri: 5. hafta 43 koşu + 6. hafta 42 koşu. 5. haftadaki tek 4,5 mm/s pilot koşusu hız serisine uymadığı için analizden çıkarıldı; analiz 84 koşu. Her koşul 3 tekrar. Simülasyon deterministik olduğu için 5. haftanın 3 tekrarı birebir aynı sonucu veriyor (saçılım bilgisi taşımaz). 6. haftada 2. ve 3. tekrarlara ±0,05 mm konum ve ±0,25° açı sapması eklendi; saçılım yalnızca bu koşullarda anlamlı.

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

## 4. VLA: model deliği yeterince göremiyor olabilir

OpenVLA-OFT'nin kapalı çevrim denemelerinde pim deliğin ~5 mm yanında kalıyor. Olası temel neden çözünürlük (`evidence/model_girisi_cozunurluk.png`):

| | Delikte 1 mm | 0,75 mm boşluk | Delik çapı |
|---|---|---|---|
| Kamera, 640×480 | 1,58 px | 1,2 px | 15 px |
| Model girişi, 224×224'e küçültülmüş | 0,60 px | **0,45 px** | 5,7 px |
| 160×160 sabit kırpma → 224 | 2,2 px | 1,6 px | 21 px |

İzin verilen hizalama hatası model girişinde yarım pikselden küçük. Bu yüzden `v2-crop/` ile delik çevresinden sabit kırpmalı yeni bir eğitim başlatıldı (aynı veri, aynı 5.000 adım, faz dengeli). Kırpma penceresi 323 senaryonun tamamında pimi ve deliği içeriyor. Eski ve yeni model 25 doğrulama senaryosunda karşılaştırılacak; kırpmalı eğitim bitti, değerlendirmeler VALAR'da sürüyor (sonuç bu README'ye eklenecek).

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
| `evidence/grafikler/` | zaman ve özet grafikleri, `haptic_stats.json` |
| `evidence/veri/` | 120 Hz analiz tabloları ve koşu özetleri (5. ve 6. hafta) |
| `evidence/*.mp4`, `*.png` | vektör videoları, çözünürlük şekli |

`haptic-matrix/matrix_rerun_note.json`: 5 koşu, rastgele açı sapması yuvarlamada 20° sınırını 1e-6 derece aştığı için ilk denemede başlamadan durdu; 19,999°'ye sınırlanıp yeniden koşuldu.

---

## English summary (for the Shanghai team)

- **Data:** 84 Isaac Lab insertion runs (UR5, 4 mm peg, 0.75 mm radial clearance), 3 repeats per condition, logged at 120 Hz from first contact. Varied: tilt 0–20° about X, Y and diagonal; lateral offset 0–1 mm in X and Y; descent speed 2–10 mm/s; post-contact rotation ±2 °/s.
- **Per-contact-patch decomposition:** PhysX reports zero normal force at rim contacts while still reporting friction. We cluster contact points by side of the hole and assign the missing normal from the aggregate contact-force matrix. Result: sliding μ = 0.300 (5–95 %: 0.299–0.306, n = 5,880) (sim dynamic μ = 0.3); sticking μ stays at or below the static limit 0.4 except for 0.15 % of samples above 0.42.
- **Torque check:** patch-based tip torque vs. Newton–Euler tip torque, median difference 0.52 mN·m (p95 2.1 mN·m; typical |τ| 26 mN·m).
- **Findings:** insertion depth falls monotonically with tilt and is symmetric in X/Y, but the load remaining after the 5 N guard latches the pose is not. Measured jam depths match the two-point contact geometry within 0.04 mm at 10–20°. Tip torque separates the tilt axis (τx vs. τy). Offsets up to 0.5 mm enter without contact; at 0.75 mm (= clearance) the peg rubs the wall and one of six runs was blocked at the rim. Rotating toward vertical after contact at 10° recovers depth (8.5 → 13 mm). This is the corrective behaviour a haptic policy should learn.
- **VLA:** at 224×224 the 0.75 mm clearance is < 0.5 px; a fixed-crop retrain is under evaluation.
- **Open questions:** see section 5 (wrench input format and frame, history window, sensor mounting, corrective-rotation output).
