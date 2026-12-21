"""Fresh-room MCP test. Run only in a staging copy or a clean test workspace."""

from __future__ import annotations
import asyncio
import json
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]


async def run():
    spec = StdioServerParameters(
        command=sys.executable,
        args=["-B", "-X", "utf8", str(ROOT / "Characters/server.py")],
        cwd=str(ROOT),
    )
    async with stdio_client(spec) as (read, write):
        async with ClientSession(read, write) as client:
            ident = await client.initialize()
            names = sorted(t.name for t in (await client.list_tools()).tools)
            logs = []

            async def ask(key, err=False, **kwargs):
                r = await client.call_tool(key, kwargs)
                assert bool(r.isError) == err, (key, r.content[0].text[:260])
                logs.append({"tool": key, "expected_decline": err})
                if err:
                    return None
                if r.structuredContent:
                    return r.structuredContent
                return json.loads(r.content[0].text)

            rows = await ask("character_catalog")
            assert len([t for t in names if t.startswith("character_")]) == 6
            assert (
                len(
                    [
                        t
                        for t in names
                        if not t.startswith("character_")
                        and t not in ("change_plan_many", "spawn_candidates")
                    ]
                )
                == 13
            )
            assert not any("path" in p for p in rows["items"])
            await ask("project_list")
            await ask("workshop_status")
            ids = [x["id"] for x in rows["items"] if x["group"] == "preset"]
            inspection = await ask("character_inspect", ids=ids)
            assert len(inspection["models"]) == 2 and inspection["models"][0]["readable"]
            if rows["optional"]["khronos"]:
                audit = await ask("character_validate", asset_id=ids[0])
                assert audit["errors"] == 0 and not audit["warnings"]
            else:
                await ask("character_validate", True, asset_id=ids[0])
            f = await ask("character_derive", asset_id=ids[1], profile="godot", clips=["Walk", "Cast"])
            assert f["info"]["compat"]["profile"] == "godot" and len(f["info"]["clips"]) == 2
            p = await ask("character_palette", palette="frost", animated=True)
            assert len(p["info"]["clips"]) == 12
            bundle = await ask("character_package", asset_id=p["id"], engine="unreal")
            assert bundle["package"]["targets"]["unreal"]["clips"] == 12
            await ask("character_inspect", True, ids=["not-a-catalog-id"])
            await ask("character_derive", True, asset_id=ids[0], profile="mixamo")
            await ask("character_derive", True, asset_id=ids[1], clips=["Missing"])
            await ask("character_derive", True, asset_id=ids[0], clips=["Walk"])
            await ask("character_inspect", True, ids=[])
            grid = await ask("spawn_candidates", name="Atrium")
            assert sum(grid["counts"].values()) == 192 and grid["counts"]["clear"] > 1
            candidates = [
                [{"op": "set", "id": grid["spawn"], "values": {"position": row["position"]}}]
                for row in grid["rows"][:32]
            ]
            plans = await ask(
                "change_plan_many", name="Atrium", expected=grid["base_hash"], candidates=candidates
            )
            assert len(plans["variants"]) == 32
            assert plans["backend"] in ("rust","python") and plans["accelerated"] == 32
            first = await ask("change_plan", name="Atrium", ops=candidates[0])
            assert first["new_hash"] == plans["variants"][0]["new_hash"]
            await ask("spawn_candidates", True, name="Atrium", expected="obsolete")
            await ask("change_plan_many", True, name="Atrium", candidates=[])
            await ask("change_plan_many", True, name="Atrium", candidates=candidates, details=True)
            data = dict(
                name=ident.serverInfo.name,
                tools=names,
                log=logs,
                backend=inspection["backend"],
                ok=True,
            )
            if len(sys.argv) > 1:
                Path(sys.argv[1]).write_text(json.dumps(data, indent=2), encoding="utf8")
            print("MAYAK", len(names), "tools", len(logs), "checks", inspection["backend"])


if __name__ == "__main__":
    asyncio.run(run())
