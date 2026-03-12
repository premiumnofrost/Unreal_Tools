from typing import Optional, Dict, List
import unreal
from . import config, utils

# --- helpers ---
def _slot_to_mi_key(slot_name: str) -> Optional[str]:
    n = utils.norm(slot_name)
    for key in config.MI_TYPES:
        if n == utils.norm(key):
            return key
    for key in config.MI_TYPES:
        aliases = [utils.norm(key)] + [utils.norm(a) for a in config.MI_SLOT_ALIASES.get(key, [])]
        if any(a and a in n for a in aliases):
            return key
    return None

def _load_parent_material(path: str):
    if not path:
        return None
    p = str(path)
    try:
        if unreal.EditorAssetLibrary.does_asset_exist(p):
            obj = unreal.EditorAssetLibrary.load_asset(p)
            if isinstance(obj, unreal.MaterialInterface):
                return obj
    except Exception:
        pass
    try:
        p2 = utils.to_object_path(p)
        if p2 and unreal.EditorAssetLibrary.does_asset_exist(p2):
            obj = unreal.EditorAssetLibrary.load_asset(p2)
            if isinstance(obj, unreal.MaterialInterface):
                return obj
    except Exception:
        pass
    return None

def _duplicate_body_from_template(dest_path: str, asset_name: str):
    try:
        tpl_path = config.BODY_SWITCH_TEMPLATE
        if not tpl_path:
            return None
        if not unreal.EditorAssetLibrary.does_asset_exist(tpl_path):
            utils.log(f"BODY_SWITCH_TEMPLATE не найден: {tpl_path}")
            return None
        tpl = unreal.EditorAssetLibrary.load_asset(tpl_path)
        if not isinstance(tpl, unreal.MaterialInstanceConstant):
            utils.log("BODY_SWITCH_TEMPLATE не является MIC")
            return None
        asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
        mi_obj = asset_tools.duplicate_asset(asset_name, dest_path, tpl)
        obj_path = f"{dest_path}/{asset_name}"
        unreal.EditorAssetLibrary.save_asset(obj_path)
        utils.log(f"Body из шаблона: создан {obj_path}")
        return mi_obj
    except Exception as e:
        utils.log(f"Duplicate Body from template failed: {e}")
        return None

def _apply_mi_defaults(mi_type: str, mi: unreal.MaterialInstanceConstant) -> None:
    try:
        MEL = unreal.MaterialEditingLibrary
    except Exception:
        return
    cfg = config.PER_TYPE_MI_DEFAULTS.get(mi_type, {})

    def _force_switch(name: str, value: bool):
        for cand in (name, name.replace(' ', '_')):
            try:
                MEL.set_material_instance_static_switch_parameter_value(mi, cand, not bool(value))
                MEL.set_material_instance_static_switch_parameter_value(mi, cand, bool(value))
            except Exception:
                pass

    def _set_vector(name: str, rgba):
        r,g,b,a = (list(rgba)+[1,1,1,1])[:4]
        for cand in (name, name.replace(' ', '_')):
            try:
                MEL.set_material_instance_vector_parameter_value(mi, cand, unreal.LinearColor(r,g,b,a))
                return
            except Exception:
                pass

    for s_name, s_val in cfg.get("switches", {}).items():
        _force_switch(s_name, bool(s_val))
    for v_name, v_val in cfg.get("vectors", {}).items():
        _set_vector(v_name, v_val)
    try:
        MEL.update_material_instance(mi)
    except Exception:
        pass

def _force_body_color_mode(mi: unreal.MaterialInstanceConstant) -> None:
    try:
        if hasattr(unreal.MaterialEditingLibrary, 'set_material_instance_static_switch_parameter_value'):
            MEL = unreal.MaterialEditingLibrary
            info = unreal.MaterialParameterInfo(name="BC_T or Color", association=unreal.MaterialParameterAssociation.GLOBAL_PARAMETER, index=-1)
            MEL.set_material_instance_static_switch_parameter_value(mi, info, True)
            MEL.set_material_instance_static_switch_parameter_value(mi, info, False)
            MEL.update_material_instance(mi); mi.post_edit_change()
            return
    except Exception:
        pass
    # Fallback: шаблон уже применили при создании Body

