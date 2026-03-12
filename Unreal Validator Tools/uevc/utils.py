import unreal
from typing import Optional
from . import config

def log(msg: str):
    unreal.log(f"[uevc] {msg}")

def to_object_path(p: str) -> str:
    s = str(p).rstrip("/")
    if not s:
        return s
    leaf = s.rsplit("/", 1)[-1]
    return s if "." in leaf else f"{s}.{leaf}"

def norm(s: str) -> str:
    return "".join(ch for ch in str(s).lower() if ch.isalnum())

def get_selected_folder_path() -> str:
    # 1) Выделенные папки
    try:
        paths = unreal.EditorUtilityLibrary.get_selected_content_browser_paths()  # type: ignore[attr-defined]
        if paths:
            return str(paths[0])
    except Exception:
        pass
    # 2) Папка выделенного ассета
    try:
        data = list(unreal.EditorUtilityLibrary.get_selected_asset_data())
        if data:
            return str(data[0].package_path)
    except Exception:
        pass
    # 3) Текущая открытая папка
    try:
        cur = unreal.EditorUtilityLibrary.get_current_content_browser_path()  # type: ignore[attr-defined]
        if cur:
            return str(cur)
    except Exception:
        pass
    try:
        cbs = unreal.get_editor_subsystem(unreal.ContentBrowserSubsystem)
        if cbs:
            cur = cbs.get_current_path()
            if cur:
                return str(cur)
    except Exception:
        pass
    # 4) Попытка взять путь из открытого редактора SK
    g = guess_folder_from_open_editors()
    if g:
        return g
    raise RuntimeError("Открой/выдели папку в Content Browser (или открой SK в редакторе).")

def car_name_from_path(folder_path: str) -> str:
    path = str(folder_path).rstrip("/")
    parts = [p for p in path.split("/") if p]
    for i in range(len(parts)-1, -1, -1):
        seg = parts[i]
        seg_lower = seg.lower()
        if seg_lower in config.SUBFOLDER_HINTS or seg.startswith(config.ASSET_PREFIXES):
            continue
        if seg == "Game":
            break
        return seg
    return parts[-1] if parts else "Unknown"

def guess_folder_from_open_editors() -> Optional[str]:
    try:
        aes = unreal.get_editor_subsystem(unreal.AssetEditorSubsystem)
        edited = list(aes.get_all_edited_assets()) if aes else []
        for obj in edited:
            if isinstance(obj, unreal.SkeletalMesh):
                obj_path = unreal.EditorAssetLibrary.get_path_name_for_loaded_asset(obj)
                return obj_path.rsplit("/", 1)[0]
    except Exception:
        pass
    return None
