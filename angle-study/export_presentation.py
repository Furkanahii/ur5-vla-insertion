"""Publish audited study videos under descriptive names for the presentation."""
import json
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parent
PRESENTATION = ROOT.parent / "sunum-videolari"
ARCHIVE = PRESENTATION / "arsiv_05deg_alti"


def number(value):
    return f"{abs(value):g}".replace(".", "p")


def signed_axis(axis, value):
    sign = "arti" if value > 0 else "eksi" if value < 0 else ""
    return f"{axis}_{sign + '_' if sign else ''}{number(value)}deg"


def export():
    ARCHIVE.mkdir(parents=True,exist_ok=True)
    results = json.loads((ROOT / "results.json").read_text())
    plan_path = ROOT / "planned_cases.json"
    plan = json.loads(plan_path.read_text())
    case_key = lambda p: (p["protocol"], p["rotvec_x_deg"], p["rotvec_y_deg"])
    by_case = {case_key(c): c for c in plan["cases"]}
    catalog = []
    for r in results:
        x, y = (round(v, 6) for v in r["requested_rotvec_deg"][:2])
        angle = max(abs(x), abs(y))
        if x and y:
            orientation = f"{signed_axis('X', x)}_{signed_axis('Y', y)}"
        elif x or y:
            axis, value = ("X", x) if x else ("Y", y)
            orientation = f"{axis}_{'arti' if value > 0 else 'eksi'}"
        else:
            orientation = "dik_referans"
        method = {"prealign": "once_hizala", "hold_tilt": "egimi_koru"}[r["protocol"]]
        if r["task_success"]:
            outcome = "yerlestirme_basarili"
        elif r["guard_triggered"]:
            outcome = "kuvvet_esiginde_durdu"
        else:
            outcome = "yerlestirme_tamamlanmadi"
        name = f"{angle:02.0f}deg_{orientation}_{method}_{outcome}_kosu_{r['run']}.mp4"
        dest = (PRESENTATION if angle >= 5 else ARCHIVE) / name
        source = ROOT / "runs" / r["run"] / "study.mp4"
        shutil.copy2(source, dest)
        case = by_case.get((r["protocol"], x, y))
        if case:
            case.update(status="completed_audited", run_id=r["run"], task_success=r["task_success"])
        catalog.append({"video": str(dest.relative_to(PRESENTATION)), "result": r})

    pair_name = "05deg_X_arti_once_hizala_vs_egimi_koru_basarili_vs_kuvvet_esiginde_durdu.mp4"
    shutil.copy2(ROOT / "media/5deg_prealign_vs_hold.mp4", PRESENTATION / pair_name)
    twenty_pair_name = "20deg_X_arti_once_hizala_vs_egimi_koru.mp4"
    twenty_pair = ROOT / "media" / twenty_pair_name
    pair_links = [f"[Aynı +5° X başlangıcında iki yöntemin yan yana videosu]({pair_name})"]
    if twenty_pair.exists():
        shutil.copy2(twenty_pair, PRESENTATION / twenty_pair_name)
        pair_links.append(f"[Aynı +20° X başlangıcında iki yöntemin yan yana videosu]({twenty_pair_name})")
    plan_path.write_text(json.dumps(plan, indent=2) + "\n")
    (PRESENTATION / "buyuk_aci_video_listesi.json").write_text(
        json.dumps(catalog, indent=2) + "\n"
    )

    lines = [
        "# UR5 açı deneyleri",
        "",
        *pair_links,
        "",
        "Ana klasörde hedefi 5° ve üzeri olan başlangıçlar, arşivde önceki küçük açılar ve dik referanslar bulunur.",
        "Dosya adındaki işaret ve eksen komutlanan dönüşü, tablodaki eğim ölçülen başlangıcı gösterir.",
        "X ve Y, robot tabanı eksenleridir. Tablodaki her satır ayrı bir gerçek simülasyon koşusuna aittir.",
        "",
        "| X / Y komutu | Ölçülen eğim | Yöntem | Son derinlik | Son eğim | Ham kuvvet tepesi | Sonuç | Video |",
        "| --- | ---: | --- | ---: | ---: | ---: | --- | --- |",
    ]
    for entry in sorted(catalog, key=lambda item: item["video"]):
        r = entry["result"]
        x, y, _ = r["requested_rotvec_deg"]
        method = "Önce hizala" if r["protocol"] == "prealign" else "Eğimi koru"
        result = "Başarılı" if r["task_success"] else (
            "Kuvvet eşiğinde hedef durdu" if r["guard_triggered"] else "Yerleştirme tamamlanmadı"
        )
        lines.append(
            f"| {x:+.0f}° / {y:+.0f}° | {r['initial_tilt_deg']:.2f}° | {method} | "
            f"{r['final_depth_mm']:.2f} mm | {r['final_tilt_deg']:.2f}° | "
            f"{r['peak_net_normal_n_raw']:.2f} N | {result} | [Koşu {r['run']}]({entry['video']}) |"
        )
    lines.extend([
        "",
        "Eğimi koruma videosunda eşik aşıldığında robot ölçülen pozu hedef olarak tutar.",
        "Kuvvet sütunu ham net normal vektörün tepesidir. Her koşul bir kez çalıştırıldı.",
        "0° temel hareketi kontrol eder. 5°, 10°, 15° ve 20°, artan başlangıç hatası için seçilmiş pilot basamaklarıdır.",
        "Aynı açı, eksen ve yönde iki yaklaşımın karşılaştırılması, ön hizalamanın etkisini gösterir.",
        "Deneylerde çarpışma sonrası geri çekilme ve yeniden hizalanma adımı kullanılmadı.",
        "Koşuların durumları [deney matrisinde](../angle-study/planned_cases.json) yer alır.",
        "[Önceki küçük açıların arşivi](arsiv_05deg_alti/VIDEO_REHBERI.md).",
    ])
    (PRESENTATION / "VIDEO_REHBERI.md").write_text("\n".join(lines) + "\n")
    print(f"{len(catalog)} koşu videosu ve {len(pair_links)} karşılaştırma videosu hazır.")


if __name__ == "__main__":
    export()