# --- main: create MI set ---
def create_car_material_instances(folder_path: Optional[str] = None, master_map: Optional[Dict[str, str]] = None, use_materials_subdir: bool = True) -> List[str]:
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    if folder_path is None:
        folder_path = utils.get_selected_folder_path()
    if not folder_path.startswith("/Game/"):
        raise RuntimeError(f"Ожидал путь внутри /Game/, получил: {folder_path}")
    car_name = utils.car_name_from_path(folder_path)
    dest_path = f"{folder_path}/Materials" if use_materials_subdir else folder_path
    if not unreal.EditorAssetLibrary.does_directory_exist(dest_path):
        unreal.EditorAssetLibrary.make_directory(dest_path)

    mm = (master_map or config.DEFAULT_MASTER_MAP) or {}

    base_parent_mat = _load_parent_material(utils.to_object_path(config.BASE_MASTER_PATH))
    if base_parent_mat:
        utils.log(f"MM_Base найден: {config.BASE_MASTER_PATH} — поставлю как parent для всех MI")
    else:
        utils.log(f"MM_Base не найден: {config.BASE_MASTER_PATH}. Буду использовать типовые мастера.")

    created_paths: List[str] = []
    for im_type in config.MI_TYPES:
        asset_name = f"MI_{im_type}_{car_name}"
        obj_path = f"{dest_path}/{asset_name}"
        if unreal.EditorAssetLibrary.does_asset_exist(obj_path):
            created_paths.append(obj_path); continue

        # Особый случай: Body — дублируем из шаблона (свитч уже OFF)
        if im_type == "Body":
            mi_dup = _duplicate_body_from_template(dest_path, asset_name)
            if mi_dup is not None:
                created_paths.append(obj_path); continue

        factory = unreal.MaterialInstanceConstantFactoryNew()
        parent_mat = None
        override_path = config.PER_TYPE_MASTER_OVERRIDE.get(im_type, "")
        if override_path:
            parent_mat = _load_parent_material(override_path)
        if parent_mat is None and base_parent_mat is not None:
            parent_mat = base_parent_mat
        if parent_mat is None:
            parent_mat = _load_parent_material(mm.get(im_type, ""))
        if parent_mat is not None:
            try: factory.set_editor_property("initial_parent", parent_mat)
            except Exception: pass

        mi_obj = asset_tools.create_asset(asset_name=asset_name, package_path=dest_path, asset_class=unreal.MaterialInstanceConstant, factory=factory)
        if parent_mat is not None and getattr(mi_obj, "parent", None) in (None,):
            try: mi_obj.set_editor_property("parent", parent_mat); mi_obj.post_edit_change()
            except Exception as e: utils.log(f"Не смог назначить parent для {asset_name}: {e}")
        unreal.EditorAssetLibrary.save_asset(obj_path)
        created_paths.append(obj_path)

    utils.log("MI готовы.")
    return created_paths

# --- assign by Slot Name ---
def _find_skeletal_meshes_in(path: str) -> List[unreal.SkeletalMesh]:
    assets = unreal.EditorAssetLibrary.list_assets(path, recursive=True, include_folder=False)
    result: List[unreal.SkeletalMesh] = []
    for ap in assets:
        try:
            if not str(ap).startswith("/Game/"): continue
            if not unreal.EditorAssetLibrary.does_asset_exist(ap): continue
            asset = unreal.EditorAssetLibrary.load_asset(ap)
            if isinstance(asset, unreal.SkeletalMesh):
                result.append(asset)
        except Exception:
            pass
    return result

def _set_sk_material(sk: unreal.SkeletalMesh, idx: int, mat: unreal.MaterialInterface) -> bool:
    try:
        if hasattr(sk, "set_material"):
            sk.set_material(idx, mat); return True
    except Exception:
        pass
    try:
        mats = list(sk.get_editor_property("materials"))
        if 0 <= idx < len(mats):
            fm = mats[idx]; fm.set_editor_property("material_interface", mat)
            mats[idx] = fm; sk.set_editor_property("materials", mats)
            sk.post_edit_change(); sk.mark_package_dirty(); return True
    except Exception:
        pass
    return False

def _build_mi_map(dest_path: str, car_name: str) -> Dict[str, unreal.MaterialInterface]:
    mi_map: Dict[str, unreal.MaterialInterface] = {}
    for key in config.MI_TYPES:
        p = f"{dest_path}/MI_{key}_{car_name}"
        if unreal.EditorAssetLibrary.does_asset_exist(p):
            mi = unreal.EditorAssetLibrary.load_asset(p)
            if isinstance(mi, unreal.MaterialInterface):
                mi_map[key] = mi
    return mi_map

def assign_materials_by_slot(folder_path: str, dest_path: str, car_name: str) -> Dict[str, int]:
    mi_map = _build_mi_map(dest_path, car_name)
    meshes = _find_skeletal_meshes_in(folder_path)
    stats: Dict[str, int] = {}
    for sk in meshes:
        changed = False; count = 0
        mats = list(sk.get_editor_property("materials"))
        for idx, sm in enumerate(mats):
            slot_name = str(getattr(sm, "material_slot_name", ""))
            key = _slot_to_mi_key(slot_name)
            if key and key in mi_map:
                if _set_sk_material(sk, idx, mi_map[key]):
                    changed = True; count += 1
                    utils.log(f"{sk.get_name()}[{idx}] slot '{slot_name}' -> MI_{key}_{car_name}")
        if changed:
            try:
                obj_path = unreal.EditorAssetLibrary.get_path_name_for_loaded_asset(sk)
                unreal.EditorAssetLibrary.save_asset(obj_path)
                stats[sk.get_name()] = count
            except Exception as e:
                utils.log(f"Не удалось сохранить {sk.get_name()}: {e}")
    return stats

