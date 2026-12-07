# Deneysel Isaac Lab keşif araçları

Bu araçlar robotu, kamerayı ve sahne nesnelerini elle incelemek için geliştirildi. Öğrenilmiş politika veya kanonik eğitim verisi üretmez. 5. hafta için gerekli veri ve çalışma girişi [teknik devir belgesindedir](../week4/HANDOFF_WEEK5.md).

| Giriş | İşlev | Durum |
| --- | --- | --- |
| `job.slurm`, `explore_ur5.py` | WebRTC sahnesi, kamera görünümleri, uzman, dondurma, engel ekleme/çıkarma, sahne kopyası | A40 üzerinde `EXPLORER_READY` görüldü. Mac WebRTC uçtan uca görüntüsü doğrulanmadı |
| `udp_tunnel.py` | İzinli SSH oturumu üzerinden sinyal/medya aktarım denemesi | Ağ koşullarına bağımlı deneysel yardımcı |
| `web.slurm`, `web_explore_ur5.py` | Yetkilendirilmiş HTTP keşif alternatifi | `.http-token` yerelde/VALAR’da ayrıca sağlanır, depoya konmaz |
| `desktop.slurm`, `desktop-inside.sh`, `prepare_desktop_system.py` | VNC/masaüstü alternatifi | `bin/` bağımlılıkları ve `.vnc-auth` ayrıca hazırlanır, depoya konmaz |

Betikler kardeş `rigid-insertion/` ve `ur5-pilot/` tarihsel sahne kaynaklarını bekler. Mevcut SIF yolu `VLA_PROJECT_ROOT=/scratch/hpc-mkaraman/vla-hpc` ile seçilebilir. Lisans kabulü ve GPU tahsisi gerekir. Bunlar haftalık kanıtların yerine geçmez.

İndirilen istemci DMG’si, oturum dizinleri, erişim token’ları ve VNC kimlik bilgileri sürümlenmez. WebRTC istemcisi NVIDIA’nın resmi dağıtımından ayrıca edinilir. Bu deneysel araçların tam uçtan uca kurulması 5. hafta eğitimine başlamak için zorunlu değildir.

Sahne panelinde nesne değiştirmek, betikli uzmanın delik pozu varsayımını kendiliğinden güncellemez. Kaydedilen USD kopyasının varlık bağımlılıkları ayrıca korunmalı. Özgün görev ve veriler üzerine yazılmaz.
