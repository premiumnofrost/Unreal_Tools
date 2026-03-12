# Content/Python/uevc/vehicle_bp.py
from typing import Optional, List
import unreal
from . import config, utils
from .create_physics_asset import create_and_assign_physics_asset

def _safe_class_name(oc) -> str:
    try: return oc.get_name()
    except Exception: pass
    try: return oc.get_path_name()
    except Exception: pass
    return getattr(oc, "__name__", str(oc))

def _collect_super_classes(uclass) -> List:
    out, cur, seen = [], uclass, set()
    while cur and cur not in seen:
        seen.add(cur); out.append(cur)
        try: cur = cur.get_super_class()
        except Exception: break
    return out

def _first_smc_on_cdo(uclass) -> Optional[unreal.SkeletalMeshComponent]:
    """Вернёт первый SkeletalMeshComponent, реально присутствующий на CDO данного класса."""
    if not uclass: return None
    try:
        cdo = uclass.get_default_object()
    except Exception:
        try: cdo = unreal.get_default_object(uclass)  # type: ignore
        except Exception: cdo = None
    if not cdo: return None
    try:
        comps = list(cdo.get_components_by_class(unreal.SkeletalMeshComponent))
        return comps[0] if comps else None
    except Exception:
        return None

def _component_var_name_from_cdo(comp: unreal.ActorComponent) -> Optional[str]:
    """Пытаемся извлечь имя переменной компонента так, как его видит ICH."""
    if comp is None: return None
    # UE часто использует имя объекта как component_name для ключа ICH
    try:
        return comp.get_name()
    except Exception:
        return None

def _discover_native_smc_names(owner_cls) -> List[str]:
    """
    Ищем реальные имена SkeletalMeshComponent у CDO класса-предка.
    Плюс добиваемся брутфорсом популярных названий.
    """
    names = [
        "VehicleMesh","Mesh","SkeletalMesh","SkeletalMeshComponent",
        "CarMesh","Body","CharacterMesh0","Mesh0","VehicleMesh0",
    ] + [f"Mesh{i}" for i in range(1,4)] + [f"VehicleMesh{i}" for i in range(1,4)]

    found = []
    # 1) через CDO → перечислим ВСЕ SMC и возьмём их имена
    try:
        cdo = owner_cls.get_default_object()
    except Exception:
        try:
            cdo = unreal.get_default_object(owner_cls)  # type: ignore
        except Exception:
            cdo = None
    if cdo:
        try:
            comps = list(cdo.get_components_by_class(unreal.SkeletalMeshComponent))
            for comp in comps:
                nm = comp.get_name()
                if nm:
                    found.append(nm)
        except Exception:
            pass

    # 2) валидируем и кандидатов тоже (через find_object "<ClassPath>:<Name>")
    try:
        base = owner_cls.get_path_name()
    except Exception:
        base = None
    if base:
        for n in names:
            try:
                obj = unreal.find_object(None, f"{base}:{n}")
            except Exception:
                obj = None
            if isinstance(obj, unreal.SkeletalMeshComponent):
                found.append(n)

    # уникализируем, сохраняя порядок
    return list(dict.fromkeys(found))



# было: искали по пути класса → не находим наследуемый компонент
def _get_cdo_subobject_smc(gen_cls, names=("VehicleMesh", "Mesh")) -> Optional[unreal.SkeletalMeshComponent]:
    if not gen_cls:
        return None
    # ✱ ИСПРАВЛЕНО: берём путь CDO, а не класса
    try:
        cdo = gen_cls.get_default_object()
    except Exception:
        try:
            cdo = unreal.get_default_object(gen_cls)  # type: ignore
        except Exception:
            return None
    base = cdo.get_path_name()  # ← вот это важно
    for n in names:
        try:
            comp = unreal.find_object(None, f"{base}:{n}")
        except Exception:
            comp = None
        if isinstance(comp, unreal.SkeletalMeshComponent):
            return comp
    return None

