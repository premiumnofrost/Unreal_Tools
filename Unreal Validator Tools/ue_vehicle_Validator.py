# ue_vehicle_validator.py (UE4/UE5 compatible, with HTML report, auto-open)
# Validates all vehicle model folders under /Game/Atom/Cars (or a single path)
# Checks: required subfolders, key assets naming, LODs, PhysicsAsset collision shapes,
# basic M/MI/T naming (BC/ORM/N/E/O). Writes HTML/JSON.

import re, os, datetime, json
import unreal

ROOT_PATH = "/Game/Atom/Cars"
RECURSIVE_ALL_MODELS = True
MIN_LODS = 3
OPEN_REPORT_ON_FINISH = True
LOG_ONLY_HTML = True
# Exclude non-vehicle folders here (case-insensitive names)
EXCLUDED_MODEL_FOLDERS = {"blueprints"}

# Required subfolders (BP_Wheels/Materials/Textures)
REQUIRED_SUBFOLDERS = ["BP_Wheels", "Materials", "Textures"]

REQUIRED_WHEEL_BONES = []  # disabled
# Lights check is temporarily disabled per request
CHECK_LIGHT_SOCKETS = False
REQUIRED_LIGHT_SOCKETS = []

RX_SK   = re.compile(r"^SK_[A-Za-z0-9_]+$")
RX_ABP  = re.compile(r"^ABP_[A-Za-z0-9_]+$")
RX_BP   = re.compile(r"^BP_[A-Za-z0-9_]+$")
RX_T    = re.compile(r"^T_[A-Za-z0-9_]+_(BC|ORM|N|E|O)$")
RX_M    = re.compile(r"^M_[A-Za-z0-9_]+$")
RX_MI   = re.compile(r"^MI_[A-Za-z0-9_]+$")
MI_CLASSES = {"MaterialInstanceConstant", "MaterialInstance"}  # UE4 vs UE5

AR = unreal.AssetRegistryHelpers.get_asset_registry()
EAL = unreal.EditorAssetLibrary

def _s(x):
    try: return x if isinstance(x, str) else x.to_string()
    except Exception: return str(x)


def _sanitize_token(token: str, fallback: str = "Asset") -> str:
    if not token:
        token = fallback
    token = re.sub(r'^[^A-Za-z0-9_]+', '', token)
    token = re.sub(r'[^A-Za-z0-9_]+', '_', token)
    token = token.strip('_')
    return token or fallback

def _ensure_unique_name(package_path: str, base_name: str) -> str:
    candidate = base_name
    idx = 1
    while unreal.EditorAssetLibrary.does_asset_exist(f"{package_path}/{candidate}"):
        candidate = f"{base_name}_{idx}"
        idx += 1
    return candidate

def _rename_asset(asset_data, new_name: str):
    try:
        old_path = _s(asset_data.package_name)
        package_path = _s(asset_data.package_path)
        new_name = _ensure_unique_name(package_path, new_name)
        new_path = f"{package_path}/{new_name}"
        if unreal.EditorAssetLibrary.rename_asset(old_path, new_path):
            return new_name, None
        return None, "rename_asset returned False"
    except Exception as exc:
        return None, str(exc)

def _get_sub_paths(path, recursive=False):
    try:
        return AR.get_sub_paths(path, recursive=recursive)  # UE5
    except TypeError:
        return AR.get_sub_paths(path, recursive)            # UE4 positional
    except Exception:
        return []

def _get_assets_by_path(path, recursive=True):
    try:
        return AR.get_assets_by_path(path, recursive=recursive)  # UE5
    except TypeError:
        return AR.get_assets_by_path(path, recursive)            # UE4 positional
    except Exception:
        return []

def ensure_dir(p): os.makedirs(p, exist_ok=True)

def report_dir():
    proj = unreal.SystemLibrary.get_project_directory()
    out = os.path.join(proj, "Saved", "VehicleValidation")
    ensure_dir(out); return out

