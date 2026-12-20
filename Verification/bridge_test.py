"""Fresh-room MCP test. Run in regular Python 3.12 on Windows. Does not change any user's project."""
from pathlib import Path
import asyncio,shutil,time,json,os,sys,datetime,subprocess
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
root=Path(__file__).resolve().parents[1]
if not os.environ.get("MAYAK_GODOT"):
    console=next((root/"Runtime/Godot").glob("*_console.exe"),None)
    if console:os.environ["MAYAK_GODOT"]=str(console)
    elif (root/"mayak.local.json").is_file():
        configured=json.loads((root/"mayak.local.json").read_text("utf-8-sig")).get("MAYAK_GODOT")
        if configured:os.environ["MAYAK_GODOT"]=str((root/configured).resolve())
test=root/"Cache"/"tests"/("mcp_"+str(time.time_ns()))
test.mkdir(parents=True)
for d in ("studio","Templates","Examples"):
    shutil.copytree(root/d,test/d,ignore=shutil.ignore_patterns("*.pyc","__pycache__",".godot","*.import"))
shutil.copy2(root/"mcp.cmd",test/"mcp.cmd")
sys.path.insert(0,str(test/"studio"))
import assets
asset=assets.store(root/"Hub/art/g2.png","Test preview from a local reference scene")
called=set()
evidence=[]
async def main():
    import projects as original_settings
    assets_override=original_settings.GODOT
    params=StdioServerParameters(
        command=sys.executable,args=["-B","-X","utf8",str(test/"studio/bridge.py")],
        cwd=test,env={"MAYAK_GODOT":str(assets_override)})
    async with stdio_client(params)as (r,w):
        async with ClientSession(r,w,read_timeout_seconds=datetime.timedelta(seconds=160))as c:
            init=await c.initialize()
            advertised=sorted(t.name for t in (await c.list_tools()).tools)
            async def invoke(tool,expect_error=False,**args):
                res=await c.call_tool(tool,args)
                statement=res.content[0].text if res.content else ""
                assert bool(res.isError)==expect_error,statement[:280]
                evidence.append({"name":tool,"key":args.get("key",args.get("name","")),"expect_error":expect_error,"error":bool(res.isError)})
                if expect_error:return None
                called.add(tool)
                return res.structuredContent or json.loads(statement)
            installed=await invoke("workshop_status")
            assert installed["editors"]["godot3d"]["tested"]
            assert not (await invoke('project_list'))['projects']
            ink=await invoke('project_create',target='godot2d',key='Side',title='Side view',template='sample')
            scene=await invoke('project_create',target='godot3d',key='Test',title='First test',template='sample')
            assert (await invoke('project_read',name='Test'))['hash']==scene["hash"]
            assert (await invoke('inspect_game',folder='Test'))['engine']=='Godot'
            assert (await invoke('asset_catalog'))['assets'][0]['asset']==asset['asset']
            applied=await invoke('project_attach',name='Side',key='WithPNG',asset=asset['asset'])
            assert applied['node']=='Import1'
            assert (await invoke('project_check',name='WithPNG'))['asset_hashes'][asset["asset"]]
            ops=json.loads((test/'Examples/widen.json').read_text('utf8'))
            preview=await invoke('change_plan',name='Test',ops=ops)
            assert len(preview['diff']['edited'])==10
            for target in ['unity','unreal']:
                name=target.title()+'Copy'
                made=await invoke('project_fork',name='Test',key=name,target=target,expected=scene['hash'])
                assert made['hash']==scene['hash']
                offer=await invoke('editor_offer',name=name,ops=ops,expected=scene['hash'])
                assert len(json.loads(Path(offer["file"]).read_text('utf8'))['edits'])==10
                await invoke('editor_offer',expect_error=True,name=name,ops=ops,expected=scene['hash'])
            # Real snapshot captured by Godot editor on the exact 73-object test scene.
            picked=test/"Projects/Test"
            ed=Path(installed["editors"]["godot3d"]["editor"])
            def gd(*args):
                cp=subprocess.run([ed,"--path",picked,"--audio-driver","Dummy",*args],capture_output=True,timeout=135,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                raw=(cp.stdout+cp.stderr).decode("utf8",errors="replace")
                assert cp.returncode==0 and 'SCRIPT ERROR:' not in raw and 'ERROR:'not in raw,raw[-680:]
                return raw
            import actions
            actions.gd_import(picked,refresh=True)
            addon=picked/"addons/proof"
            addon.mkdir()
            (addon/"plugin.cfg").write_text('[plugin]\nname="Proof"\ndescription="Test"\nauthor="Workshop Tests"\nversion="1"\nscript="proof.gd"\n','utf8')
            shutil.copyfile(root/"Verification/edit_session.gd",addon/"proof.gd")
            spec=picked/"project.godot"
            spec.write_text(spec.read_text("utf8").replace('("res://addons/mayak/plugin.cfg")','("res://addons/mayak/plugin.cfg", "res://addons/proof/plugin.cfg")'),"utf8")
            change=[{"op":"set","id":"PlayerStart","values":{"position":[1.3,.05,-5]}},{"op":"set","id":"RightPost","values":{"yaw":27,"size":[2.1,2.3,2.5]}}]
            await invoke('editor_offer',name='Test',ops=change,expected=scene['hash'])
            logs=gd('--windowed','--single-window','--position','-4471,-3240','--resolution','1480x920','--max-fps','60','--editor','res://Level.tscn','--quit-after','480')
            assert 'MAYAK_TEST' in logs
            verification=json.loads((picked/".godot/verification.json").read_text("utf8"))
            assert verification["ok"] and verification["conflict"] and verification["on_save"]
            snapshot=await invoke('editor_snapshot',name='Test')
            assert len(snapshot['diff']['edited'])==2
            second=await invoke('project_fork',name="Test",key="Return",target="unity",live=True,expected=scene["hash"])
            assert len(second['diff']['edited'])==2
            reread=await invoke('project_read',name='Return')
            assert abs(reread["scene"]["items"][0]["position"][0]-1.4)<1e-4
            await invoke('project_create',expect_error=True,target='godot2d',key='Side',title='Repeat')
            await invoke('project_fork',expect_error=True,name='Side',key='NoWrite',target='unreal')
            await invoke('project_read',expect_error=True,name='../Other')
            await invoke('editor_offer',expect_error=True,name='Test',expected='changed',ops=ops)
            await invoke('inspect_game',expect_error=True,folder='../../Other')
            await invoke('layout_frame',expect_error=True,name='WithPNG')
            frame=await invoke('layout_frame',name='UnrealCopy')
            assert frame['preview'] and frame['engine']=='godot3d' and Path(frame["path"]).is_file()
            assert sorted(called)==advertised
            assert not (test/'Projects/NoWrite').exists()
            assert (await invoke("project_read",name="Test"))["hash"]==scene["hash"]
            out={"server":init.serverInfo.name,"tools":advertised,"covered":sorted(called),"transport":"stdio","checks":evidence,"calls":len(evidence),"expected_declines":sum(x["error"] for x in evidence),"saved_from_godot":verification["on_save"],"read_in_unity_document":reread["scene"]["items"][0]["position"],"godot_preview":frame}
            (root/"Reports").mkdir(exist_ok=True)
            (root/"Reports/MCP-roundtrip.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),"utf8")
            print("PASS",len(called),"tools",len(evidence),"calls",flush=True)
if __name__=="__main__":
    asyncio.run(main())
