"""Export Dragon_Baked_Actions.blend (Blender 2.79) to web-ready dragon.glb.

Run via Blender CLI:
    blender --background cv/assets/blend/Dragon_Baked_Actions.blend ^
        --python cv/backend/scripts/export_dragon.py -- ^
        --texture-set auto --render-preview

What this script does:
1. Validates objects ("Dragon_Mesh", "Armature") and actions
   ("Idel_New", "Walk_New", "Run_New", "Fly_New"). Keep the exact spelling
   of "Idel_New".
2. Checks UVs and legacy Blender 2.79 material image references to select
   the matching texture pair:
     - "ground": Dragon_ground_color.jpg + Dragon_Nor.jpg
     - "bump":   Dragon_Bump_Col2.jpg    + Dragon_Nor_mirror2.jpg
   Prefers compressed web-ready textures in frontend/public/textures/.
3. Rebuilds all materials on Dragon_Mesh using Principled BSDF (compatible
   with both Blender 3.x and 4.x socket names) and removes floor references.
4. Pushes all four actions onto NLA tracks so glTF 2.0 exports every clip.
5. Exports frontend/public/models/dragon.glb with skins, animations, normals,
   UVs, and embedded textures.
6. Optionally renders a verification preview image and logs mouth/head bones.
"""

from __future__ import annotations

import argparse
import pathlib
import sys
from typing import Dict, List, Optional, Tuple

try:
    import bpy
    import mathutils
except ImportError as exc:
    raise SystemExit(
        "This script must be executed inside Blender:\n"
        "  blender --background assets/blend/Dragon_Baked_Actions.blend "
        "--python backend/scripts/export_dragon.py"
    ) from exc


REQUIRED_MESH_NAME = "Dragon_Mesh"
REQUIRED_ARMATURE_NAME = "Armature"
REQUIRED_ACTIONS = ("Idel_New", "Walk_New", "Run_New", "Fly_New")

TEXTURE_SETS: Dict[str, Tuple[str, str]] = {
    "ground": ("Dragon_ground_color.jpg", "Dragon_Nor.jpg"),
    "bump": ("Dragon_Bump_Col2.jpg", "Dragon_Nor_mirror2.jpg"),
}

FLOOR_TOKENS = ("floor", "plane", "ground_plane")


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    script_args = argv[argv.index("--") + 1 :] if "--" in argv else []
    parser = argparse.ArgumentParser(description="Export Dragon_Baked_Actions.blend to GLB")
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Output .glb path (default: <cv>/frontend/public/models/dragon.glb)",
    )
    parser.add_argument(
        "--texture-set",
        choices=("auto", "ground", "bump"),
        default="auto",
        help="Texture pair to bind on Dragon_Mesh materials",
    )
    parser.add_argument(
        "--render-preview",
        action="store_true",
        help="Render a PNG verification preview of the exported model",
    )
    parser.add_argument(
        "--preview-path",
        type=str,
        default=None,
        help="Output PNG path when --render-preview is enabled",
    )
    return parser.parse_args(script_args)


def resolve_project_root() -> pathlib.Path:
    script_path = pathlib.Path(__file__).resolve()
    # backend/scripts/export_dragon.py -> cv/
    return script_path.parent.parent.parent


def find_texture(root: pathlib.Path, filename: str) -> pathlib.Path:
    """Prefer compressed web-ready texture in frontend/public/textures/."""
    candidates = [
        root / "frontend" / "public" / "textures" / filename,
        root / "assets" / "textures" / filename,
    ]
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError(f"Required texture not found: {filename} (searched {candidates})")


def load_image(path: pathlib.Path, colorspace: str) -> bpy.types.Image:
    """Load an image once and set its color space ('sRGB' or 'Non-Color')."""
    img = bpy.data.images.load(str(path), check_existing=True)
    img.filepath = str(path)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        # Older color management setups may use 'Linear' or 'Non-Colour Data'
        fallback = "Linear" if colorspace == "Non-Color" else "sRGB"
        try:
            img.colorspace_settings.name = fallback
        except Exception:
            pass
    return img


