"""Выпуск трёх СБ в рабочей копии. Аргумент — новый временный каталог за пределами проекта."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import pymupdf as pdf
from комплект import kd, projects, assembly_labels, save

if not __debug__:
    raise SystemExit("Для проверок нужен запуск Python без -O.")
src = Path(__file__).resolve().parent
repo = kd.parent
keys = ("main", "charger", "debug")
expected = {"main": (198, 18), "charger": (47, 17), "debug": (356, 21)}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path, sep=";"):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter=sep))


def match_components(key, folder, mount, variants, audit):
    specs = [r for r in rows(kd / folder / "spec_positions.csv") if r["ref"]]
    parts = [r for r in variants if r["project"] == key]
    columns = ("ref", "e3", "position", "footprint", "stage", "mount")
    def index(records):
        return sorted(tuple(r[c] for c in columns) for r in records)
    assert index(specs) == index(parts), folder
    if key == "charger":
        refs = [r["Ref"] for r in rows(mount / "positions.csv") if r["Installed"] == "1"]
    else:
        f = "mount_only.csv" if key == "main" else "pos_all.csv"
        refs = [r["Ref"] for r in rows(mount / f, ",")]
    count, groups = expected[key]
    assert len(set(refs)) == len(refs) == len(parts) == count == audit["count"]
    assert sorted(refs) == sorted(r["ref"] for r in parts)
    assert {int(r["variant"]) for r in parts} == set(range(1, groups + 1))
    assert len(audit["variants"]) == audit["variant_count"] == groups
    for v in audit["variants"]:
        subset = [r for r in parts if int(r["variant"]) == int(v["variant"])]
        assert len(subset) == v["count"] and all(r["caption"] == v["caption"] for r in subset)


def verify_page(page, code, rev, index, total, key, groups):
    unit = 72 / 25.4
    width, height = (round(a / unit) for a in (page.rect.width, page.rect.height))
    size = (594, 420) if key == "charger" else (1189, 841) if key == "debug" and index == 1 else (841, 594)
    assert (width, height) == size
    def box(*coords):
        clip = pdf.Rect(*[v * unit for v in coords])
        return "".join(page.get_text(clip=clip).split())
    stamp = box(width - 135, height - 61, width - 3, height - 4)
    assert code in box(18, 3, 95, 21) and code in stamp and rev in stamp
    assert "Лист" + str(index) in stamp and not page.get_images(full=True), (code, index)
    text = page.get_text()
    compact = "".join(text.split())
    assert "\ufffd" not in text and compact.count(code) >= 2
    if index == 1:
        assert "Листов" + str(total) in stamp and f"К({total - 1})" in compact
        assert f"налисте{total}." in compact and f"налисте{total - 1}." in compact
    if index == total - 1:
        assert "Изометрическаяпроекция" in compact and "К(1)" in compact
    if index == total:
        assert sorted(map(int, re.findall(r"Вариант\s+(\d+)\s*\(", text))) == list(range(1, groups + 1))
    return {"sheet": index, "mm": size, "graph_2": code, "graph_26": code, "revision": rev}


def merge(work):
    variants = work / "variants"
    csv_file = variants / "variants.csv"
    parts = rows(csv_file)
    assert {r["project"] for r in parts} == set(keys)
    checks = json.loads((variants / "variants.json").read_text("utf8"))
    results = {}
    copies = []
    for key, (folder, a, _, rev, _) in zip(keys, projects, strict=True):
        code = a + "СБ"
        name = code + ".pdf"
        title = f"{folder} · {code} · Сборочный чертёж · {rev}"
        mount = repo / "К изготовлению" / folder / "Монтаж"
        labels = assembly_labels(rev)
        count = len(labels)
        first = work / "debug" if key == "debug" else work / "first" / ("board-" + key)
        views = json.loads((work / "reverse" / (key + "_views.json")).read_text("utf8"))
        report = checks[key]
        assert report["code"] == views["code"] == code
        assert views["sheet"] == count - 1 and report["page"] == count
        assert not any(report["checks"].values()) and not views["lint"] and not views["check"]
        assert views["component_transforms_checked"] == report["count"]
        for source in (report["input_sha256"], views["hashes"]):
            for path, sha in source.items():
                assert digest(repo / path) == sha, path
        match_components(key, folder, mount, parts, report)
        assert digest(variants / (key + ".pdf")) == report["sha256"]
        result = work / name
        with pdf.open() as merged:
            for file in (first / name, work / "reverse" / (key + ".pdf"), variants / (key + ".pdf")):
                with pdf.open(file) as part:
                    merged.insert_pdf(part)
            assert len(merged) == count
            save(merged, [[1, s, i] for i, s in enumerate(labels, 1)], result, title)
        target = kd / folder
        copies.extend([(result, target / name), (result, mount / name)])
        pages = []
        with pdf.open(result) as final:
            for i, page in enumerate(final, 1):
                pages.append(verify_page(page, code, rev, i, count, key, report["variant_count"]))
                suffix = "" if i == 1 and rev == "R3" else "-" + str(i)
                png = work / (code + suffix + ".png")
                page.get_pixmap(dpi=120, colorspace=pdf.csGRAY, alpha=False).save(png)
                copies.append((png, target / "preview" / png.name))
        results[key] = dict(code=code, pdf_sha256=digest(result), pages=pages, views=views,
                            installation={k: v for k, v in report.items() if k not in ("sha256", "fonts")})
    checks_dir = kd / "Проверки"
    manifest = work / "assembly.json"
    manifest.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    copies.extend([(csv_file, checks_dir / csv_file.name), (manifest, checks_dir / manifest.name)])
    for source, dest in copies:
        shutil.copyfile(source, dest)
        assert digest(source) == digest(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    work = parser.parse_args().work.resolve()
    if work.is_relative_to(repo):
        parser.error("Временная папка должна находиться вне репозитория.")
    work.mkdir(parents=True, exist_ok=False)
    for script, args in [
        ("Браслет/sb_wrist.py", ["--out", work / "first"]),
        ("Отладочная/sb.py", ["--out", work / "debug"]),
        ("виды.py", [work / "reverse"]),
        ("монтаж.py", [work / "variants"]),
    ]:
        subprocess.run([sys.executable, "-B", "-X", "utf8", src / script, *args], check=True)
    merge(work)