# --- UClass из BP/ABP с нормализацией пути ---
def _get_bp_generated_class(bp_path: str):
    """Возвращает UClass из BP/AnimBP. Понимает:
       '/Game/.../Asset', '/Game/.../Asset.Asset', '/Game/.../Asset_C', '/Game/.../Asset.Asset_C'."""
    s = str(bp_path).rstrip("/")
    pkg, obj = (s.rsplit(".", 1) if "." in s else (s, s.rsplit("/", 1)[-1]))
    if obj.endswith("_C"):
        obj = obj[:-2]  # срезаем суффикс класса
    obj_path = f"{pkg}.{obj}"  # '/Game/.../Asset.Asset'
    try:
        bp = unreal.EditorAssetLibrary.load_asset(obj_path)
        cls = getattr(bp, "generated_class", None)
        if cls:
            return cls
    except Exception:
        pass
    # fallback: '/Game/.../Asset.Asset_C'
    try:
        return unreal.EditorAssetLibrary.load_blueprint_class(f"{pkg}.{obj}_C")
    except Exception:
        return None




def create_vehicle_bp_for_car(folder_path: str, car_name: str) -> Optional[str]:
    asset_name = f"BP_{car_name}"
    obj_path = f"{folder_path}/{asset_name}"
    if unreal.EditorAssetLibrary.does_asset_exist(obj_path):
        utils.log(f"Есть Vehicle BP: {obj_path} — пропускаю")
        # --- Всегда пробуем создать и назначить PhysicsAsset для SK_<car> ---
        sk_path = f"{folder_path}/SK_{car_name}"
        utils.log(f"[PHYS] Пробую создать/назначить PhysicsAsset для: {sk_path}")
        create_and_assign_physics_asset(sk_path)
        return obj_path

    parent_cls = _get_bp_generated_class(config.VEHICLE_BP_PARENT_PATH)
    if not parent_cls:
        utils.log(f"Не удалось получить класс родителя из {config.VEHICLE_BP_PARENT_PATH}")
        return None

    try:
        factory = unreal.BlueprintFactory()
    except Exception:
        factory = None
    if factory is None:
        utils.log("BlueprintFactory недоступна — пропускаю создание BP_*")
        return None

    try:
        factory.set_editor_property("parent_class", parent_cls)
    except Exception:
        pass

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    bp = asset_tools.create_asset(asset_name, folder_path, unreal.Blueprint, factory)
    if not isinstance(bp, unreal.Blueprint):
        utils.log("Не удалось создать Blueprint")
        return None

    unreal.EditorAssetLibrary.save_asset(obj_path)
    utils.log(f"Создан Vehicle BP: {obj_path}")

    # --- Создать и назначить PhysicsAsset для SK_<car> ---
    sk_path = f"{folder_path}/SK_{car_name}"
    create_and_assign_physics_asset(sk_path)

    return obj_path


def _find_skeletal_meshes_in(path: str) -> List[unreal.SkeletalMesh]:
    assets = unreal.EditorAssetLibrary.list_assets(path, recursive=True, include_folder=False)
    result: List[unreal.SkeletalMesh] = []
    for ap in assets:
        try:
            if not unreal.EditorAssetLibrary.does_asset_exist(ap):
                continue
            asset = unreal.EditorAssetLibrary.load_asset(ap)
            if isinstance(asset, unreal.SkeletalMesh):
                result.append(asset)
        except Exception:
            pass
    return result


def _pick_best_skeletal_mesh(meshes: List[unreal.SkeletalMesh], car_name: str) -> Optional[unreal.SkeletalMesh]:
    if not meshes:
        return None
    ncar = utils.norm(car_name)
    scored = []
    for m in meshes:
        name = m.get_name()
        score = 0
        if name.startswith("SK_"):
            score += 2
        if ncar and ncar in utils.norm(name):
            score += 5
        scored.append((score, m))
    scored.sort(key=lambda x: x[0], reverse=True)
    return scored[0][1]