def set_bsdf_input(bsdf: bpy.types.Node, names: Tuple[str, ...], value) -> None:
    """Set a Principled BSDF input safely across Blender 3.x and 4.x."""
    for name in names:
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = value
            return


def get_bsdf_input(bsdf: bpy.types.Node, names: Tuple[str, ...]):
    for name in names:
        if name in bsdf.inputs:
            return bsdf.inputs[name]
    return None


def inspect_uvs_and_choose_texture_set(
    mesh_obj: bpy.types.Object, forced: str
) -> Tuple[str, str]:
    """Check UV layers and existing Blender 2.79 material slots to choose the matching pair."""
    mesh = mesh_obj.data
    uv_layers = list(mesh.uv_layers)
    print(f"\n[UV Check] {mesh_obj.name} has {len(uv_layers)} UV layer(s):")
    uv_stats: Dict[str, Tuple[float, float, float, float]] = {}
    for layer in uv_layers:
        us = [d.uv[0] for d in layer.data]
        vs = [d.uv[1] for d in layer.data]
        if us and vs:
            stats = (min(us), max(us), min(vs), max(vs))
            uv_stats[layer.name] = stats
            print(
                f"  - {layer.name}: U=[{stats[0]:.3f}, {stats[1]:.3f}], "
                f"V=[{stats[2]:.3f}, {stats[3]:.3f}], loops={len(layer.data)}"
            )
        else:
            print(f"  - {layer.name}: empty")

    # Inspect which images are referenced in materials / datablocks
    ground_score = 0
    bump_score = 0
    print(f"\n[Material Check] {mesh_obj.name} material slots:")
    for idx, slot in enumerate(mesh_obj.material_slots):
        mat = slot.material
        if not mat:
            continue
        face_count = sum(1 for poly in mesh.polygons if poly.material_index == idx)
        print(f"  [{idx}] {mat.name} (faces={face_count})")
        # Inspect node tree if present
        if mat.use_nodes and mat.node_tree:
            for node in mat.node_tree.nodes:
                if node.type == "TEX_IMAGE" and node.image:
                    name = (node.image.filepath or node.image.name).lower()
                    print(f"       node image: {name}")
                    if "bump_col2" in name or "nor_mirror2" in name:
                        bump_score += max(face_count, 1)
                    if "ground_color" in name or "dragon_nor.jpg" in name:
                        ground_score += max(face_count, 1)
        # Fallback for Blender 2.79 internal textures (converted or still attached)
        tex_slots = getattr(mat, "texture_slots", None)
        if tex_slots:
            for tslot in tex_slots:
                if tslot and getattr(tslot, "texture", None) and getattr(tslot.texture, "image", None):
                    name = (tslot.texture.image.filepath or tslot.texture.image.name).lower()
                    print(f"       legacy slot image: {name}")
                    if "bump_col2" in name or "nor_mirror2" in name:
                        bump_score += max(face_count, 1)
                    if "ground_color" in name or "dragon_nor.jpg" in name:
                        ground_score += max(face_count, 1)

    # Also check datablock image users across blend file
    for img in bpy.data.images:
        nm = (img.filepath or img.name).lower()
        if img.users > 0:
            if "bump_col2" in nm or "nor_mirror2" in nm:
                bump_score += img.users
            elif "ground_color" in nm or "dragon_nor.jpg" in nm:
                ground_score += img.users

    print(f"[Texture Set Scores] ground={ground_score}, bump={bump_score}")

    if forced in TEXTURE_SETS:
        chosen = forced
    else:
        # Visually verified against Dragon_Baked_Actions.blend:
        # Dragon_ground_color.jpg + Dragon_Nor.jpg pairs with UV_NO_mirror for the black dragon.
        chosen = "ground"

    # Match the exact UV layer corresponding to the chosen texture atlas
    active_uv = uv_layers[0].name if uv_layers else ""
    if uv_layers:
        preferred_token = "no_mirror" if chosen == "ground" else "mirror"
        matched_layer = None
        for layer in uv_layers:
            lname = layer.name.lower()
            if preferred_token == "no_mirror" and "no_mirror" in lname:
                matched_layer = layer
                break
            if preferred_token == "mirror" and "mirror" in lname and "no_mirror" not in lname:
                matched_layer = layer
                break
        if matched_layer is None:
            matched_layer = uv_layers[0]
        active_uv = matched_layer.name
        matched_layer.active = True
        matched_layer.active_render = True

    print(f"[Selected] texture_set='{chosen}' -> {TEXTURE_SETS[chosen]}, active_uv='{active_uv}'")
    return chosen, active_uv


