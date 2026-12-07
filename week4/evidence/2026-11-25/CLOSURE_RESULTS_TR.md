# Dördüncü hafta - son veri kontrolü

- Üç fizik kontrolü geçti; iki negatif kontrolde görev başarısızlığı beklenen sonuçtur.
- 12/12 uzman gösterimi ve 12/12 bağımsız replay geçti.
- Yeni veride RLDS/TFDS piksel/eylem/chunk ve gerçek processor/collator kontrolü geçti.
- Normalizasyon yalnızca 8 eğitim gösterimindeki 1.200 geçişten hesaplandı.
- 27 koşunun 151 ham görüntü özeti ve 50 karelik kuvvet görselleri dosya düzeyinde doğrulandı.
- Kuvvetler değerlendirme alanındadır; ham bilek tepkisi saf dış temas wrench’i olarak doğrulanmış değildir.
- Yumuşak temas ertelendi. Fine tuning başlatılmadı.
- Kapalı delik görselinin insan incelemesi ve ortak şema onayı ayrı kapanış maddeleridir.

## Temas kontrolü özetleri

- aligned: fizik adımlarında en büyük normal kuvvet 0.000 N; görev başarısı True.
- rim: fizik adımlarında en büyük normal kuvvet 28.388 N; görev başarısı False.
- filled: fizik adımlarında en büyük normal kuvvet 28.937 N; görev başarısı False.

## Normalizasyon sınırına takılan geçişler

Bu sayılar gerçek yeni kayıtlardan hesaplandı; test verisine göre sınırlar yeniden ayarlanmadı.

```json
{
  "train": {
    "episodes": 8,
    "action_outside_bounds_per_dimension": [
      24,
      24,
      24,
      24,
      24,
      0,
      0
    ],
    "transitions": 1200,
    "proprio_outside_bounds_per_dimension": [
      23,
      22,
      24,
      24,
      24,
      0,
      0,
      0
    ]
  },
  "validation": {
    "episodes": 2,
    "action_outside_bounds_per_dimension": [
      0,
      0,
      7,
      29,
      0,
      0,
      0
    ],
    "transitions": 300,
    "proprio_outside_bounds_per_dimension": [
      0,
      0,
      6,
      21,
      0,
      0,
      0,
      0
    ]
  },
  "test": {
    "episodes": 2,
    "action_outside_bounds_per_dimension": [
      56,
      0,
      9,
      59,
      0,
      0,
      0
    ],
    "transitions": 300,
    "proprio_outside_bounds_per_dimension": [
      250,
      0,
      7,
      38,
      6,
      0,
      0,
      0
    ]
  }
}
```
