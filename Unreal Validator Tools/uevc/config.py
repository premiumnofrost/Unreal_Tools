"""Central config (paths, defaults, aliases). Edit to your project."""
# — Общие пути —
BASE_MASTER_PATH = "/Game/Atom/Materials/MM_Base"

# Персональные оверрайды мастеров по типам MI
PER_TYPE_MASTER_OVERRIDE = {
    "Headlights": "/Game/Atom/AtomCar/materials/M_BotLightMapped_2.M_BotLightMapped_2",
    "Glass": "/Game/Atom/AtomCar/Glasses/MM_Glass.MM_Glass",
}

# Пер‑типовые дефолты для MI
PER_TYPE_MI_DEFAULTS = {
    "Body": {
        "switches": {"BC_T or Color": False},             # Color вместо Texture
        "vectors": {"Base Color": (0.85, 0.85, 0.85, 1)},  # светло‑серый
    },
}

# Типы MI, которые создаём
MI_TYPES = ["Interior", "Wheels", "Headlights", "Body", "Exterior", "Glass"]

# Маппинг тип -> мастер (если BASE_MASTER_PATH/override не подходит)
DEFAULT_MASTER_MAP = {
    "Interior": "/Game/_MasterMaterials/M_Master_Interior",
    "Wheels": "/Game/_MasterMaterials/M_Master_Wheels",
    "Headlights": "/Game/_MasterMaterials/M_Master_Headlights",
    "Body": "/Game/_MasterMaterials/M_Master_Body",
    "Exterior": "/Game/_MasterMaterials/M_Master_Exterior",
    "Glass": "/Game/_MasterMaterials/M_Master_Glass",
}

# Алиасы слотов -> тип MI
MI_SLOT_ALIASES = {
    "Interior": ["interior", "cabin", "salon"],
    "Wheels": ["wheels", "wheel", "rim", "rims", "tire", "tires"],
    "Headlights": ["headlights", "headlight", "light", "lights", "lamp", "lamps", "headlamp", "headlamps"],
    "Body": ["body", "paint", "carpaint", "chassis", "carbody"],
    "Exterior": ["exterior", "outside", "ext"],
    "Glass": ["glass", "window", "windows", "windscreen", "windshield"],
}

# Texture routing
TEXTURE_KIND_ALIASES = {
    "BaseColor": ["bc", "d", "albedo", "basecolor", "color", "c"],
    "Normal": ["n", "normal", "normals"],
    "ORM": ["orm"],
    "Opacity": ["o", "opacity", "alpha", "mask"],
}
MI_TEXTURE_PARAMS = {
    "BaseColor": "T_Base Color",
    "Normal": "T_Normal",
    "ORM": "T_ORM",
    "Opacity": "T_Opacity",
}
MI_STATIC_SWITCH_HINTS = {"BaseColor": "BC_T or Color", "ORM": "ORM"}

# Шаблоны (необязательно)
BODY_SWITCH_TEMPLATE = "/Game/Atom/Cars/blueprints/Templates/MI_Body_ColorTemplate.MI_Body_ColorTemplate"
ANIMBP_TEMPLATE_PATH = "/Game/Atom/Cars/blueprints/Templates/ABP_VehicleTemplate.ABP_VehicleTemplate"

# Родительский BP для Vehicle
VEHICLE_BP_PARENT_PATH = "/Game/Atom/Cars/Blueprints/BP_AtomBaseVehicle.BP_AtomBaseVehicle"

# Хелперы для извлечения имени машины из пути
SUBFOLDER_HINTS = {
    "materials","material","mi","m","textures","texture","t",
    "meshes","mesh","skeletalmeshes","skeletal","staticmeshes",
    "blueprints","bp","anims","animation","animations",
    "physics","physicsassets","pa","maps","levels",
}
ASSET_PREFIXES = ("SK_", "SM_", "MI_", "M_", "T_")