def _load(ad):
    if not ad: return None
    try: return EAL.load_asset(ad.object_path_string)
    except Exception: return None

def _log(msg):
    if not LOG_ONLY_HTML:
        unreal.log("[VehicleValidator] " + msg)

def _write_html(rows, path):
    def color(sev):
        return {"ERROR":"#ffebe9","WARN":"#fff4ce","INFO":"#e7f3ff"}.get(sev,"#e8f5e9")
    html = ["<html><head><meta charset='utf-8'><title>Vehicle Validation</title>",
            "<style>body{font-family:Segoe UI, Arial, sans-serif} table{border-collapse:collapse;width:100%}",
            "th,td{border:1px solid #ddd;padding:6px;font-size:13px} th{background:#f0f0f5;text-align:left}",
            ".sev{font-weight:600}</style></head><body>",
            "<h2>Vehicle Validation Report</h2>",
            "<table><tr><th>Category</th><th>Model</th><th>Severity</th><th>Message</th></tr>"]
    for c,m,s,msg in rows:
        html.append(f"<tr style='background:{color(s)}'><td>{c}</td><td>{m}</td><td class='sev'>{s}</td><td>{msg}</td></tr>")
    html.append("</table></body></html>")
    with open(path, "w", encoding="utf-8") as f: f.write("".join(html))

def _bp_base_from_name(bp_name: str) -> str:
    # BP_<Model>_<Suffix> -> <Model>  (supports underscores in model)
    parts = bp_name.split("_")
    if len(parts) >= 3 and parts[0] == "BP":
        return "_".join(parts[1:-1])
    if len(parts) >= 2 and parts[0] == "BP":
        return parts[1]
    return None

def _expected_sk_name(resolved_model: str) -> str:
    return f"SK_{resolved_model}"

