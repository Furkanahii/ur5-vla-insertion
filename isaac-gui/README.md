# Isaac Sim arayüzünü Mac'te tarayıcıdan kullanma

Tam Isaac Sim 5.1 editörü VALAR'da bir GPU'da çalışır; görüntüsü SSH üzerinden Mac'e gelir, fare ve klavye geri gider. Sahne: UR5, pim, delik ve üç serbest küp. Yalnızca keşif içindir; deney sonucu üretmez.

```bash
# VALAR'da: GPU ayır (T4 yeterli), sonra editörü bu iş içinde başlat
sbatch --partition=ai --account=ai --qos=ai --gres=gpu:tesla_t4:1 --cpus-per-task=4 --mem=32G --time=03:00:00 --wrap "sleep 10800"
VLA_PROJECT_ROOT=/scratch/$USER/vla-hpc ACCEPT_EULA=Y srun --jobid=JOB --overlap --cpus-per-task=4 bash run_gui.sh
# Mac'te (açık SSH oturumuyla): sonra http://127.0.0.1:8791
VLA_SSH_HOST=kullanici@login.valar.ku.edu.tr python3 serve.py JOB
```

`ACCEPT_EULA=Y`, NVIDIA lisansını kabul ettiğiniz anlamına gelir. İlk açılış gölgelendirici derlemesi yüzünden ~4 dk, sonrakiler ~50 sn sürer. Ağda açık port yoktur: editöre yalnızca hesabınıza ait bir Unix soketinden, Mac'te yalnızca 127.0.0.1'den ulaşılır.

- Oynat/durdur: soldaki ▶ / ■. Durdur sahneyi başlangıç hâline getirir.
- Kamera: Alt (⌥) + sol sürükle döndürür, tekerlek yakınlaştırır, sağ sürükle bakış yönünü çevirir.
- Yerçekimi: Stage > `PhysicsScene` > Property > `Gravity Magnitude` (çift tıklayıp yazın). Sürtünme: Stage > `InsertionMaterial`.
- Kolun kendi parçaları yerçekiminden etkilenmez (deneylerdeki telafiye karşılık gelir); değişikliği küplerde görürsünüz.
- Kuvvet, μ ve tork grafikleri burada yoktur; onlar `week6/` altındadır.
