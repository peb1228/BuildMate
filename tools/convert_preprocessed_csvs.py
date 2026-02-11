#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
(카테고리)_통합_전처리_완료.csv -> /data/silver/<category>.jsonl (+ 옵션: /data/gold/catalog.jsonl)
ZIP 또는 디렉터리 입력 지원. 표준 라이브러리만 사용.
스키마:
{
  "schema":"v1",
  "id": str,
  "category": "cpu|gpu|mb|ram|psu|case|cooler|ssd|hdd",
  "name": str,
  "brand": str|null,
  "specs": {...},          # 규칙/스코어링에 쓰는 핵심 필드
  "extras": {...},         # 나머지 보존(이미지 URL 등)
  "offer": { "price": int|null, "currency": "KRW", "url": null, "in_stock": bool|null, "retailer": null }
}
"""
from __future__ import annotations
import argparse, csv, json, re, sys, zipfile, tempfile, shutil
from pathlib import Path
from typing import Dict, Any, Optional, Iterable, Tuple

TRUE_SET = {"1","true","yes","y","t","in_stock","재고있음","가능","있음"}
FALSE_SET = {"0","false","no","n","f","out_of_stock","재고없음","불가","없음"}

def strip_bom(s: str) -> str:
    return s.lstrip("\ufeff").strip()

def to_bool(v: Any) -> Optional[bool]:
    if v is None: return None
    s = str(v).strip().lower()
    if s in TRUE_SET: return True
    if s in FALSE_SET: return False
    return None

def to_int(v: Any) -> Optional[int]:
    if v is None: return None
    s = str(v).strip()
    if s == "": return None
    try:
        return int(float(s))
    except:
        m = re.search(r"[-+]?\d*\.?\d+", s)
        if not m: return None
        try:
            return int(float(m.group()))
        except:
            return None

def assign_path(obj: dict, dotted: str, value: Any) -> None:
    cur = obj
    parts = dotted.split(".")
    for p in parts[:-1]:
        cur = cur.setdefault(p, {})
    cur[parts[-1]] = value

CAT_MAP = {
    "CPU": "cpu",
    "GPU": "gpu",
    "MOBO": "mb",
    "RAM": "ram",
    "POWER": "psu",
    "CASE": "case",
    "COOLER": "cooler",
    "SSD": "ssd",
    "HDD": "hdd",
}

# 파일명 예: 'GPU_통합_전처리_완료.csv' -> 'GPU'
FNAME_RE = re.compile(r"^([A-Za-z]+)_통합_전처리_완료\.csv$")

def detect_category_from_filename(name: str) -> Optional[str]:
    m = FNAME_RE.match(Path(name).name)
    if not m: return None
    key = m.group(1).upper()
    return CAT_MAP.get(key)

def base_doc(category: str) -> dict:
    # category별 기본 specs 필수키 형식 맞춤(없어도 동작)
    return {"schema":"v1", "category":category, "specs":{}, "extras":{}, "offer":{"currency":"KRW"}}

def normalize_common(row: Dict[str, Any], out: dict) -> None:
    # name, brand, price, stock
    name = row.get("product_name") or row.get("name")
    if name: out["name"] = str(name).strip()
    brand = row.get("brand")
    if brand: out["brand"] = str(brand).strip()

    price = to_int(row.get("price"))
    if price is not None: assign_path(out, "offer.price", price)

    in_stock = to_bool(row.get("stock_status"))
    if in_stock is not None: assign_path(out, "offer.in_stock", in_stock)

    # 이미지 URL은 extras로
    img = row.get("image_url")
    if img: out["extras"]["image_url"] = str(img).strip()

def norm_cpu(row: Dict[str, Any]) -> dict:
    out = base_doc("cpu")
    normalize_common(row, out)
    m = out["specs"]
    m["cores"] = to_int(row.get("cores"))
    m["threads"] = to_int(row.get("threads"))
    # GHz -> MHz
    ghz = row.get("base_clock_ghz")
    if ghz is not None:
        try: m["base_clock_mhz"] = int(float(str(ghz).strip())*1000)
        except: m["base_clock_mhz"] = to_int(ghz)  # fallback
    m["tdp_w"] = to_int(row.get("tdp_w"))
    sock = row.get("socket")
    if sock: m["socket"] = str(sock).strip()
    igpu = to_bool(row.get("integrated_gpu"))
    if igpu is not None: m["integrated_gpu"] = igpu
    m["l3_cache_mb"] = to_int(row.get("l3_cache_mb"))
    return out

def norm_gpu(row: Dict[str, Any]) -> dict:
    out = base_doc("gpu")
    normalize_common(row, out)
    m = out["specs"]
    if row.get("chipset"): m["chipset"] = str(row["chipset"]).strip()
    m["vram_gb"] = to_int(row.get("vram_gb"))
    if row.get("memory_type"): m["memory_type"] = str(row["memory_type"]).strip()
    m["base_clock_mhz"] = to_int(row.get("base_clock_mhz"))
    m["boost_clock_mhz"] = to_int(row.get("boost_clock_mhz"))
    m["tbp_w"] = to_int(row.get("power_draw_watt"))
    m["recommended_psu_w"] = to_int(row.get("recommended_psu_watt"))
    if row.get("pcie_version"): m["pcie_gen"] = str(row["pcie_version"]).strip()
    m["length_mm"] = to_int(row.get("length_mm"))
    m["cooling_fans"] = to_int(row.get("cooling_fans"))
    zf = to_bool(row.get("zero_fan"))
    if zf is not None: m["zero_fan"] = zf
    rgb = to_bool(row.get("rgb"))
    if rgb is not None: m["rgb"] = rgb
    bp = to_bool(row.get("backplate"))
    if bp is not None: m["backplate"] = bp
    return out

def norm_mb(row: Dict[str, Any]) -> dict:
    out = base_doc("mb")
    normalize_common(row, out)
    m = out["specs"]
    if row.get("chipset"): m["chipset"] = str(row["chipset"]).strip()
    if row.get("socket"): m["socket"] = str(row["socket"]).strip()
    if row.get("form_factor"): m["form_factor"] = str(row["form_factor"]).strip()
    if row.get("memory_type"): m["ram_type"] = str(row["memory_type"]).strip()
    m["m2_slots"] = to_int(row.get("m2_slots"))
    if row.get("pcie_version"): m["pcie_version"] = str(row["pcie_version"]).strip()
    ws = to_bool(row.get("wifi_support"))
    if ws is not None: m["wifi_support"] = ws
    return out

def norm_ram(row: Dict[str, Any]) -> dict:
    out = base_doc("ram")
    normalize_common(row, out)
    m = out["specs"]
    if row.get("memory_type"): m["ram_type"] = str(row["memory_type"]).strip()
    m["capacity_gb"] = to_int(row.get("size_gb"))
    m["ram_speed_mt"] = to_int(row.get("speed_mhz"))
    if row.get("cl_timing"): out["extras"]["cl_timing"] = str(row["cl_timing"]).strip()
    m["modules"] = to_int(row.get("modules"))
    return out

def norm_psu(row: Dict[str, Any]) -> dict:
    out = base_doc("psu")
    normalize_common(row, out)
    m = out["specs"]
    m["wattage_w"] = to_int(row.get("wattage"))
    if row.get("plus_rating"): m["efficiency"] = str(row["plus_rating"]).strip()
    if row.get("form_factor"): m["form_factor"] = str(row["form_factor"]).strip()
    if row.get("modular_type"): m["modular"] = str(row["modular_type"]).strip()
    return out

def norm_case(row: Dict[str, Any]) -> dict:
    out = base_doc("case")
    normalize_common(row, out)
    m = out["specs"]
    if row.get("tower_size"): m["tower_size"] = str(row["tower_size"]).strip()
    if row.get("form_factor_supported"): m["form_factor_supported"] = str(row["form_factor_supported"]).strip()
    if row.get("color"): out["extras"]["color"] = str(row["color"]).strip()
    m["cooler_clearance_mm"] = to_int(row.get("cpu_cooler_max_height_mm"))
    m["gpu_max_length_mm"] = to_int(row.get("vga_max_length_mm"))
    m["psu_max_length_mm"] = to_int(row.get("psu_max_length_mm"))
    return out

def norm_cooler(row: Dict[str, Any]) -> dict:
    out = base_doc("cooler")
    normalize_common(row, out)
    m = out["specs"]
    if row.get("cooling_method"): m["method"] = str(row["cooling_method"]).strip()  # air/liquid
    m["tdp_w"] = to_int(row.get("tdp_watt"))
    m["noise_db"] = to_int(row.get("max_noise_dba"))
    if row.get("intel_sockets"): m["intel_sockets"] = str(row["intel_sockets"]).strip()
    if row.get("amd_sockets"): m["amd_sockets"] = str(row["amd_sockets"]).strip()
    m["height_mm"] = to_int(row.get("height_mm"))
    m["radiator_size_mm"] = to_int(row.get("radiator_size_mm"))
    return out

def norm_ssd(row: Dict[str, Any]) -> dict:
    out = base_doc("ssd")
    normalize_common(row, out)
    m = out["specs"]
    if row.get("protocol"): m["protocol"] = str(row["protocol"]).strip()  # NVMe/SATA
    m["capacity_gb"] = to_int(row.get("capacity_gb"))
    m["read_mb_s"] = to_int(row.get("read_speed_mb"))
    m["write_mb_s"] = to_int(row.get("write_speed_mb"))
    if row.get("form_factor"): m["form_factor"] = str(row["form_factor"]).strip()
    return out

def norm_hdd(row: Dict[str, Any]) -> dict:
    out = base_doc("hdd")
    normalize_common(row, out)
    m = out["specs"]
    if row.get("model_name"): m["model"] = str(row["model_name"]).strip()
    m["capacity_gb"] = to_int(row.get("capacity_gb"))
    if row.get("form_factor"): m["form_factor"] = str(row["form_factor"]).strip()
    if row.get("interface"): m["interface"] = str(row["interface"]).strip()
    m["rpm"] = to_int(row.get("rpm"))
    m["max_speed_mb"] = to_int(row.get("max_speed_mb"))
    return out

NORMALIZERS = {
    "cpu": norm_cpu,
    "gpu": norm_gpu,
    "mb": norm_mb,
    "ram": norm_ram,
    "psu": norm_psu,
    "case": norm_case,
    "cooler": norm_cooler,
    "ssd": norm_ssd,
    "hdd": norm_hdd,
}

def read_csv_rows(path: Path) -> Iterable[Dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        # BOM 제거
        reader.fieldnames = [strip_bom(c) for c in reader.fieldnames]
        for row in reader:
            yield {strip_bom(k): v for k, v in row.items()}

def iter_csvs(root: Path) -> Iterable[Tuple[Path, str]]:
    for p in root.rglob("*.csv"):
        cat = detect_category_from_filename(p.name)
        if cat:
            yield p, cat

def convert_one(csv_path: Path, category: str, out_dir: Path) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{category}.jsonl"
    norm = NORMALIZERS[category]
    count = 0
    with out_path.open("w", encoding="utf-8") as w:
        for row in read_csv_rows(csv_path):
            doc = norm(row)
            # id: name 기반 간단 생성 (원본에 id 없으므로)
            doc["id"] = (doc.get("name","").lower().replace(" ","_") or f"{category}_{count}")
            w.write(json.dumps(doc, ensure_ascii=False) + "\n")
            count += 1
    print(f"[OK] {csv_path.name} -> {out_path} ({count} rows)")
    return count

def merge_catalog(silver_dir: Path, gold_dir: Path) -> int:
    gold_dir.mkdir(parents=True, exist_ok=True)
    out_path = gold_dir / "catalog.jsonl"
    n = 0
    with out_path.open("w", encoding="utf-8") as w:
        for f in sorted(silver_dir.glob("*.jsonl")):
            with f.open("r", encoding="utf-8") as r:
                for line in r:
                    w.write(line)
                    n += 1
    print(f"[OK] merged -> {out_path} ({n} rows)")
    return n

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", "-i", required=True, help="입력 ZIP 또는 디렉터리")
    ap.add_argument("--out-root", "-o", default="data", help="출력 루트 (기본: data)")
    ap.add_argument("--silver-subdir", default="silver", help="카테고리 JSONL 경로 (기본: silver)")
    ap.add_argument("--gold-subdir", default="gold", help="합본 경로 (기본: gold)")
    ap.add_argument("--merge-catalog", action="store_true", help="합본 catalog.jsonl 생성")
    args = ap.parse_args()

    in_path = Path(args.input)
    out_root = Path(args.out_root)
    silver_dir = out_root / args.silver_subdir
    gold_dir = out_root / args.gold_subdir

    cleanup: Optional[Path] = None
    try:
        if in_path.suffix.lower() == ".zip":
            tmp = Path(tempfile.mkdtemp(prefix="pre_csv_"))
            with zipfile.ZipFile(in_path, "r") as zf:
                zf.extractall(tmp)
            search_root = tmp
            cleanup = tmp
            print(f"[*] extracted: {tmp}")
        else:
            search_root = in_path

        total = 0
        found = False
        for csvp, cat in iter_csvs(search_root):
            found = True
            total += convert_one(csvp, cat, silver_dir)
        if not found:
            print("[WARN] '*_통합_전처리_완료.csv' 를 찾지 못했습니다.")
            sys.exit(2)

        if args.merge_catalog:
            merge_catalog(silver_dir, gold_dir)
        print(f"[*] done, rows={total}")
    finally:
        if cleanup and cleanup.exists():
            shutil.rmtree(cleanup, ignore_errors=True)

if __name__ == "__main__":
    main()