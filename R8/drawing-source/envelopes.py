"""Габаритные модели R8. Python 3.12 и build123d 0.13. Локальная ось Z вверх."""
from pathlib import Path
from build123d import Box, Cylinder, Pos, Color, Compound, export_step

out=Path(__file__).resolve().parents[1]/"models"
out.mkdir(exist_ok=True)
def body(label, color, size, offset):
    part=Pos(*offset)*(Box(*size) if len(size)==3 else Cylinder(*size))
    part.label=label
    part.color=Color(*color)
    return part

def save(label, items):
    step=Compound(children=items)
    step.label=label
    export_step(step, out/(label+".step"))

# https://product.tdk.com/ja/search/inductor/inductor/smd/info?part_no=VLS3015ET-100M
tin=(0.79,0.79,0.78)
save("VLS3015ET", [
    body("Body",(.20,.20,.21),(3,3,1.42),(0,0,.79)),
    *[body("Contact",tin,(1,3,.08),(x,0,.04)) for x in (-1,1)]])
# https://www.digikey.com/en/products/detail/shenzhen-sctf-electronics/SX3M2-048M20F30TNN/25572925
save("SX3M", [
    body("Ceramic",(.88,.87,.83),(3.2,2.5,.51),(0,0,.335)),
    body("Lid",tin,(3.06,2.36,.35),(0,0,.765)),
    body("Pin 1",(.2,.2,.2),(.16,.01),(-1.05,-.825,.945)),
    *[body("Contact",(.86,.71,.26),(.88,.69,.08),(x,y,.04))
      for x in (-1.05,1.05) for y in (-.825,.825)]])