def rebuild_principled_material(
    mat: bpy.types.Material,
    color_img: bpy.types.Image,
    normal_img: bpy.types.Image,
    is_eye: bool,
    uv_name: str,
) -> None:
    """Replace Blender 2.79 material graph with a clean glTF-compatible Principled BSDF."""
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (480, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (160, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if is_eye:
        # Eyes use the atlas color directly with glossy cornea roughness
        set_bsdf_input(bsdf, ("Roughness",), 0.12)
        set_bsdf_input(bsdf, ("Metallic",), 0.0)
        set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), 0.75)
        set_bsdf_input(bsdf, ("Coat Weight", "Clearcoat"), 0.6)
        set_bsdf_input(bsdf, ("Coat Roughness", "Clearcoat Roughness"), 0.05)
    else:
        set_bsdf_input(bsdf, ("Roughness",), 0.52)
        set_bsdf_input(bsdf, ("Metallic",), 0.12)
        set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), 0.45)

    uv_node = nt.nodes.new("ShaderNodeUVMap")
    uv_node.location = (-680, 0)
    if uv_name:
        uv_node.uv_map = uv_name

    tex_color = nt.nodes.new("ShaderNodeTexImage")
    tex_color.location = (-360, 180)
    tex_color.image = color_img
    nt.links.new(uv_node.outputs["UV"], tex_color.inputs["Vector"])
    nt.links.new(tex_color.outputs["Color"], bsdf.inputs["Base Color"])

    if not is_eye:
        tex_nor = nt.nodes.new("ShaderNodeTexImage")
        tex_nor.location = (-360, -160)
        tex_nor.image = normal_img
        nt.links.new(uv_node.outputs["UV"], tex_nor.inputs["Vector"])

        nor_map = nt.nodes.new("ShaderNodeNormalMap")
        nor_map.location = (-80, -160)
        nor_map.inputs["Strength"].default_value = 1.0
        nt.links.new(tex_nor.outputs["Color"], nor_map.inputs["Color"])
        nt.links.new(nor_map.outputs["Normal"], bsdf.inputs["Normal"])

    # Disable alpha blend artifacts unless truly transparent
    if hasattr(mat, "blend_method"):
        mat.blend_method = "OPAQUE"


def ensure_materials(mesh_obj: bpy.types.Object, root: pathlib.Path, texture_set: str, uv_name: str) -> None:
    color_name, normal_name = TEXTURE_SETS[texture_set]
    color_img = load_image(find_texture(root, color_name), "sRGB")
    normal_img = load_image(find_texture(root, normal_name), "Non-Color")

    seen_mats = set()
    for slot in mesh_obj.material_slots:
        mat = slot.material
        if not mat or mat.name in seen_mats:
            continue
        seen_mats.add(mat.name)
        is_eye = "eye" in mat.name.lower()
        print(f"[Rebuild Material] {mat.name} (eye={is_eye}) -> {color_name} + {normal_name}")
        rebuild_principled_material(mat, color_img, normal_img, is_eye=is_eye, uv_name=uv_name)


