"""Local MCP. All tools are data operations except an explicit, isolated template render."""
from __future__ import annotations
from typing import Any, Literal, Optional
try:
    from mcp.server.fastmcp import FastMCP
except ModuleNotFoundError as error:
    raise SystemExit("Install optional MCP support in .venv first. See START.md.") from error
from mcp.types import ToolAnnotations
import tool,projects as pj,assets,actions

Target=Literal["godot2d","godot3d","unity","unreal"]
Template=Literal["sample","blank","measure"]
server=FastMCP("Mayak Workshops",instructions="Scene units are meters. Start with workshop_status and project_list. Write operations create a new project or queue a proposal for human review in the target editor. Editing Unity or Unreal projects requires the corresponding editor. Godot provides the layout preview.")
read_only=ToolAnnotations(readOnlyHint=True,destructiveHint=False,openWorldHint=False)
additive=ToolAnnotations(readOnlyHint=False,destructiveHint=False,openWorldHint=False)

@server.tool(annotations=read_only)
def workshop_status()->dict:
    """Locate local editor executables, project templates and launchers. Never install anything."""
    return tool.health()

@server.tool(annotations=read_only)
def project_list()->dict:
    """List managed workshop projects, keys, editions, dimensions and source hashes."""
    return {"projects":pj.items()}

@server.tool(annotations=read_only)
def project_read(name:str)->dict:
    """Read the named project's entire portable scene and current hash, using the case-sensitive project key."""
    return pj.info(name,True)

@server.tool(annotations=read_only)
def project_check(name:str)->dict:
    """Check schema, transforms, descriptor, assets and spawn conflicts. Does not execute editor scripts."""
    return tool.operation(dict(action="check",name=name))

@server.tool(annotations=read_only)
def inspect_game(folder:str)->dict:
    """Read-only scene inventory for an existing project under the local Projects folder. No game or editor launched."""
    base=pj.WORK.resolve()
    p=(base/folder).resolve()
    pj.require(p!=base and p.is_relative_to(base),"Select a project folder inside Projects")
    return assets.inspect_existing(p)

@server.tool(annotations=read_only)
def asset_catalog()->dict:
    """List imported PNG and GLB identifiers and credits. No arbitrary files."""
    return {"assets":assets.library()}

@server.tool(annotations=additive)
def project_create(target:Target,key:str,title:str,template:Template="blank")->dict:
    """Create a new standalone project. Key is a unique ASCII file stem. Use blank for a floor, measure for a lane or sample for a demonstration."""
    return pj.create(target,key,title,template)

@server.tool(annotations=read_only)
def change_plan(name:str,ops:list[dict[str,Any]])->dict:
    """Validate a proposed list of set/add/remove/clone/scene operations and show an exact diff. Example [{"op":"set","id":"PlayerStart","values":{"position":[0,0.02,-5]}}]. Does not write edits."""
    return pj.plan(name,ops)

@server.tool(annotations=additive)
def project_fork(name:str,key:str,target:Optional[Target]=None,ops:Optional[list[dict[str,Any]]]=None,title:Optional[str]=None,expected:Optional[str]=None,live:bool=False,geometry:bool=False)->dict:
    """Create a fresh version or transfer a 3D layout between engines. Optional live uses the last explicit editor snapshot. geometry replaces unsupported models by boxes only when explicitly requested. No custom source code copied."""
    return pj.fork(name,key,target,ops,title,expected,live,geometry)

@server.tool(annotations=additive)
def project_attach(name:str,key:str,asset:str,position:Optional[list[float]]=None,size:Optional[list[float]]=None,solid:bool=False)->dict:
    """Make a new Godot version with one previously catalogued PNG (2D) or GLB (3D). Asset must be the existing library key."""
    return assets.attach(name,key,asset=asset,position=position,size=size,solid=solid)

@server.tool(annotations=read_only)
def editor_snapshot(name:str)->dict:
    """Read a snapshot last taken by a user inside an editor. Includes capture time and changes since the published layout. Never assume it is current."""
    return tool.operation({"action":"live","name":name})

@server.tool(annotations=additive)
def editor_offer(name:str,ops:list[dict[str,Any]],expected:str)->dict:
    """Queue set operations for position, size and yaw for a person to review in Godot, Unity or Unreal. Supply base_hash from change_plan. Does not accept or apply them."""
    return pj.send_offer(name,ops,expected)

@server.tool(annotations=additive)
def layout_frame(name:str,show_ui:bool=False)->dict:
    """Render one new PNG in a fresh Godot preview from layout data only. Does not load code from the user's game project or run Unity/Unreal. External GLB and PNG require local CLI."""
    return actions.capture(name,show_ui,isolated=True)

if __name__=="__main__":
    server.run(transport="stdio")