def validate_model_folder(model_path, results):
    model = model_path.rstrip("/").split("/")[-1]
    if model.lower() in EXCLUDED_MODEL_FOLDERS:
        results.append(("SKIP", model, "INFO", "Folder excluded by config"))
        return
    _log(f"Validating: {model}")

    # Required subfolders (BP_Wheels/Materials/Textures)
    for sub in REQUIRED_SUBFOLDERS:
        p = f"{model_path}/{sub}"
        if not _get_assets_by_path(p, True) and not _get_sub_paths(p, True):
            results.append(("FOLDER", model, "ERROR", f"Missing required subfolder: {sub}"))

    # Collect assets once, derive model name from BP if present
    assets = list(_get_assets_by_path(model_path, True))
    names_set = {_s(a.asset_name) for a in assets}
    bp_bases = []
    for _a in assets:
        _n=_s(_a.asset_name); _c=_s(_a.asset_class)
        if _c in ("Blueprint","BlueprintGeneratedClass") and RX_BP.match(_n):
            _base = _bp_base_from_name(_n)
            if _base: bp_bases.append(_base)
    resolved_model = model
    for _base in bp_bases:
        if f"SK_{_base}" in names_set:
            resolved_model = _base
            break
    expected_sk = _expected_sk_name(resolved_model)

    # Case-insensitive name set + candidates for shared Skeleton/PhysicsAsset across variants (e.g., _taxi)
    names_lower = {n.lower() for n in names_set}
    sk_variants = [n[3:] for n in names_set if n.startswith("SK_")]
    candidate_skel = {f"{resolved_model}_Skeleton".lower()}
    candidate_skel.update({f"{b}_Skeleton".lower() for b in bp_bases})
    candidate_skel.update({f"{x}_Skeleton".lower() for x in sk_variants})
    candidate_pa = {f"{resolved_model}_PhysicsAsset".lower()}
    candidate_pa.update({f"{b}_PhysicsAsset".lower() for b in bp_bases})
    candidate_pa.update({f"{x}_PhysicsAsset".lower() for x in sk_variants})

    sk=abp=bp=skel=pa=None
    for a in assets:
        name=_s(a.asset_name); cls=_s(a.asset_class)
        # Key assets
        if cls=="SkeletalMesh" and name==expected_sk and not sk: sk=a
        elif cls=="AnimBlueprint" and RX_ABP.match(name) and not abp: abp=a
        elif cls in ("Blueprint","BlueprintGeneratedClass") and RX_BP.match(name) and not bp: bp=a
        elif cls=="Skeleton" and name.lower() in candidate_skel and not skel: skel=a
        elif cls=="PhysicsAsset" and name.lower() in candidate_pa and not pa: pa=a

        # Naming rules with prefix sanity checks
        if cls=="Material":
            if name.startswith("T_") or name.startswith("MI_") or not RX_M.match(name):
                core = name
                for pref in ("MI_", "T_", "M_"):
                    if core.startswith(pref):
                        core = core[len(pref):]
                        break
                core = _sanitize_token(core, resolved_model)
                new_name = f"M_{core}"
                renamed, err = _rename_asset(a, new_name)
                if renamed:
                    results.append(("RENAMED", model, "INFO", f"Material '{name}' -> '{renamed}'"))
                    name = renamed
                else:
                    results.append(("NAMING", model, "WARN", f"Material '{name}' rename failed ({err}); expected M_*"))

        if cls in MI_CLASSES:  # Material Instance
            if name.startswith("T_") or not RX_MI.match(name):
                core = name
                for pref in ("MI_", "M_", "T_"):
                    if core.startswith(pref):
                        core = core[len(pref):]
                        break
                core = _sanitize_token(core, resolved_model)
                new_name = f"MI_{core}"
                renamed, err = _rename_asset(a, new_name)
                if renamed:
                    results.append(("RENAMED", model, "INFO", f"Material Instance '{name}' -> '{renamed}'"))
                    name = renamed
                else:
                    results.append(("NAMING", model, "WARN", f"Material Instance '{name}' rename failed ({err}); expected MI_*"))

        if cls=="Texture2D":
            if name.startswith("MI_") or name.startswith("M_") or not RX_T.match(name):
                upper = name.upper()
                suffix = None
                for tag in ("BC", "ORM", "N", "E", "O"):
                    if upper.endswith(f"_{tag}"):
                        suffix = tag
                        core = name[:-(len(tag)+1)]
                        break
                if suffix is None:
                    suffix = "BC"
                    core = name
                for pref in ("T_", "MI_", "M_"):
                    if core.startswith(pref):
                        core = core[len(pref):]
                        break
                core = _sanitize_token(core, resolved_model)
                new_name = f"T_{core}_{suffix}"
                renamed, err = _rename_asset(a, new_name)
                if renamed:
                    results.append(("RENAMED", model, "INFO", f"Texture '{name}' -> '{renamed}'"))
                else:
                    results.append(("NAMING", model, "WARN", f"Texture '{name}' rename failed ({err}); expected T_* with suffix"))

    # Missing key assets
    if not sk:   results.append(("ASSET", model, "ERROR", f"Missing SkeletalMesh (expected: SK_{resolved_model})"))
    if not abp:  results.append(("ASSET", model, "WARN",  "Missing AnimBlueprint ABP_<Model>"))
    if not bp:   results.append(("ASSET", model, "WARN",  "Missing Blueprint BP_<Model>"))
    have_skel = skel is not None
    if not have_skel and sk:
        try:
            sk_obj = _load(sk)
            if sk_obj and sk_obj.get_editor_property("skeleton"):
                have_skel = True
        except Exception:
            pass
    if not have_skel:
        results.append(("ASSET", model, "ERROR", f"Missing Skeleton {resolved_model}_Skeleton"))
    have_pa = pa is not None
    if not have_pa and sk:
        try:
            sk_obj = _load(sk)
            if sk_obj and sk_obj.get_editor_property("physics_asset"):
                have_pa = True
        except Exception:
            pass
    if not have_pa:
        results.append(("ASSET", model, "ERROR", f"Missing PhysicsAsset {resolved_model}_PhysicsAsset"))

    # LODs
    if sk:
        try:
            lods = unreal.EditorSkeletalMeshLibrary.get_lod_count(_load(sk))
            if lods < MIN_LODS:
                results.append(("LODS", model, "WARN", f"LODs={lods} (<{MIN_LODS})"))
        except Exception:
            results.append(("LODS", model, "INFO", "Can't read LOD count"))

    # PhysicsAsset — detect collision shapes (box/sphere/capsule/convex) and report totals
    def _count_pa_shapes(pa_obj):
        try:
            if not pa_obj:
                return None
            # 1) Try get body setups array (UE5/UE4)
            setups = None
            for prop in ("SkeletalBodySetups", "skeletal_body_setups"):
                try:
                    setups = pa_obj.get_editor_property(prop)
                    if setups is not None:
                        break
                except Exception:
                    pass
            # 2) Fallback: body index map (we'll know bodies count even if we can't read shapes)
            body_map = None
            for prop in ("BodySetupIndexMap", "body_setup_index_map"):
                try:
                    body_map = pa_obj.get_editor_property(prop)
                    if body_map is not None:
                        break
                except Exception:
                    pass

            def _len_any(x):
                try:
                    return len(x)
                except Exception:
                    try:
                        return int(x.num())
                    except Exception:
                        return 0

            if setups is None and body_map is not None:
                return {
                    "total_bodies": _len_any(body_map),
                    "box": None, "sphere": None, "capsule": None, "convex": None,
                    "empty_bodies": None, "total_shapes": None,
                }

            if setups is None:
                return None

            total_bodies = _len_any(setups)
            box = sphere = capsule = convex = 0
            empty_bodies = 0
            # Iterate setups and count AggGeom primitives
            for bs in setups:
                ag = None
                for ap in ("AggGeom", "agg_geom"):
                    try:
                        ag = bs.get_editor_property(ap)
                        if ag is not None:
                            break
                    except Exception:
                        pass
                if not ag:
                    empty_bodies += 1
                    continue

                def _vec_len(obj, attrA, attrB):
                    # supports UE4/UE5 naming (e.g., box_elems vs BoxElems)
                    for attr in (attrA, attrB):
                        try:
                            v = getattr(obj, attr)
                            n = _len_any(v)
                            if n:
                                return n
                        except Exception:
                            pass
                    return 0

                box     += _vec_len(ag, "box_elems",    "BoxElems")
                sphere  += _vec_len(ag, "sphere_elems", "SphereElems")
                capsule += _vec_len(ag, "sphyl_elems",  "SphylElems")
                convex  += _vec_len(ag, "convex_elems", "ConvexElems")
            return {
                "total_bodies": total_bodies,
                "box": box, "sphere": sphere, "capsule": capsule, "convex": convex,
                "empty_bodies": empty_bodies,
                "total_shapes": (box or 0) + (sphere or 0) + (capsule or 0) + (convex or 0),
            }
        except Exception:
            return None

    # PhysicsAsset (robust): try explicit PA in folder, then SK->physics_asset
    pa_obj = _load(pa) if pa else None
    sk_pa_obj = None
    if sk:
        try:
            sk_pa_obj = _load(sk).get_editor_property("physics_asset")
        except Exception:
            sk_pa_obj = None

    stats = _count_pa_shapes(pa_obj) or _count_pa_shapes(sk_pa_obj)
    if stats is None:
        # Extra context so it's clear whether PA is assigned and which one
        pa_name = None
        try:
            if pa_obj:
                pa_name = pa_obj.get_name()
        except Exception:
            pass
        if not pa_name and sk_pa_obj:
            try:
                pa_name = sk_pa_obj.get_name()
            except Exception:
                pass
        assigned = bool(sk_pa_obj)
        name_part = f"'{pa_name}' " if pa_name else ""
        results.append(("PHYS", model, "INFO", f"PhysicsAsset {name_part}present but not readable; collision UNKNOWN (assigned_to_SK={assigned})"))
    else:
        tb = stats.get("total_bodies")
        ts = stats.get("total_shapes")
        if tb == 0:
            results.append(("PHYS", model, "ERROR", "PhysicsAsset has 0 bodies"))
        elif ts == 0:
            results.append(("PHYS", model, "ERROR", "PhysicsAsset has 0 collision shapes"))
        elif ts is None:
            # Shapes unknown but we know bodies via index map
            results.append(("PHYS", model, "INFO", f"PhysicsAsset bodies≈{tb}; shapes: UNKNOWN (index map only)"))
        else:
            msg = f"Collision shapes — box:{stats['box']}, sphere:{stats['sphere']}, capsule:{stats['capsule']}, convex:{stats['convex']}; bodies:{tb}, empty:{stats['empty_bodies']}"
            results.append(("PHYS", model, "INFO", msg))

    # Bone/socket checks are disabled per config