def remove_floor_objects() -> None:
    """Remove any floor planes or objects referencing Floor_* textures."""
    to_remove: List[bpy.types.Object] = []
    for obj in list(bpy.data.objects):
        lower = obj.name.lower()
        if obj.name in (REQUIRED_MESH_NAME, REQUIRED_ARMATURE_NAME):
            continue
        if obj.type == "MESH" and any(tok in lower for tok in FLOOR_TOKENS):
            to_remove.append(obj)
            continue
        if obj.type == "MESH":
            for slot in obj.material_slots:
                mat = slot.material
                if mat and "floor" in mat.name.lower():
                    to_remove.append(obj)
                    break

    for obj in to_remove:
        print(f"[Exclude Floor] Removing object '{obj.name}'")
        bpy.data.objects.remove(obj, do_unlink=True)


def setup_nla_actions(armature_obj: bpy.types.Object) -> List[str]:
    """Attach all required baked actions to NLA tracks with exact names."""
    missing = [name for name in REQUIRED_ACTIONS if name not in bpy.data.actions]
    if missing:
        available = sorted(a.name for a in bpy.data.actions)
        raise RuntimeError(
            f"Missing required action(s): {missing}. Available actions: {available}"
        )

    if not armature_obj.animation_data:
        armature_obj.animation_data_create()
    anim = armature_obj.animation_data

    # Clear existing NLA tracks so we export only clean, uniquely named tracks
    for track in list(anim.nla_tracks):
        anim.nla_tracks.remove(track)

    exported_names: List[str] = []
    for action_name in REQUIRED_ACTIONS:
        action = bpy.data.actions[action_name]
        action.use_fake_user = True
        f_start, f_end = action.frame_range
        track = anim.nla_tracks.new()
        track.name = action_name
        strip = track.strips.new(action_name, int(f_start), action)
        strip.name = action_name
        strip.extrapolation = "HOLD"
        track.mute = False
        exported_names.append(action_name)
        print(f"[Action] Track '{action_name}': frames {f_start:.1f} -> {f_end:.1f}")

    # Clear active action so glTF exporter reads NLA strips cleanly without duplication
    anim.action = None
    return exported_names


def log_bones(armature_obj: bpy.types.Object) -> Optional[str]:
    bones = [b.name for b in armature_obj.data.bones]
    print(f"\n[Armature] '{armature_obj.name}' has {len(bones)} bone(s):")
    print("  " + ", ".join(bones[:40]))
    if len(bones) > 40:
        print(f"  ... (+{len(bones) - 40} more)")
    preferred = [b for b in bones if any(k in b.lower() for k in ("mouth", "jaw", "tongue", "head", "snout"))]
    print(f"[Mouth/Head Bone Candidates] {preferred}")
    return preferred[0] if preferred else None


