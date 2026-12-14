"""Восстановить входные пути исходных генераторов KiCad и КД в новом рабочем каталоге."""
from pathlib import Path
import json
import shutil
import sys
import zipfile

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
def safe(base,relative):
    f=(base/relative).resolve()
    if not f.is_relative_to(base.resolve()):
        raise ValueError(relative)
    return f

def prepare(dst):
    dst=dst.resolve()
    if dst.is_relative_to(REPO):
        raise ValueError("Укажите новый каталог вне репозитория")
    mapping=json.loads((HERE/"расположение.json").read_text("utf8"))
    dst.mkdir(parents=True,exist_ok=False)
    for old,current in mapping.items():
        dest=safe(dst,old)
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(safe(REPO,current),dest)
    for pattern in ("R3/charger","R3/main/fabrication"):
        src=dst/pattern
        archive,=src.glob("*.zip")
        with zipfile.ZipFile(archive) as z:
            folder=src/"01_Gerber"
            folder.mkdir(exist_ok=True)
            for name in z.namelist():
                safe(folder,name).write_bytes(z.read(name))
    print("Входные данные генераторов",dst)

if __name__=="__main__":
    if len(sys.argv)!=2:
        raise SystemExit("python подготовить.py <новый каталог вне репозитория>")
    prepare(Path(sys.argv[1]))
