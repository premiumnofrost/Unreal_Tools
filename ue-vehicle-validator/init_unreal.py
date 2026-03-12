# init_unreal.py
# Registers "Tools → Vehicle Validation" menu entries to run the validator.
import unreal
import importlib

MENU_OWNER = "LevelEditor.MainMenu"
SECTION = "VehicleValidation"
LABEL_SECTION = "Vehicle Validation"

def _get_selected_path_fallback(default="/Game/Atom/Cars"):
    try:
        cbs = unreal.get_editor_subsystem(unreal.ContentBrowserSubsystem)
        paths = cbs.get_selected_paths()
        if paths: return paths[0]
    except Exception:
        pass
    return default

def _validate_all(_unused=None):
    import ue_vehicle_validator as v
    importlib.reload(v)
    v.run_validate(root_path="/Game/Atom/Cars", recursive=True)

def _validate_selected(_unused=None):
    import ue_vehicle_validator as v
    importlib.reload(v)
    path = _get_selected_path_fallback()
    # If a model folder is selected, run non-recursive; otherwise run all
    recursive = False
    if path in ("/Game", "/"): 
        recursive = True
        path = "/Game/Atom/Cars"
    v.run_validate(root_path=path, recursive=not not False and recursive)  # keep flag type

def _register_menu():
    tm = unreal.ToolMenus.get()
    main = tm.find_menu(MENU_OWNER)
    if not main:
        unreal.log_error("Could not find LevelEditor.MainMenu")
        return
    # Create a new section under Tools
    tools = tm.find_menu("LevelEditor.MainMenu.Tools")
    if not tools:
        unreal.log_error("Could not find Tools menu")
        return
    sect = tools.add_section(SECTION, LABEL_SECTION)

    # Entry: Validate All Cars
    entry_all = unreal.ToolMenuEntry(
        name="VehicleValidation.ValidateAll",
        type=unreal.MultiBlockType.MENU_ENTRY,
        insert_position=unreal.ToolMenuInsert("", unreal.ToolMenuInsertType.FIRST)
    )
    entry_all.set_label("Validate All Cars (/Game/Atom/Cars)")
    entry_all.set_tool_tip("Runs the vehicle validator for all car folders")
    entry_all.set_icon("EditorStyle", "Icons.AutoReload")
    entry_all.set_string_command(unreal.ToolMenuStringCommandType.PYTHON, "", 'import init_unreal; init_unreal._validate_all()')
    tools.add_menu_entry(SECTION, entry_all)

    # Entry: Validate Selected Folder
    entry_sel = unreal.ToolMenuEntry(
        name="VehicleValidation.ValidateSelected",
        type=unreal.MultiBlockType.MENU_ENTRY,
        insert_position=unreal.ToolMenuInsert("", unreal.ToolMenuInsertType.DEFAULT)
    )
    entry_sel.set_label("Validate Selected Folder (Content Browser)")
    entry_sel.set_tool_tip("Runs the vehicle validator for the currently selected folder")
    entry_sel.set_icon("EditorStyle", "Icons.Check")
    entry_sel.set_string_command(unreal.ToolMenuStringCommandType.PYTHON, "", 'import init_unreal; init_unreal._validate_selected()')
    tools.add_menu_entry(SECTION, entry_sel)

    tm.refresh_all_widgets()
    unreal.log("Vehicle Validation menu registered under Tools.")

try:
    _register_menu()
except Exception as e:
    unreal.log_warning(f"Vehicle Validation menu setup warning: {e}")