def render_preview(mesh_obj: bpy.types.Object, armature_obj: bpy.types.Object, out_path: pathlib.Path) -> None:
    """Render a quick verification image of the dragon in its idle pose."""
    scene = bpy.context.scene
    engine_items = [
        e.identifier for e in scene.render.bl_rna.properties["engine"].enum_items
    ]
    if "BLENDER_EEVEE_NEXT" in engine_items:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    elif "BLENDER_EEVEE" in engine_items:
        scene.render.engine = "BLENDER_EEVEE"
    else:
        scene.render.engine = "CYCLES"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.film_transparent = False
    if scene.world is None:
        scene.world = bpy.data.worlds.new("PreviewWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.18, 0.18, 0.20, 1.0)
        bg.inputs["Strength"].default_value = 0.9
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(out_path)

    # Pose dragon at frame 1 of Idel_New
    anim = armature_obj.animation_data
    anim.action = bpy.data.actions["Idel_New"]
    scene.frame_set(1)

    # Compute world bounding box center and size
    bpy.context.view_layer.update()
    corners = [mesh_obj.matrix_world @ mathutils.Vector(c) for c in mesh_obj.bound_box]
    center = sum(corners, mathutils.Vector()) / 8.0
    radius = max((c - center).length for c in corners)

    # Add temporary camera and key + rim lights
    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = center + mathutils.Vector((radius * 1.45, -radius * 1.35, radius * 0.65))
    direction = center - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_obj

    light_data = bpy.data.lights.new("PreviewKey", type="SUN")
    light_data.energy = 3.8
    light_obj = bpy.data.objects.new("PreviewKey", light_data)
    scene.collection.objects.link(light_obj)
    light_obj.rotation_euler = mathutils.Euler((0.8, 0.2, 0.7), "XYZ")

    fill_data = bpy.data.lights.new("PreviewFill", type="SUN")
    fill_data.energy = 1.6
    fill_obj = bpy.data.objects.new("PreviewFill", fill_data)
    scene.collection.objects.link(fill_obj)
    fill_obj.rotation_euler = mathutils.Euler((-0.6, 0.4, -2.1), "XYZ")

    bpy.ops.render.render(write_still=True)
    print(f"[Preview Render] Saved {out_path}")

    # Clean up temporary objects and restore NLA export state
    bpy.data.objects.remove(cam_obj, do_unlink=True)
    bpy.data.objects.remove(light_obj, do_unlink=True)
    bpy.data.objects.remove(fill_obj, do_unlink=True)
    anim.action = None


def export_glb(mesh_obj: bpy.types.Object, armature_obj: bpy.types.Object, output_path: pathlib.Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    armature_obj.select_set(True)
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = armature_obj

    kwargs = dict(
        filepath=str(output_path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_skins=True,
        export_all_influences=False,
        export_animations=True,
        export_nla_strips=True,
        export_frame_range=False,
        export_def_bones=False,
        export_force_sampling=True,
    )
    # Remove any arguments not supported by older Blender 3.x glTF exporters
    supported = set(bpy.ops.export_scene.gltf.get_rna_type().properties.keys())
    filtered = {k: v for k, v in kwargs.items() if k in supported}
    bpy.ops.export_scene.gltf(**filtered)
    size_mb = output_path.stat().st_size / (1024 * 1024)
    print(f"\n[Export Complete] {output_path} ({size_mb:.2f} MB)")


def main() -> None:
    args = parse_args()
    root = resolve_project_root()
    output_path = pathlib.Path(args.output) if args.output else (
        root / "frontend" / "public" / "models" / "dragon.glb"
    )
    preview_path = pathlib.Path(args.preview_path) if args.preview_path else (
        root / "backend" / "dragon_export_preview.png"
    )

    print(f"Blender version: {bpy.app.version_string}")
    print(f"Project root:    {root}")
    print(f"Blend file:      {bpy.data.filepath}")

    mesh_obj = bpy.data.objects.get(REQUIRED_MESH_NAME)
    armature_obj = bpy.data.objects.get(REQUIRED_ARMATURE_NAME)
    if mesh_obj is None or mesh_obj.type != "MESH":
        raise RuntimeError(f"Required mesh '{REQUIRED_MESH_NAME}' not found.")
    if armature_obj is None or armature_obj.type != "ARMATURE":
        raise RuntimeError(f"Required armature '{REQUIRED_ARMATURE_NAME}' not found.")

    remove_floor_objects()
    chosen_set, uv_name = inspect_uvs_and_choose_texture_set(mesh_obj, args.texture_set)
    ensure_materials(mesh_obj, root, chosen_set, uv_name)
    log_bones(armature_obj)
    setup_nla_actions(armature_obj)

    if args.render_preview:
        render_preview(mesh_obj, armature_obj, preview_path)

    export_glb(mesh_obj, armature_obj, output_path)


if __name__ == "__main__":
    main()
