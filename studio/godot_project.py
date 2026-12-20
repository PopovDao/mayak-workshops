"""Emit a normal, editable Godot project. Placeholder geometry has no external dependencies."""
import math, json, shutil
from scene import native

def fmt(x):
    return format(float(x),".10g")
def tup(kind,data):
    return kind+'('+', '.join(fmt(x) for x in data)+')'
def write(dest,s):
    dest.write_text(s,encoding="utf8",newline="\n")

def emit(doc,p,t,pre,templates):
    d2=t=='godot2d'
    dim="2D" if d2 else "3D"
    node='Node'+dim
    for folder in ["common",t]:
        shutil.copytree(pre/folder,p,dirs_exist_ok=True,ignore=shutil.ignore_patterns('.godot','*.import','*.uid','__pycache__'))
    label=json.dumps(doc["title"],ensure_ascii=False)
    settings=f'''config_version=5
[application]
config/name={label}
config/version="0.1"
config/features=PackedStringArray("4.7", "Forward Plus")
config/icon="res://art/mark.svg"
run/main_scene="res://Level.tscn"
run/max_fps=120
boot_splash/bg_color=Color(0.042,0.065,0.085,1)
boot_splash/show_image=false
[display]
window/size/viewport_width=1440
window/size/viewport_height=864
window/size/window_width_override=1280
window/size/window_height_override=768
window/size/resizable=true
window/stretch/mode="canvas_items"
window/stretch/aspect="expand"
[editor_plugins]
enabled=PackedStringArray("res://addons/mayak/plugin.cfg")
[rendering]
renderer/rendering_method="forward_plus"
anti_aliasing/quality/msaa_2d=2
anti_aliasing/quality/msaa_3d=2
lights_and_shadows/directional_shadow/size=4096
lights_and_shadows/directional_shadow/soft_shadow_filter_quality=3
environment/defaults/default_clear_color=Color(0.033,0.049,0.069,1)
[debug]
gdscript/warnings/inferred_declaration=0
gdscript/warnings/inference_on_variant=0
'''
    write(p/'project.godot',settings)
    lines=['[gd_scene load_steps=3 format=3]','','[ext_resource type="Script" path="res://Level.gd" id="1_level"]','[ext_resource type="Script" path="res://Part.gd" id="2_part"]','',
           f'[node name="Level" type="{node}"]','script = ExtResource("1_level")',f'scenery = {str(doc["scenery"]).lower()}',f'lighting = "{doc["theme"]}"']
    lines += [f'{k} = {fmt(v)}' for k,v in doc["movement"].items()]
    lines+=['',f'[node name="Layout" type="{node}" parent="."]']
    for i in doc['items']:
        a=native(i,t)
        c=i['color']
        lines+=['',f'[node name="{i["id"]}" type="{node}" parent="Layout"]',
                'position = '+tup('Vector'+dim[0],a['position']),
                'rotation = '+(fmt(math.radians(a["rotation"])) if d2 else tup('Vector3',[0,math.radians(a["rotation"]),0])),
                'script = ExtResource("2_part")',
                f'kind = "{i["kind"]}"',
                'dims = '+tup('Vector3',i['size']),
                'tint = '+tup('Color',[int(c[i:i+2],16)/255 for i in [0,2,4]]+[1]),
                'solid = '+str(i["solid"]).lower(),
                f'asset = "{i["asset"]}"']
    write(p/'Level.tscn','\n'.join(lines)+'\n')
    write(p/'export_presets.cfg',f'''[preset.0]
name="Windows Desktop"
platform="Windows Desktop"
runnable=true
advanced_options=true
dedicated_server=false
custom_features=""
export_filter="all_resources"
include_filter="Licenses/*.txt"
exclude_filter="addons/*,*.md"
export_path="../Builds/Game.exe"
encryption_include_filters=""
encryption_exclude_filters=""
encrypt_pck=false
encrypt_directory=false
script_export_mode=2
[preset.0.options]
custom_template/debug=""
custom_template/release="{(templates/'windows_release_x86_64.exe').as_posix() if (templates/'windows_release_x86_64.exe').is_file() else ''}"
debug/export_console_wrapper=0
binary_format/embed_pck=false
binary_format/architecture="x86_64"
texture_format/s3tc_bptc=true
texture_format/etc2_astc=false
codesign/enable=false
application/modify_resources=true
application/icon="res://art/mark.svg"
application/file_version="0.1.0.0"
application/product_version="0.1.0.0"
application/company_name=""
application/product_name={label}
application/file_description={label}
''')
    write(p/'PLAY.md',f"""# {doc["title"]}

Open project.godot in Godot 4.7.2, then Level.tscn. Press F5 to play and Esc to stop.

{"A and D move the player sideways" if d2 else "Use WASD to move and hold the right mouse button to turn the camera"}. Press Space to jump, Shift to dash and R to restart. F1 hides hints.

Move objects under Layout. Edit Dims in meters and keep Scale at one to preserve accurate geometry. The Level node exposes Speed, Jump, Gravity, Dash, Lighting and Scenery. Save changes in the editor. Review suggested edits in the Mayak panel and undo the whole proposal with Ctrl+Z.

The starting layout is in scene.json. Use Take snapshot to capture a new layout and create a variant from the snapshot in the workshop. The transfer includes named node transforms, dimensions and root settings. Custom code and additional nodes stay in this project.
""")
