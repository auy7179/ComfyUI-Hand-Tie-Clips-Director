"""Independent NEXT launcher; no sampling or legacy node override."""
class DirectorNextStudio:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {}}

    RETURN_TYPES = ()
    FUNCTION = "noop"
    CATEGORY = "H3 Director NEXT"
    DESCRIPTION = "Open the independent Director NEXT development workspace. No render output yet."

    def noop(self):
        return ()


NODE_CLASS_MAPPINGS = {"DirectorNextStudio": DirectorNextStudio}
NODE_DISPLAY_NAME_MAPPINGS = {"DirectorNextStudio": "H3 Director Studio NEXT"}
WEB_DIRECTORY = "./web"

# Offline unittest imports do not have a ComfyUI server.
try:
    import folder_paths
    from server import PromptServer
except ImportError:
    pass
else:
    from pathlib import Path
    from .studio_api import register
    if PromptServer.instance is not None:
        register(PromptServer.instance.routes, Path(folder_paths.get_user_directory()) / "director_next" / "productions")
