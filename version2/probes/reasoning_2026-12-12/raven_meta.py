"""Read the public RAVEN release with generator metadata (Hugging Face dataset HuggingFaceM4/RAVEN, test split, one
parquet per layout; download into CS598_cvh/data_raven_hf/<config>_test.parquet). TEXT ONLY: the images are never read.

load(config, n, skip) -> list of puzzles:
  {"id", "config", "gold" (letter), "rules": [{attr: rule name} per component],
   "components": [name per component],
   "panels": 16 panels (8 grid cells then 8 options), each a list (one per component) of entities
             [{"type", "size", "color", "slot"}], slot = 1-based index of the entity's box in the layout's position list}
"""
import ast, os, re
import xml.etree.ElementTree as ET
import pyarrow.parquet as pq
C = os.environ["CS598_ROOT"]
DATA = C + "/data_raven_hf"
CONFIGS = ["center_single", "distribute_four", "distribute_nine", "left_center_single_right_center_single",
           "up_center_single_down_center_single", "in_center_single_out_center_single", "in_distribute_four_out_center_single"]
TYPE = {1: "triangle", 2: "square", 3: "pentagon", 4: "hexagon", 5: "circle"}


def parse(meta, target, pid, config):
    meta = re.sub(r' (mask|real_bbox)="[^"]*"', "", meta)
    root = ET.fromstring(meta)
    rules = [{r.get("attr"): r.get("name") for r in g} for g in root.find("Rules")]
    panels, names = [], None
    for p in root.find("Panels"):
        comps = []; nm = []
        for comp in p.find("Struct"):
            lay = comp.find("Layout"); boxes = [tuple(b) for b in ast.literal_eval(lay.get("Position"))]
            nm.append(comp.get("name"))
            ents = [{"type": int(e.get("Type")), "size": int(e.get("Size")), "color": int(e.get("Color")),
                     "slot": boxes.index(tuple(ast.literal_eval(e.get("bbox")))) + 1} for e in lay]
            comps.append(sorted(ents, key=lambda e: e["slot"]))
        panels.append(comps); names = nm
    assert len(panels) == 16
    return {"id": f"{config}/{pid}", "config": config, "gold": "ABCDEFGH"[target], "rules": rules, "components": names, "panels": panels}


def load(config, n=None, skip=0):
    f = pq.ParquetFile(f"{DATA}/{config}_test.parquet")
    rows = f.read(columns=["metadata", "target", "id"]).to_pylist()
    rows = rows[skip: skip + n if n else None]
    return [parse(r["metadata"], r["target"], r["id"], config) for r in rows]
