import os
import unreal


def create_and_assign_physics_asset(skeletal_mesh_path, template_uasset=None):
    """Ensure physics asset and wheel blueprints exist for the given SkeletalMesh and assign them."""
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    sk = unreal.EditorAssetLibrary.load_asset(skeletal_mesh_path)
    if not sk:
        raise RuntimeError(f"No SkeletalMesh at {skeletal_mesh_path}")

    skeleton = sk.get_editor_property("skeleton")
    if not skeleton:
        raise RuntimeError(f"SkeletalMesh '{skeletal_mesh_path}' has no Skeleton")

    car_name = sk.get_name().replace("SK_", "")
    sk_pkg = sk.get_path_name().split(".", 1)[0]
    out_dir = sk_pkg.rsplit("/", 1)[0]
    wheels_dir = f"{out_dir}/BP_wheels"

    # Make sure helper folder exists for wheel blueprints
    if not unreal.EditorAssetLibrary.does_directory_exist(wheels_dir):
        unreal.EditorAssetLibrary.make_directory(wheels_dir)
        try:
            unreal.EditorAssetLibrary.set_folder_color(wheels_dir, unreal.LinearColor(0.0, 0.3, 1.0, 1.0))
        except Exception:
            pass

    def to_game_obj(path: str) -> str:
        normalized = path.replace("\\", "/")
        if normalized.startswith("/Game/"):
            return normalized[:-7] if normalized.endswith(".uasset") else normalized
        marker = normalized.lower().find("/content/")
        if marker < 0:
            raise RuntimeError("Path must reside inside a Content directory: " + path)
        return "/Game/" + os.path.splitext(normalized[marker + 9:])[0]

    def save(obj):
        try:
            unreal.EditorAssetLibrary.checkout_asset(obj.get_path_name())
        except Exception:
            pass
        try:
            obj.modify()
        except Exception:
            pass
        try:
            obj.post_edit_change()
        except Exception:
            pass
        if not unreal.EditorAssetLibrary.save_loaded_asset(obj):
            raise RuntimeError("Failed to save asset " + obj.get_path_name())

    def load_blueprint_class(obj_path: str):
        obj_path = obj_path.rstrip("/")
        pkg, obj = (obj_path.rsplit(".", 1) if "." in obj_path else (obj_path, obj_path.rsplit("/", 1)[-1]))
        try:
            return unreal.EditorAssetLibrary.load_blueprint_class(f"{pkg}.{obj}_C")
        except Exception:
            pass
        try:
            bp_asset = unreal.EditorAssetLibrary.load_asset(obj_path)
            return getattr(bp_asset, "generated_class", None)
        except Exception:
            return None

    def _get_editor_prop(obj, names):
        for name in names:
            try:
                return obj.get_editor_property(name)
            except Exception:
                try:
                    return getattr(obj, name)
                except Exception:
                    continue
        return None

    def assign_wheels_to_vehicle(vehicle_bp_path: str, class_by_bone: dict):
        if not class_by_bone:
            unreal.log_warning(f"[WHEEL] Wheel class map empty for {vehicle_bp_path}")
            return

        bp_asset = unreal.EditorAssetLibrary.load_asset(vehicle_bp_path)
        if not isinstance(bp_asset, unreal.Blueprint):
            unreal.log_warning(f"[WHEEL] Vehicle BP not found or not a Blueprint: {vehicle_bp_path}")
            return

        gen_cls = getattr(bp_asset, "generated_class", None)
        if not gen_cls:
            gen_cls = load_blueprint_class(vehicle_bp_path)
        if not gen_cls:
            unreal.log_warning(f"[WHEEL] Unable to resolve generated class for {vehicle_bp_path}")
            return

        try:
            cdo = gen_cls.get_default_object()
        except Exception:
            try:
                cdo = unreal.get_default_object(gen_cls)
            except Exception:
                cdo = None
        if not cdo:
            unreal.log_warning(f"[WHEEL] Unable to get CDO for {vehicle_bp_path}")
            return

        movement = None
        # direct property access (BP component variables are usually lower-case)
        movement = _get_editor_prop(cdo, ["vehicle_movement_component", "vehicle_movement", "VehicleMovementComponent", "VehicleMovement"])
        if movement is None:
            for comp_cls_name in ("WheeledVehicleMovementComponent4W", "WheeledVehicleMovementComponent"):
                comp_cls = getattr(unreal, comp_cls_name, None)
                if comp_cls is None:
                    continue
                try:
                    comps = list(cdo.get_components_by_class(comp_cls))
                except Exception:
                    comps = []
                if comps:
                    movement = comps[0]
                    break
        if movement is None:
            unreal.log_warning(f"[WHEEL] Vehicle movement component not found on {vehicle_bp_path}")
            return

        wheel_setups = _get_editor_prop(movement, ["wheel_setups", "WheelSetups"])
        if not wheel_setups:
            unreal.log_warning(f"[WHEEL] wheel_setups array is empty on {vehicle_bp_path}")
            return

        wheel_setups = list(wheel_setups)
        bp_asset.modify()
        movement.modify()
        unreal.log(f"[WHEEL] Initial wheel setups count: {len(wheel_setups)}")

        updated = False
        for idx, setup in enumerate(wheel_setups):
            try:
                bone = setup.get_editor_property("bone_name")
            except Exception:
                bone = getattr(setup, "bone_name", None)
            bone_str = str(bone) if bone is not None else None
            if not bone_str:
                continue

            target_class = class_by_bone.get(bone_str)
            if not target_class:
                continue

            try:
                setup.set_editor_property("wheel_class", target_class)
                wheel_setups[idx] = setup
                updated = True
                class_name = target_class.get_name() if hasattr(target_class, "get_name") else str(target_class)
                unreal.log(f"[WHEEL] {vehicle_bp_path}: {bone_str} -> {class_name}")
            except Exception as exc:
                unreal.log_warning(f"[WHEEL] Failed to set wheel_class for {bone_str}: {exc}")

        if not updated:
            unreal.log_warning(f"[WHEEL] No wheel setups updated for {vehicle_bp_path}")
            return

        try:
            movement.set_editor_property("wheel_setups", wheel_setups)
        except Exception:
            try:
                setattr(movement, "wheel_setups", wheel_setups)
            except Exception:
                unreal.log_warning(f"[WHEEL] Failed to push wheel_setups back to component on {vehicle_bp_path}")
                return

        try:
            movement.post_edit_change()
        except Exception:
            pass
        try:
            cdo.post_edit_change()
        except Exception:
            pass
        try:
            unreal.KismetEditorUtilities.compile_blueprint(bp_asset)
        except Exception:
            pass
        try:
            save(bp_asset)
        except Exception:
            pass
        try:
            unreal.EditorAssetLibrary.save_asset(vehicle_bp_path)
        except Exception:
            pass

    if template_uasset is None:
        template_uasset = r"C:/Work/atomcarla/Unreal/CarlaUE4/Content/Atom/Cars/Blueprints/Templates/Template_PhysicsAsset.uasset"

    # Ensure wheel blueprints exist (Front/Rear) in the BP_wheels folder
    wheel_parent_path = "/Script/PhysXVehicles.VehicleWheel"
    wheel_parent_class = None
    try:
        wheel_parent_class = unreal.EditorAssetLibrary.load_blueprint_class("/Game/Atom/Cars/Blueprints/BP_VehicleWheel.BP_VehicleWheel_C")
    except Exception:
        wheel_parent_class = None
    if not wheel_parent_class:
        try:
            wheel_parent_class = unreal.find_object(None, wheel_parent_path)
        except Exception:
            wheel_parent_class = None
    if not wheel_parent_class:
        try:
            wheel_parent_class = unreal.find_class("VehicleWheel")
        except Exception:
            wheel_parent_class = None

    wheel_template_src = to_game_obj(r"C:/Work/atomcarla/Unreal/CarlaUE4/Content/Atom/Cars/Blueprints/Templates/BP_Wheel_Template.uasset")
    front_bp_path = f"{wheels_dir}/BP_Wheel_{car_name}_Front"
    rear_bp_path = f"{wheels_dir}/BP_Wheel_{car_name}_Rear"

    for bp_path in (front_bp_path, rear_bp_path):
        bp_name = bp_path.rsplit("/", 1)[-1]
        if unreal.EditorAssetLibrary.does_asset_exist(bp_path):
            continue
        created_bp = None
        if wheel_template_src and unreal.EditorAssetLibrary.does_asset_exist(wheel_template_src):
            try:
                if unreal.EditorAssetLibrary.duplicate_asset(wheel_template_src, bp_path):
                    created_bp = unreal.EditorAssetLibrary.load_asset(bp_path)
                    unreal.log(f"[WHEEL] Duplicated wheel blueprint from template: {bp_path}")
            except Exception as exc:
                unreal.log_warning(f"[WHEEL] Duplicate from template failed ({bp_path}): {exc}")
        if created_bp is None:
            if not wheel_parent_class:
                unreal.log_warning(f"[WHEEL] Unable to resolve VehicleWheel parent, skip {bp_name}")
                continue
            factory = unreal.BlueprintFactory()
            try:
                factory.set_editor_property("parent_class", wheel_parent_class)
            except Exception:
                pass
            created_bp = asset_tools.create_asset(bp_name, wheels_dir, unreal.Blueprint, factory)
            if not isinstance(created_bp, unreal.Blueprint):
                unreal.log_warning(f"[WHEEL] Failed to create blueprint {bp_path}")
                created_bp = None
        if isinstance(created_bp, unreal.Blueprint):
            try:
                unreal.KismetEditorUtilities.compile_blueprint(created_bp)
            except Exception:
                pass
            try:
                unreal.EditorAssetLibrary.save_loaded_asset(created_bp)
            except Exception:
                try:
                    unreal.EditorAssetLibrary.save_asset(bp_path)
                except Exception:
                    pass
        else:
            unreal.log_warning(f"[WHEEL] Wheel blueprint was not created: {bp_path}")

    front_class = load_blueprint_class(front_bp_path)
    rear_class = load_blueprint_class(rear_bp_path)
    class_map = {}
    if front_class:
        class_map["Wheel_Front_Left"] = front_class
        class_map["Wheel_Front_Right"] = front_class
        class_map["wheel_front_left"] = front_class
        class_map["wheel_front_right"] = front_class
    if rear_class:
        class_map["Wheel_Rear_Left"] = rear_class
        class_map["Wheel_Rear_Right"] = rear_class
        class_map["wheel_rear_left"] = rear_class
        class_map["wheel_rear_right"] = rear_class

    vehicle_bp_path = f"{out_dir}/BP_{car_name}"
    unreal.log(f"[WHEEL] Prepared wheel class map for {vehicle_bp_path}: {sorted(class_map.keys())}") if class_map else unreal.log_warning(f"[WHEEL] Wheel class map empty for {vehicle_bp_path}")
    assign_wheels_to_vehicle(vehicle_bp_path, class_map)

    pa_name = f"{sk.get_name()}_Physics"
    want_pa = f"{out_dir}/{pa_name}"
    pa = None

    if unreal.EditorAssetLibrary.does_asset_exist(want_pa):
        pa = unreal.EditorAssetLibrary.load_asset(want_pa)
    else:
        tpl_obj = to_game_obj(template_uasset)
        if not unreal.EditorAssetLibrary.does_asset_exist(tpl_obj):
            raise RuntimeError("Template not found: " + tpl_obj)
        if not unreal.EditorAssetLibrary.does_directory_exist(out_dir):
            unreal.EditorAssetLibrary.make_directory(out_dir)
        if unreal.EditorAssetLibrary.duplicate_asset(tpl_obj, want_pa):
            pa = unreal.EditorAssetLibrary.load_asset(want_pa)
        else:
            upkg, uname = asset_tools.create_unique_asset_name(want_pa, "")
            dst = f"{upkg.rsplit('/', 1)[0]}/{uname}"
            if not unreal.EditorAssetLibrary.duplicate_asset(tpl_obj, dst):
                raise RuntimeError("DuplicateAsset failed: " + dst)
            pa = unreal.EditorAssetLibrary.load_asset(dst)

    if not pa:
        raise RuntimeError("PhysicsAsset not created/loaded")

    try:
        unreal.get_editor_subsystem(unreal.AssetEditorSubsystem).close_all_editors_for_asset(pa)
    except Exception:
        pass

    # Assign physics asset to the mesh
    try:
        sk.set_editor_property("physics_asset", pa)
        save(sk)
        unreal.log(f"[OK] {sk.get_name()}.physics_asset = {pa.get_name()}")
    except Exception as exc:
        unreal.log_warning(f"[WARN] Setting physics_asset failed: {exc}")

    # Update preview SkeletalMesh references in the physics asset
    sop = unreal.SoftObjectPath(sk.get_path_name())
    for prop in ("PreviewSkeletalMesh", "PreviewMesh", "preview_skeletal_mesh", "preview_mesh"):
        try:
            if pa.has_editor_property(prop):
                pa.set_editor_property(prop, unreal.SoftObjectPath(""))
        except Exception:
            pass
    for prop in ("PreviewSkeletalMesh", "PreviewMesh", "preview_skeletal_mesh", "preview_mesh"):
        try:
            if pa.has_editor_property(prop):
                pa.set_editor_property(prop, sop)
                unreal.log(f"[PA] {prop} = {sop.asset_path_name}")
                break
        except Exception:
            pass

    # Synchronize skeleton reference
    for prop in ("skeleton", "Skeleton"):
        try:
            if pa.has_editor_property(prop):
                pa.set_editor_property(prop, skeleton)
                break
        except Exception:
            pass

    save(pa)

    # Reopen editor to refresh PhAT view and report result
    current_preview = None
    for prop in ("PreviewSkeletalMesh", "PreviewMesh", "preview_skeletal_mesh", "preview_mesh"):
        try:
            val = pa.get_editor_property(prop)
            if hasattr(val, "asset_path_name"):
                current_preview = val.asset_path_name
                break
        except Exception:
            pass

    try:
        unreal.get_editor_subsystem(unreal.AssetEditorSubsystem).open_editor_for_assets([pa])
    except Exception:
        pass

    unreal.SystemLibrary.collect_garbage()
    unreal.log(f"[DONE] PA={pa.get_path_name()} | PreviewNow={current_preview or '<?>'} | TargetName={pa.get_name()}")
    return pa.get_path_name()
