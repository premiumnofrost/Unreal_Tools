from typing import Optional
from . import utils, config
from .materials import create_car_material_instances, assign_materials_by_slot, assign_textures_to_mis
from .animbp import create_anim_bp_for_car, assign_animbp_to_skeletal_meshes
from .vehicle_bp import create_vehicle_bp_for_car, setup_vehicle_bp_with_mesh_and_anim

def run(folder_path: Optional[str] = None, *, use_materials_subdir: bool = True, anim_in_materials_folder: bool = False):
    if folder_path is None:
        try:
            folder_path = utils.get_selected_folder_path()
        except Exception:
            folder_path = utils.guess_folder_from_open_editors() or "/Game"
    car_name = utils.car_name_from_path(folder_path)
    dest_path = f"{folder_path}/Materials" if use_materials_subdir else folder_path

    utils.log(f"Старт пайплайна: folder={folder_path}, car={car_name}")

    mis = create_car_material_instances(folder_path, config.DEFAULT_MASTER_MAP, use_materials_subdir)
    assign_textures_to_mis(folder_path, dest_path, car_name)
    assign_materials_by_slot(folder_path, dest_path, car_name)

    anim_dest = dest_path if anim_in_materials_folder else folder_path
    abp_path = create_anim_bp_for_car(anim_dest, car_name, folder_path)
    if abp_path:
        assign_animbp_to_skeletal_meshes(folder_path, abp_path)

    create_vehicle_bp_for_car(folder_path, car_name)
    setup_vehicle_bp_with_mesh_and_anim(folder_path, car_name, abp_path)

    utils.log("Готово.")
    return {"folder": folder_path, "car": car_name, "dest": dest_path, "mis": mis, "abp": abp_path}
