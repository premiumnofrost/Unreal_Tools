from typing import Optional, List
import unreal
from . import config, utils

def _find_skeleton_in_folder(folder_path: str) -> Optional[unreal.Skeleton]:
    try:
        assets = unreal.EditorAssetLibrary.list_assets(folder_path, recursive=True, include_folder=False)
        for ap in assets:
            try:
                if not unreal.EditorAssetLibrary.does_asset_exist(ap): continue
                obj = unreal.EditorAssetLibrary.load_asset(ap)
                if isinstance(obj, unreal.SkeletalMesh):
                    skel = obj.get_editor_property("skeleton")
                    if isinstance(skel, unreal.Skeleton):
                        return skel
            except Exception:
                pass
        for ap in assets:
            try:
                if not unreal.EditorAssetLibrary.does_asset_exist(ap): continue
                obj = unreal.EditorAssetLibrary.load_asset(ap)
                if isinstance(obj, unreal.Skeleton):
                    return obj
            except Exception:
                pass
    except Exception:
        pass
    return None

def _get_bp_generated_class(bp_path: str):
    s = str(bp_path).rstrip("/")
    pkg, obj = (s.rsplit(".", 1) if "." in s else (s, s.rsplit("/", 1)[-1]))
    if obj.endswith("_C"): obj = obj[:-2]
    obj_path = f"{pkg}.{obj}"
    try:
        bp = unreal.EditorAssetLibrary.load_asset(obj_path)
        cls = getattr(bp, "generated_class", None)
        if cls: return cls
    except Exception:
        pass
    try:
        return unreal.EditorAssetLibrary.load_blueprint_class(f"{pkg}.{obj}_C")
    except Exception:
        return None


def create_anim_bp_for_car(dest_path: str, car_name: str, folder_path: str) -> Optional[str]:
    asset_name = f"APB_{car_name}"
    obj_path = f"{dest_path}/{asset_name}"
    if unreal.EditorAssetLibrary.does_asset_exist(obj_path):
        utils.log(f"Есть AnimBP: {obj_path} — пропускаю")
        return obj_path
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    abp = None
    tpl_path = utils.to_object_path(config.ANIMBP_TEMPLATE_PATH) if config.ANIMBP_TEMPLATE_PATH else ""
    if tpl_path and unreal.EditorAssetLibrary.does_asset_exist(tpl_path):
        tpl = unreal.EditorAssetLibrary.load_asset(tpl_path)
        if isinstance(tpl, unreal.AnimBlueprint):
            try:
                abp = asset_tools.duplicate_asset(asset_name, dest_path, tpl)
                utils.log(f"AnimBP создан из шаблона: {tpl_path}")
            except Exception as e:
                utils.log(f"Duplicate AnimBP failed: {e}")
    if abp is None:
        skel = _find_skeleton_in_folder(folder_path)
        if skel is None:
            utils.log("Не найден Skeleton — не могу создать AnimBP")
            return None
        try:
            factory = unreal.AnimBlueprintFactory()
        except Exception:
            factory = None
        if factory is None:
            utils.log("AnimBlueprintFactory недоступна — пропускаю создание APB_*")
            return None
        try: factory.set_editor_property("target_skeleton", skel)
        except Exception: pass
        parent_cls = getattr(unreal, "VehicleAnimInstance", None) or unreal.AnimInstance
        try: factory.set_editor_property("parent_class", parent_cls)
        except Exception: pass
        abp = asset_tools.create_asset(asset_name, dest_path, unreal.AnimBlueprint, factory)
        utils.log("AnimBP создан фабрикой (без шаблона)")
    if not isinstance(abp, unreal.AnimBlueprint):
        utils.log("Не удалось получить AnimBlueprint после создания")
        return None
    skel2 = _find_skeleton_in_folder(folder_path)
    if skel2 is not None:
        try: abp.set_editor_property("target_skeleton", skel2)
        except Exception: pass
    unreal.EditorAssetLibrary.save_asset(obj_path)
    utils.log(f"Создан AnimBP: {obj_path}")
    return obj_path

def assign_animbp_to_skeletal_meshes(folder_path: str, abp_obj_path: str) -> int:
    abp_class = _get_bp_generated_class(abp_obj_path)
    if not abp_class:
        utils.log(f"Не удалось получить класс из AnimBP: {abp_obj_path}")
        return 0
    def _find_skeletal_meshes_in(path: str) -> List[unreal.SkeletalMesh]:
        assets = unreal.EditorAssetLibrary.list_assets(path, recursive=True, include_folder=False)
        result: List[unreal.SkeletalMesh] = []
        for ap in assets:
            try:
                if not unreal.EditorAssetLibrary.does_asset_exist(ap): continue
                asset = unreal.EditorAssetLibrary.load_asset(ap)
                if isinstance(asset, unreal.SkeletalMesh): result.append(asset)
            except Exception: pass
        return result
    meshes = _find_skeletal_meshes_in(folder_path)
    changed = 0
    for sk in meshes:
        ok = False
        for prop in ("post_process_anim_blueprint", "post_process_AnimBlueprint"):
            try:
                sk.set_editor_property(prop, abp_class)
                ok = True; break
            except Exception:
                pass
        if ok:
            try:
                sk.post_edit_change()
                obj_path = unreal.EditorAssetLibrary.get_path_name_for_loaded_asset(sk)
                unreal.EditorAssetLibrary.save_asset(obj_path)
                changed += 1
                utils.log(f"Назначил PostProcess AnimBP на {sk.get_name()}")
            except Exception: pass
        else:
            utils.log(f"Не удалось поставить AnimBP на {sk.get_name()} — свойство не найдено")
    return changed