def _override_inherited_mesh_with_ich(bp: unreal.Blueprint,
                                      parent_bp_class,
                                      comp_var_names: List[str],
                                      sk: unreal.SkeletalMesh,
                                      anim_class) -> bool:
    """Override унаследованного SkeletalMeshComponent через InheritableComponentHandler."""
    try:
        ich = bp.get_editor_property("inheritable_component_handler")
    except Exception:
        ich = None
    if not ich or not parent_bp_class:
        return False

    create_fn = None
    for cand in ("create_overridden_component_template", "create_overriden_component_template"):
        if hasattr(ich, cand):
            create_fn = getattr(ich, cand)
            break
    if create_fn is None:
        return False

    for var_name in comp_var_names:
        try:
            key = unreal.ComponentKey(owner_class=parent_bp_class, component_name=var_name)
            tmpl = create_fn(key)
            if not isinstance(tmpl, unreal.SkeletalMeshComponent):
                continue

            ok_mesh = False
            for pname in ("skeletal_mesh", "skeletal_mesh_asset"):
                try:
                    tmpl.set_editor_property(pname, sk)
                    ok_mesh = True
                    break
                except Exception:
                    pass

            try:
                tmpl.set_editor_property("animation_mode",
                                         unreal.AnimationMode.ANIMATION_MODE_USE_ANIMATION_BLUEPRINT)
            except Exception:
                pass

            if anim_class is not None:
                for pname in ("anim_class", "AnimClass", "anim_blueprint_class"):
                    try:
                        tmpl.set_editor_property(pname, anim_class)
                        break
                    except Exception:
                        pass

            return ok_mesh
        except Exception:
            pass
    return False


