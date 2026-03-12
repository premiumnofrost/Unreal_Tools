"""Package bootstrap & hot‑reload for UE vehicle creator toolkit."""
from importlib import reload
from . import config, utils, materials, textures, animbp, vehicle_bp, pipeline  # noqa: F401

def reload_all():
    for m in (config, utils, materials, textures, animbp, vehicle_bp, pipeline):
        reload(m)

def run():
    """Dev‑friendly run: reload all modules and dispatch to pipeline.run()."""
    reload_all()
    return pipeline.run()