def run_validate(root_path=None, recursive=None):
    global ROOT_PATH, RECURSIVE_ALL_MODELS
    if root_path: ROOT_PATH = root_path
    if recursive is not None: RECURSIVE_ALL_MODELS = recursive

    results = []
    models = []
    if RECURSIVE_ALL_MODELS:
        for sub in _get_sub_paths(ROOT_PATH, False):
            last = sub.rstrip("/").split("/")[-1].lower()
            if last in EXCLUDED_MODEL_FOLDERS:
                continue
            if _get_assets_by_path(sub, True):
                models.append(sub)
    else:
        models = [ROOT_PATH]

    if not models:
        _log(f"No models found under {ROOT_PATH}")
        return None

    for m in models:
        validate_model_folder(m, results)

    out_dir = report_dir()
    now = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")    
    json_path = os.path.join(out_dir, f"vehicle_validation_{now}.json")
    html_path = os.path.join(out_dir, f"vehicle_validation_{now}.html")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump([{ "category":c, "model":m, "severity":s, "message":msg } for c,m,s,msg in results], f, ensure_ascii=False, indent=2)
    _write_html(results, html_path)

    # Auto-open HTML report
    if OPEN_REPORT_ON_FINISH:
        try:
            unreal.SystemLibrary.launch_file_in_default_external_application(html_path)
        except Exception as e:
            _log(f"Couldn't auto-open report: {e}")

    errors = sum(1 for r in results if r[2] == "ERROR")
    warns  = sum(1 for r in results if r[2] == "WARN")
    info   = sum(1 for r in results if r[2] == "INFO")

    if LOG_ONLY_HTML:
        # print only HTML path to Output Log
        unreal.log(html_path)
    else:
        _log(f"Validation: {errors} errors, {warns} warnings, {info} info. Reports: {html_path}")
    return {"errors":errors,"warnings":warns,"info":info,"json":json_path,"html":html_path}


# Для запуска из кнопки/Blutility:
def run_and_open_report():
    result = run_validate()
    if result and "html" in result:
        html_path = result["html"]
        unreal.log(f"[VehicleValidator] HTML report: {html_path}")
        try:
            unreal.SystemLibrary.launch_file_in_default_external_application(html_path)
        except Exception as e:
            _log(f"Couldn't auto-open report: {e}")
            # Попробуем выделить файл в проводнике
            try:
                import subprocess, os
                folder = os.path.dirname(html_path)
                if os.name == 'nt':
                    subprocess.Popen(f'explorer /select,"{html_path}"')
            except Exception as e2:
                _log(f"Couldn't open file location: {e2}")
            # Если не удалось выделить файл — просто открыть папку
            try:
                if os.name == 'nt':
                    subprocess.Popen(f'explorer "{folder}"')
            except Exception as e3:
                _log(f"Couldn't open folder: {e3}")

if __name__ == "__main__":
    run_and_open_report()