def setup_vehicle_bp_with_mesh_and_anim(folder_path: str, car_name: str, abp_obj_path: Optional[str]) -> bool:
    """Устанавливает SkeletalMesh (SK_<Car>) в INHERITED SkeletalMeshComponent через ICH в BP_<Car>. Пробует owner_class = C++ класс и generated_class."""
    bp_path = f"{folder_path}/BP_{car_name}"
    if not unreal.EditorAssetLibrary.does_asset_exist(bp_path):
        utils.log(f"BP не найден: {bp_path}")
        return False

    sk = _pick_best_skeletal_mesh(_find_skeletal_meshes_in(folder_path), car_name)
    if sk is None:
        utils.log("Не найден SkeletalMesh для установки в BP")
        return False
    anim_class = _get_bp_generated_class(abp_obj_path) if abp_obj_path else None

    bp = unreal.EditorAssetLibrary.load_asset(bp_path)
    if not isinstance(bp, unreal.Blueprint):
        utils.log("Объект BP_<Car> не является Blueprint")
        return False

    gen_cls = getattr(bp, "generated_class", None)
    if gen_cls is None:
        try:
            if hasattr(unreal.EditorAssetLibrary, 'compile_blueprint'):
                unreal.EditorAssetLibrary.compile_blueprint(bp)
                utils.log("Компиляция BP через EditorAssetLibrary.compile_blueprint(bp)")
            elif hasattr(bp, 'compile_blueprint'):
                bp.compile_blueprint()
                utils.log("Компиляция BP через bp.compile_blueprint()")
            else:
                utils.log(f"Нет метода компиляции BP. Методы BP: {dir(bp)}")
            gen_cls = getattr(bp, "generated_class", None)
            utils.log(f"Повторная попытка: generated_class после компиляции: {gen_cls}")
        except Exception as e:
            utils.log(f"Ошибка компиляции BP: {e}. Методы BP: {dir(bp)}")

    # Попробуем owner_class: сначала C++ класс, потом generated_class, потом оба
    cpp_owner_class = None
    try:
        cpp_owner_class = unreal.find_object(None, "/Script/Carla.CarlaWheeledVehicle")
        utils.log(f"cpp_owner_class: {cpp_owner_class}")
    except Exception as e:
        utils.log(f"Ошибка поиска cpp_owner_class: {e}")
    owner_classes = []
    if cpp_owner_class:
        owner_classes.append(cpp_owner_class)
    if gen_cls:
        owner_classes.append(gen_cls)

    comp_var_names = [
        "VehicleMesh", "Mesh", "SkeletalMesh", "SkeletalMeshComponent",
        "CarMesh", "Body", "CharacterMesh0", "Mesh0", "VehicleMesh0"
    ] + [f"Mesh{i}" for i in range(1,4)] + [f"VehicleMesh{i}" for i in range(1,4)]

    # Логируем все SMC на CDO
    if gen_cls:
        try:
            cdo = gen_cls.get_default_object()
            comps = list(cdo.get_components_by_class(unreal.SkeletalMeshComponent))
            comp_names = [c.get_name() for c in comps]
            utils.log(f"На CDO {gen_cls}: SkeletalMeshComponents: {comp_names}")
        except Exception as e:
            utils.log(f"Ошибка при получении SMC на CDO: {e}")

    # Пробуем override с owner_class из owner_classes
    try:
        ich = bp.get_editor_property("inheritable_component_handler")
    except Exception:
        ich = None
    if not ich or not owner_classes:
        utils.log("ICH или owner_classes не найдены")
        return False

    create_fn = None
    for cand in ("create_overridden_component_template", "create_overriden_component_template"):
        if hasattr(ich, cand):
            create_fn = getattr(ich, cand)
            break
    if create_fn is None:
        utils.log("ICH не поддерживает override функцию")
        return False

    for owner_class in owner_classes:
        utils.log(f"Пробуем owner_class для ICH: {owner_class}")
        for var_name in comp_var_names:
            try:
                utils.log(f"Пробуем override: owner_class={owner_class}, component_name={var_name}")
                key = unreal.ComponentKey(owner_class=owner_class, component_name=var_name)
                tmpl = create_fn(key)
                if not isinstance(tmpl, unreal.SkeletalMeshComponent):
                    utils.log(f"Override не дал SkeletalMeshComponent для {var_name}")
                    continue
                ok_mesh = False
                for pname in ("skeletal_mesh", "skeletal_mesh_asset"):
                    try:
                        tmpl.set_editor_property(pname, sk)
                        ok_mesh = True
                        utils.log(f"Установлен SkeletalMesh через {pname} для {var_name}")
                        break
                    except Exception as e:
                        utils.log(f"Ошибка set_editor_property({pname}): {e}")
                try:
                    tmpl.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_MODE_USE_ANIMATION_BLUEPRINT)
                except Exception:
                    pass
                if anim_class is not None:
                    for pname in ("anim_class", "AnimClass", "anim_blueprint_class"):
                        try:
                            tmpl.set_editor_property(pname, anim_class)
                            break
                        except Exception:
                            pass
                if ok_mesh:
                    try:
                        if hasattr(unreal.EditorAssetLibrary, 'compile_blueprint'):
                            unreal.EditorAssetLibrary.compile_blueprint(bp)
                        elif hasattr(bp, 'compile_blueprint'):
                            bp.compile_blueprint()
                    except Exception:
                        pass
                    try:
                        unreal.EditorAssetLibrary.save_asset(bp_path)
                    except Exception:
                        pass
                    try:
                        sk_name = sk.get_name()
                    except Exception:
                        sk_name = str(sk)
                    utils.log(f"BP_{car_name}: SK='{sk_name}', AnimClass={'OK' if anim_class else 'SKIP'} (override ICH, component={var_name}, owner_class={owner_class})")
                    return True
            except Exception as e:
                utils.log(f"Ошибка override для {var_name} с owner_class={owner_class}: {e}")
    utils.log(f"BP_{car_name}: ?? ??????? override INHERITED SkeletalMeshComponent ????? ICH (owner_classes: {owner_classes}, ?????????: {', '.join(comp_var_names)})")

    sk_comp = None
    if gen_cls:
        try:
            cdo = gen_cls.get_default_object()
        except Exception:
            try:
                cdo = unreal.get_default_object(gen_cls)
            except Exception:
                cdo = None
        if cdo is not None:
            for prop in ("VehicleMesh", "vehicle_mesh", "Mesh", "mesh"):
                try:
                    comp = cdo.get_editor_property(prop)
                    if isinstance(comp, unreal.SkeletalMeshComponent):
                        sk_comp = comp
                        break
                except Exception:
                    pass
    if sk_comp is None and gen_cls:
        sub = _get_cdo_subobject_smc(gen_cls, ("VehicleMesh", "Mesh"))
        if sub:
            sk_comp = sub
            utils.log("???? SkeletalMeshComponent ??? CDO subobject: 'VehicleMesh'")

    if sk_comp is None:
        try:
            scs = bp.get_editor_property("simple_construction_script")
            nodes = list(scs.get_all_nodes()) if scs else []
        except Exception:
            nodes = []
        best = None
        best_name = ""
        for node in nodes:
            try:
                tmpl = node.get_editor_property("component_template")
                if not isinstance(tmpl, unreal.SkeletalMeshComponent):
                    continue
                var = ""
                for attr in ("variable_name", "internal_variable_name", "component_variable_name", "node_name"):
                    if hasattr(node, attr):
                        var = str(getattr(node, attr))
                        break
                if (var or "").lower() in ("vehiclemesh", "mesh"):
                    best, best_name = tmpl, var
                    break
                if best is None:
                    best, best_name = tmpl, var
            except Exception:
                pass
        if best is not None:
            sk_comp = best
            utils.log(f"???? SkeletalMeshComponent ? SCS: '{best_name}'")

    if sk_comp is None:
        try:
            scs = bp.get_editor_property("simple_construction_script")
            if scs:
                smc_new = unreal.SkeletalMeshComponent(bp)
                node = scs.add_node(smc_new)
                try:
                    node.set_editor_property("variable_name", "VehicleMesh")
                except Exception:
                    pass
                try:
                    smc_new.set_editor_property("skeletal_mesh", sk)
                except Exception:
                    pass
                try:
                    smc_new.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_MODE_USE_ANIMATION_BLUEPRINT)
                except Exception:
                    pass
                if anim_class is not None:
                    for pname in ("anim_class", "AnimClass", "anim_blueprint_class"):
                        try:
                            smc_new.set_editor_property(pname, anim_class)
                            break
                        except Exception:
                            pass
                try:
                    unreal.KismetEditorUtilities.compile_blueprint(bp)
                except Exception:
                    pass
                try:
                    unreal.EditorAssetLibrary.save_asset(bp_path)
                except Exception:
                    pass
                utils.log(f"BP_{car_name}: ???????? ????? SkeletalMeshComponent ? SCS ? ????????? SK/AnimClass")
                return True
        except Exception as exc:
            utils.log(f"SCS add SkeletalMeshComponent failed: {exc}")

    if sk_comp is None:
        utils.log(f"BP_{car_name}: ?? ??????? ????? SkeletalMeshComponent ??? ?????????? SK")
        return False

    assigned_prop = None
    for pname in ("skeletal_mesh", "skeletal_mesh_asset"):
        try:
            sk_comp.set_editor_property(pname, sk)
            assigned_prop = pname
            break
        except Exception:
            pass
    if assigned_prop is None:
        utils.log(f"BP_{car_name}: ?? ??????? ????????? SkeletalMesh ????? 'skeletal_mesh'/'skeletal_mesh_asset'")
        return False

    try:
        sk_comp.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_MODE_USE_ANIMATION_BLUEPRINT)
    except Exception:
        pass
    if anim_class is not None:
        for pname in ("anim_class", "AnimClass", "anim_blueprint_class"):
            try:
                sk_comp.set_editor_property(pname, anim_class)
                break
            except Exception:
                pass

    try:
        unreal.KismetEditorUtilities.compile_blueprint(bp)
    except Exception:
        pass
    try:
        unreal.EditorAssetLibrary.save_asset(bp_path)
    except Exception:
        pass

    try:
        comp_name = sk_comp.get_name()
    except Exception:
        comp_name = type(sk_comp).__name__
    try:
        sk_name = sk.get_name()
    except Exception:
        sk_name = str(sk)
    utils.log(f"BP_{car_name}: SK='{sk_name}', AnimClass={'OK' if anim_class else 'SKIP'} (component={comp_name}, prop={assigned_prop})")
    return True
