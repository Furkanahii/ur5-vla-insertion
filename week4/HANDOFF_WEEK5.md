# 4. hafta teknik devri ve 5. hafta başlangıcı

7 Aralık 2026. Bu belge, çalışan kodu, veriyi, doğrulamayı ve sonraki uygulama işlerini devreder. Kişisel toplantı ve sunum hazırlık notları bu depoda tutulmaz.

## Devredilen durum

Rijit görev, uzman gösterimleri, replay ve model veri adaptörü hazır. Öğrenilmiş UR5 politikası henüz eğitilmedi. Yeni sorumlu mevcut VALAR ortamında veri yükleyiciyi doğrulayıp 5–6. haftanın eğitim ve kapalı çevrim geliştirmesine başlayabilir. Eğitim girişine UR5 yükleyicisinin bağlanması ve simülasyonda politika yürütücüsü bu aşamanın uygulama işleridir.

Yumuşak temas yapılabilirlik deneyi ve raporu tamamlandı. Fizik kalite kapısı geçmedi. [Asıl plan](../project-plan-source.txt), bu durumda engeli raporlayarak rijit VLA hattıyla devam etmeyi açıkça öngörüyor.

## Devir doğrulaması

7 Aralıkta GitHub’dan yeni klon alındı. Yedi grupta 66 CPU testi temiz klonda ve [GitHub Actions üzerinde](https://github.com/Furkanahii/ur5-vla-insertion/actions/runs/47902309415) geçti. VALAR’daki temiz klon denetimi `2161587`, `7b59a1c8de5f4b08aa5e368ff6653409dece9d9b` kaynak commit’iyle tamamlandı. 1.812 gözlem piksel piksel, 1.800 eylem, 1.144 eğitim ve 286 doğrulama chunk’ı ile gerçek processor/collator batch’i geçti. 23 güncel görev/adaptör kaynak dosyası canonical veri yapımının kaynağıyla birebir eşleşti.

[Makine tarafından üretilen devir kanıtı](evidence/2026-12-07/handoff-valar-2161587.json) model ağırlığı yüklenmediğini, eğitim başlamadığını ve simülasyon yeniden başlatılmadığını da kaydeder. Mevcut hesabın dosya/ortam erişimi sınandı. Başka bir kullanıcının erişimi bu sonuçtan çıkarılamaz.

## 3–4. hafta kapsamının karşılığı

| Plandaki iş | Tamamlanan çıktı ve kanıt | Kalan sınır |
| --- | --- | --- |
| UR5, rijit pim ve delik sahnesi | `rigid-insertion/`, fizik kontrol dizisi `2100932_0..2` | Gerçek UR5 kalibrasyonu sonraki laboratuvar aşaması |
| Kartezyen uzman, eşzamanlı kamera/poz/eylem | `2100963_0..11`, 12 başarılı gösterim | Delik pozunu simülatörden bilen betikli uzman |
| Yeniden oynatılabilir gösterimler | Bağımsız delta replay `2101017_0..11`, yeniden denetim `2160583` | Öğrenilmiş politika başarısı ölçülmedi |
| Ortak gözlem–eylem şeması | `episode.py`, `pilot_manifest.json`, sürümlü TCP ve split | Öğrencilerin/danışmanın ortak incelemesi otomatik testten çıkarılamaz |
| OpenVLA veri adaptörü | Taze TFDS yapımı `2160626`, görüntü/eylem/chunk ve gerçek processor/collator kontrolü | Fine-tuning girişi 5–6. hafta işi |
| Ayrı VLA’sız rijit–yumuşak sahne | 16 matris koşulu, 5 ek deneme, `SOFT_FEASIBILITY.md` | Girişim, kararlılık, tekrar, kuvvet ve malzeme doğrulaması açık |
| Kayıt ve tekrar üretim | Kaynak snapshot’ları, küçük videolar, sayısal sonuçlar, iki doğrulanmış kalıcı arşiv | Büyük veri ve çalışma ortamları GitHub dışında |

Ek açı çalışması 32 eğik ve 2 dik referans içerir. Bu 34 koşul eğitimden dışlanmıştır. Her koşul bir kez çalıştırılmıştır. Daha geniş bir istatistiksel benchmark sayılmaz.

## Kaynakların tek başlangıç noktası

Bu belgedeki göreli kod yolları `week4/` içindedir. Depo kökündeki `rigid-insertion/` ve `data-adapter/`, 15 Kasım pilotunun tarihsel sürümleridir. Yeni eğitim geliştirmesinde `week4/rigid-insertion/` ve `week4/data-adapter/` kullanılmalı.

| Dosya | Görevi |
| --- | --- |
| `rigid-insertion/run_insertion.py` | Isaac Lab sahnesi, uzman ve replay döngüsü |
| `rigid-insertion/job.slurm` | `validation`, `dataset`, `replay` işleri |
| `rigid-insertion/episode.py` | Durum, `pose_delta`, `apply_delta`, model girdisi beyaz listesi |
| `rigid-insertion/pilot_manifest.json` | Geometri, kamera, kontrol ayarları ve donmuş 12 senaryo |
| `rigid-insertion/check_force_insertion.py`, `check_matrix.py` | Tek koşu ve tam gösterim/replay dizisi kontrolleri |
| `data-adapter/build_dataset.py`, `adapter_core.py`, `ur5_tfds.py` | Kaynak gösterimleri doğrulama, eğitim istatistiği, RLDS/TFDS yazımı |
| `data-adapter/ur5_loader.py` | `UR5RLDSDataset`, upstream normalizasyon ve chunk sözleşmesi |
| `data-adapter/smoke_adapter.py` | Ham kayıtla piksel/eylem/chunk ve gerçek batch karşılaştırması |
| `build_adapter.slurm` | Yeni bir 12 gösterimli diziden ayrı TFDS yapımı |
| `check_handoff.slurm`, `check_handoff.py` | Temiz klondan mevcut veriyi ve gerçek yükleyici batch’ini tekrar doğrulama |
| `archive_data.slurm` | 7 Aralık tarihli veri yedeğini üreten, mevcut scratch yollarına bağlı arşivleme betiği |

## VALAR dosyaları ve sürümler

Mevcut yetkili proje hesabındaki kök `/scratch/hpc-mkaraman/vla-hpc`. Parola, VPN oturumu veya Authenticator bilgisi depoda bulunmaz. Farklı bir VALAR hesabı kullanılırsa dosya okuma ve Slurm hesap erişimi ayrıca sağlanmalıdır. Bu denetim mevcut yetkili hesapla yapılır.

| Kaynak | Tam yol |
| --- | --- |
| Python 3.10.14 | `/scratch/hpc-mkaraman/vla-hpc/.runtime/env/bin/python` |
| OpenVLA-OFT | `/scratch/hpc-mkaraman/vla-hpc/.runtime/openvla-oft` |
| Ham 12 gösterim | `/scratch/hpc-mkaraman/vla-hpc/rigid-force-20261125/runs/2100963_0` ile `2100963_11` |
| Bağımsız replay | `/scratch/hpc-mkaraman/vla-hpc/rigid-force-20261125/runs/2101017_0` ile `2101017_11` |
| Güncel veri paketi | `/scratch/hpc-mkaraman/vla-hpc/week4-canonical/builds/2160626` |
| TFDS | `/scratch/hpc-mkaraman/vla-hpc/week4-canonical/builds/2160626/tfds/ur5_insertion_pilot/1.0.0` |
| Eğitim normalizasyonu | `/scratch/hpc-mkaraman/vla-hpc/week4-canonical/builds/2160626/train_statistics.json` |
| Model önbelleği | `/scratch/hpc-mkaraman/vla-hpc/.runtime/huggingface` |
| Isaac Lab SIF | `/scratch/hpc-mkaraman/vla-hpc/ur5-pilot/.runtime/isaac-lab-2.3.0-amd64.sif` |
| Büyük açı ham verisi | `/scratch/hpc-mkaraman/vla-hpc/angle-study/runs` ve `/scratch/hpc-mkaraman/vla-hpc/angle-study/expansion-2026-11-25/runs` |
| Yumuşak ana ve ek deneyler | `/scratch/hpc-mkaraman/vla-hpc/soft-contact-week4` ve `/scratch/hpc-mkaraman/vla-hpc/soft-contact-refined` |

OpenVLA-OFT commit’i `e4287e94541f459edc4feabc4e181f537cd569a8`. Referans LIBERO checkpoint’i `moojink/openvla-7b-oft-finetuned-libero-10`, önbellek snapshot’ı `95220f9a3421a7ff12d4218e73d09ade830fa9a3`. Bu modelin Panda/LIBERO performansı UR5 için hazır başarı anlamına gelmez. Eğitim başlangıç checkpoint’i ve head seçimleri 5. haftada açıkça kaydedilmeli.

Simülasyon Isaac Lab 2.3.0 / Isaac Sim 5.1.0, Singularity 4.3.2 kullanır. SIF kaynak digest’i `nvcr.io/nvidia/isaac-lab@sha256:f1eae1f847cc77e00738d919138d78dde9a12589da9a83b4909555a4abeddb20`. Ayrı 6.2 referansı ana eğitim ortamının yerine geçmez.

## İlk komutlar

VPN ve yetkili SSH girişi sonrasında aşağıdaki komutlar VALAR Terminal’inde çalıştırılır. Klon hedefi henüz bulunmayan bir klasör olmalı.

```bash
module load git/2.9.5
cd /scratch/hpc-mkaraman/vla-hpc
git clone --depth 1 https://github.com/Furkanahii/ur5-vla-insertion.git week5-work
cd week5-work/week4
sbatch --partition=ai --account=ai --qos=ai check_handoff.slurm
```

Slurm iş numarasıyla `sacct -j IS_NUMARASI --format=JobID,State,ExitCode` kontrol edilir. Başarılı iş `WEEK5_HANDOFF_VERIFIED` yazar ve `builds/handoff-IS_NUMARASI/handoff_verification.json` üretir. Hata olursa `handoff-IS_NUMARASI.log` ve çıktı klasöründeki `adapter.log` incelenir.

Kontrol CPU kullanır, yeni veri veya model indirmez, model eğitmez, simülasyon başlatmaz. Temiz kaynak, sabit OpenVLA sürümü, paket bağımlılıkları, manifest/statistik hashleri, önbellekte ağırlık dosyalarının varlığı, SIF varlığı ve gerçek veri yükleyici batch’i sınanır. Model shard’ları bu kontrolde yeniden kriptografik olarak hashlenmez. Özgün TFDS/istatistik dosyası üzerine yazılmaz.

Yeni GPU deneyini de temiz klondan başlatmak için `VLA_PROJECT_ROOT=/scratch/hpc-mkaraman/vla-hpc` ortam değişkeniyle mevcut SIF kullanılır. `rigid-insertion/job.slurm` için [4. hafta komutları](README.md) izlenir. Mevcut `2100963` dizisini yeniden üretmek 5. haftaya geçiş önkoşulu değildir.

## Veri sözleşmesi

- Donmuş 8 eğitim / 2 doğrulama / 2 test. Toplam 1.800 eylem ve terminal gözlemlerle 1.812 gözlem. Eğitim istatistiği yalnızca 8 bölümün 1.200 geçişinden hesaplanır.
- 20 Hz kontrol, 120 Hz fizik. Kamera 640×480 ham RGB, yükleyicide 224×224. Model girdisi tek kamera, `Insert the peg into the hole.` yazılı talimatı ve 8 proprio kanalı.
- Proprio, taban çerçevesinde TCP XYZ metre, yönelim rotasyon vektörü radyan ve iki sabit tool kanalıdır. TCP pim ucudur, `tip_z_up_v1` sözleşmesi ve bölüm metadata’sındaki tool ofseti korunur.
- Eylem `[dx,dy,dz,drot_x,drot_y,drot_z,0]`. Çeviri metre, dönme radyan. Taban çerçevesi, `q_target = q_delta × q_observed`. Euler açısı veya eklem komutu değildir.
- 8 eylemlik chunk, boyut `(B,8,7)`. Terminal yer tutucusu etiketlenmez, bölüm sonundaki son 7 başlangıç indeksi atılır. 1.144 eğitim ve 286 doğrulama chunk’ı.
- Normalizasyon `BOUNDS_Q99`, kaydedilmiş minimum açıklıklar ve maskelerle. Sabit kanallar sıfır. Yeni politikada model eylemi aynı eğitim istatistiğiyle fiziksel birime geri çevrilmeli. `normalize` ve maske davranışı sınanmalı, sessizce farklı ölçek kullanılmamalı.
- Delik pozu, uzman hedefi, başarı etiketi ve kuvvet ölçümleri model girdisi değildir. `model_inputs` beyaz listesi korunur. Replay ve açı karşılaştırması eğitim verisine katılmaz.
- Test ayrımı eğitim/hiperparametre seçimi için kullanılmaz. Yükleyici `train` ve `validation` sunar, `test` çağrısını bilinçli olarak reddeder. TFDS testi teknik olarak piksel/eylem tutarlılığı için denetlenmiştir.
- Ham net normal kuvvet ve bilek tepkisi kalibre edilmiş dış temas wrench’i sayılmaz. Güvenilir kuvvet koşullu eğitim için mevcut kanıt yeterli değildir.

Manifestin kanonik JSON içeriği SHA256 `92c906c40261a90651ed609ff0da300456491e220afcc63bc225d771a6e77483`, eğitim istatistiği SHA256 `bd466161d8b010d97cccdf06ecdd0b7119f973336c331bfffd3356a93633b535`.

## 5–6. haftada uygulanacak işler

1. Mevcut pilotun dar kapsamasını ve `clipping_report.json` dosyasını incele. Daha geniş başlangıç pozları için yeni manifest sürümü ve bölüm bazlı sabit ayrım oluştur. Eski sonuçları üzerine yazma. Yeni veri sürümünde istatistiği yeniden yalnızca eğitimden hesapla.
2. Ayrı bir `codex/week5-training` dalında upstream `vla-scripts/finetune.py` akışının veri oluşturma noktasına `UR5RLDSDataset` seçimini bağla. Mevcut upstream giriş bu özel sınıfı kendiliğinden seçmez. Tek kamera, proprio, action head ve 8’li chunk ayarlarını açıkça eşleştir.
3. Eğitim başlatmadan önce gerçek tek batch’te kayıp/geri yayılım denemesini, normalizasyon tersini ve başlık boyutlarını doğrula. Checkpoint kaynağını, dondurulan/eğitilen parametreleri, seed’i, batch’i, öğrenme oranını ve kayıp eğrisini kaydet. Bu haftanın veri smoke testi geri yayılım içermez.
4. İlk fine-tuning’i çalıştır ve checkpoint’i veri sürümü/istatistik/source commit’iyle birlikte kaydet. Bu depoda henüz UR5’e fine-tune edilmiş checkpoint yok.
5. `run_insertion.py` içine ayrı bir model/policy dalı ekle. Mevcut yürütücü uzman ve replay destekler. Kamera + metin + proprio → model → fiziksel birime dönüştürülmüş delta → `apply_delta` → sınırlanmış hedef → IK/fizik → yeni gözlem döngüsünü kur. Chunk’ın kaç adımının uygulanacağı ve yeniden planlama sıklığı açık olsun.
6. Aynı tutulmuş koşullarda ilk kapalı çevrim giriş denemelerini uzmanla karşılaştır. Başarı derinlik/hizalama/tutma koşullarından ölçülsün. Başarı oranı, son hata, süre ve sıkışma/recovery sonuçları ayrı raporlansın. Kamera videosu tek başına politika başarısı kanıtı değildir.

Yumuşak deliği eğitim hedefine katmak fizik kalite kapısının kapanmasına bağlıdır. Önce rijit model hattını sürdürmek planla uyumludur.

## Kalıcı yedek ve geri yükleme

| Arşiv | İçerik | Doğrulanmış SHA256 |
| --- | --- | --- |
| `/home/hpc-mkaraman/research-backups/week4-2101088-20261125-015218.tar.gz` | Rijit ham RGB/eylem, replay/kuvvet referansları ve tarihli teslim | `b4c7e4201adbbbe99dcee4f06776fbb12b0b2983d9963e8687eebcb53a101ecf` |
| `/home/hpc-mkaraman/research-backups/week4-complete-2160646.tar.gz` | Açı ham verisi, yumuşak ana/ek koşullar, 7 Aralık audit ve taze canonical TFDS | `99269fdd8b8c34d14eb7eaf89d6a80ef679bbc70e4d0479a63a87a8c6c9b6d2a` |

Arşivler scratch temizliğine karşı home alanında korunur. Runtime, SIF, Python ortamı ve model ağırlıkları veri arşivlerine dahil değildir. Bunlar yukarıdaki mevcut önbelleklerde tutulur, yeniden kurulum gerekirse `HPC_SETUP.md` ve sabit sürümler izlenir.

Geri yükleme önce yeni ve boş bir klasöre yapılmalı. `sha256sum ARSIV` beklenen değerle karşılaştırılır, `tar -tzf ARSIV` ile kök üyeleri incelenir, sonra `tar -xzf ARSIV -C YENI_BOS_KLASOR` kullanılır. Hedef alt yollarına göre `UR5_DATASET`, `RIGID_PROJECT`, `VLA_PROJECT_ROOT` ayarlanabilir. Tam arşiv açıp mevcut deneylerin üstüne yazılmaz.

[Kanıt klasörü](evidence/2026-12-07/) · [Yumuşak yapılabilirlik](SOFT_FEASIBILITY.md) · [Deney videoları](EXPERIMENT_MEDIA.md) · [Ekip iş kaydı](../ISSUES.md)
