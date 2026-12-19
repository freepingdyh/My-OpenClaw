"""Install a request-only input check into worker-comfyui 5.10.0."""
from pathlib import Path
import sys


def check_images(workflow, images):
    if not isinstance(workflow, dict) or not workflow:
        return "QWEN21: expected an API workflow"
    names = set()
    for item in images or []:
        if not isinstance(item, dict):
            return "QWEN21: invalid image entry"
        name = item.get("name")
        data = item.get("image")
        if (not isinstance(name, str) or not name.strip() or name in (".", "..")
                or any(ch in name for ch in "/\\\0\r\n")
                or not isinstance(data, str) or not data.split(",", 1)[-1].strip()):
            return "QWEN21: invalid filename or empty image"
        if name in names:
            return "QWEN21: duplicate image name"
        names.add(name)
    for node in workflow.values():
        if not isinstance(node, dict):
            return "QWEN21: invalid workflow node"
        if node.get("class_type") in ("LoadImage", "LoadImageMask"):
            inputs = node.get("inputs")
            name = inputs.get("image") if isinstance(inputs, dict) else None
            if not isinstance(name, str) or name not in names:
                return "QWEN21: missing current request image for LoadImage or mask"
    return None


def install(path):
    source = path.read_text()
    anchor = '    input_images = validated_data.get("images")\n'
    if source.count(anchor) != 1 or 'from qwen21_guard import' in source:
        raise RuntimeError("Unexpected handler source, check worker-comfyui version")
    patched = source.replace(anchor, anchor + """
    from qwen21_guard import check_images
    guard_error = check_images(workflow, input_images)
    if guard_error:
        return {"error": guard_error}
""")
    compile(patched, str(path), "exec")
    path.write_text(patched)


if __name__ == "__main__":
    install(Path(sys.argv[1]))