# --- texture binding lives here (uses defaults) ---
def _find_textures_root(folder_path: str) -> str:
    for p in (f"{folder_path}/Textures", f"{folder_path}/textures", f"{folder_path}/Tex", f"{folder_path}/T"):
        try:
            if unreal.EditorAssetLibrary.does_directory_exist(p):
                return p
        except Exception:
            pass
    return folder_path

def _tex_kind_from_name(asset_name: str) -> Optional[str]:
    n = str(asset_name)
    leaf = n.rsplit('.', 1)[-1]
    tok = leaf.rsplit('_', 1)[-1].lower() if '_' in leaf else leaf.lower()
    for kind, aliases in config.TEXTURE_KIND_ALIASES.items():
        if tok == kind.lower() or tok in [a.lower() for a in aliases]:
            return kind
    return None

def _build_texture_map(textures_root: str) -> Dict[str, Dict[str, unreal.Texture]]:
    out: Dict[str, Dict[str, unreal.Texture]] = {}
    assets = unreal.EditorAssetLibrary.list_assets(textures_root, recursive=True, include_folder=False)
    for ap in assets:
        try:
            if not unreal.EditorAssetLibrary.does_asset_exist(ap): continue
            tex = unreal.EditorAssetLibrary.load_asset(ap)
            if not isinstance(tex, unreal.Texture): continue
            name = tex.get_name()
            # slot/mi key по имени текстуры
            # используем те же алиасы, что для слотов
            key = _slot_to_mi_key(name)
            kind = _tex_kind_from_name(name)
            if not key or not kind: continue
            out.setdefault(key, {})[kind] = tex
        except Exception:
            pass
    return out

def _assign_textures_to_mi(mi_type: str, mi: unreal.MaterialInstanceConstant, tex_by_kind: Dict[str, unreal.Texture]) -> int:
    assigned = 0
    try:
        MEL = unreal.MaterialEditingLibrary
    except Exception:
        MEL = None  # type: ignore
    for kind, param in config.MI_TEXTURE_PARAMS.items():
        tex = tex_by_kind.get(kind)
        if tex is None: continue
        try:
            if MEL:
                MEL.set_material_instance_texture_parameter_value(mi, param, tex)
                assigned += 1
        except Exception as e:
            utils.log(f"Не удалось проставить {param} на {mi.get_name()}: {e}")
    # статик‑свитчи: BaseColor/ORM
    if MEL and config.MI_STATIC_SWITCH_HINTS.get('BaseColor'):
        try:
            base_switch = config.MI_STATIC_SWITCH_HINTS['BaseColor']
            default_val = config.PER_TYPE_MI_DEFAULTS.get(mi_type, {}).get('switches', {}).get(base_switch)
            if default_val is not None:
                for cand in (base_switch, base_switch.replace(' ', '_')):
                    try:
                        MEL.set_material_instance_static_switch_parameter_value(mi, cand, not bool(default_val))
                        MEL.set_material_instance_static_switch_parameter_value(mi, cand, bool(default_val))
                    except Exception:
                        pass
            elif 'BaseColor' in tex_by_kind and mi_type != 'Body':
                for cand in (base_switch, base_switch.replace(' ', '_')):
                    try: MEL.set_material_instance_static_switch_parameter_value(mi, cand, True)
                    except Exception: pass
        except Exception:
            pass
    if MEL and config.MI_STATIC_SWITCH_HINTS.get('ORM') and 'ORM' in tex_by_kind:
        try: MEL.set_material_instance_static_switch_parameter_value(mi, config.MI_STATIC_SWITCH_HINTS['ORM'], True)
        except Exception: pass
    if MEL:
        try: MEL.update_material_instance(mi)
        except Exception: pass
    return assigned

def assign_textures_to_mis(folder_path: str, dest_path: str, car_name: str):
    tex_root = _find_textures_root(folder_path)
    tex_map = _build_texture_map(tex_root)
    stats: Dict[str, int] = {}
    for key in config.MI_TYPES:
        mi_path = f"{dest_path}/MI_{key}_{car_name}"
        if not unreal.EditorAssetLibrary.does_asset_exist(mi_path): continue
        mi = unreal.EditorAssetLibrary.load_asset(mi_path)
        if not isinstance(mi, unreal.MaterialInstanceConstant): continue
        if key == 'Body':
            # Body шаблон уже применён при создании, просто продолжаем
            pass
        count = _assign_textures_to_mi(key, mi, tex_map.get(key, {}))
        _apply_mi_defaults(key, mi)
        if key == 'Body':
            _force_body_color_mode(mi)
        unreal.EditorAssetLibrary.save_asset(mi_path)
        stats[key] = count
        utils.log(f"MI_{key}_{car_name}: назначено текстур {count}")
    return stats
