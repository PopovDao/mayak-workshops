"""Optional Twinmotion 2027.1 review in the current editor.

Only a running loopback server, a verified workshop GLB and a starter scene are
eligible for import. Never clears, switches or saves the active project.
"""
from __future__ import annotations

import base64
import http.client
import json
import math
import os
from pathlib import Path
import re
import struct
import uuid

import projects as pj
from scene import require

VERSION = "2025-06-18"
MAX_BODY = 20 * 1024 * 1024
DEFAULTS = {"Starting Ground", "Starting Landscape", "Starting Base", "Pedestal",
            "Cylinder", "Graphics", "Sphere 1m"}
READ = {"ListDialogs", "ListImportItems", "ListSceneObjects", "GetResourceInfo",
        "CaptureView", "GetEnvironment"}
WRITE = {"ImportFile", "SetVisibility", "SetViewportCamera"}


class Twinmotion:
    """A small JSON-only client for Epic's local Streamable HTTP endpoint."""

    def __init__(self):
        self.port = int(os.environ.get("MAYAK_TM_PORT", "8100"))
        require(1024 <= self.port <= 65535, "Check MAYAK_TM_PORT")
        self.session = None
        self.sequence = 0
        self.schemas = {}

    def _send(self, method, params=None, notify=False):
        data = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        self.sequence += 1
        if not notify:
            data["id"] = self.sequence
        headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
        if self.session:
            headers.update({"Mcp-Session-Id": self.session, "MCP-Protocol-Version": VERSION})
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5 if self.session is None else 100)
        try:
            conn.request("POST", "/mcp", json.dumps(data, allow_nan=False), headers)
            response = conn.getresponse()
            require(response.status in (200, 202, 204), "Twinmotion MCP did not accept the request")
            if method == "initialize":
                token = response.getheader("Mcp-Session-Id", "")
                require(re.fullmatch(r"[!-~]{1,256}", token), "No Twinmotion MCP session")
                self.session = token
            if notify:
                return {}
            require(response.getheader("Content-Type", "").split(";")[0].strip() == "application/json",
                    "Expected a JSON response from Twinmotion")
            raw = response.read(MAX_BODY + 1)
            require(len(raw) <= MAX_BODY, "Twinmotion returned too much data")
            result = json.loads(raw)
            require(result.get("id") == self.sequence and "result" in result, "Twinmotion rejected the operation")
            return result["result"]
        except (OSError, http.client.HTTPException) as e:
            raise ValueError("Twinmotion did not respond. Check the running editor and its local MCP port. "
                             "Check the scene before retrying an import.") from e
        finally:
            conn.close()

    def __enter__(self):
        try:
            info = self._send("initialize", {"protocolVersion": VERSION, "capabilities": {},
                                             "clientInfo": {"name": "Mayak", "version": "1.3.0"}})
            require(info.get("serverInfo", {}).get("name") == "Twinmotion"
                    and info.get("protocolVersion") == VERSION, "Expected Twinmotion 2027.1 on the local port")
            self._send("notifications/initialized", notify=True)
            return self
        except Exception:
            self.close()
            raise

    def close(self):
        if self.session:
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=2)
            try:
                conn.request("DELETE", "/mcp", headers={"Mcp-Session-Id": self.session,
                                                        "MCP-Protocol-Version": VERSION})
                conn.getresponse().close()
            except (OSError, http.client.HTTPException):
                pass
            finally:
                self.session = None
                conn.close()

    def __exit__(self, *exc):
        self.close()

    def _call(self, name, args):
        response = self._send("tools/call", {"name": name, "arguments": args})
        parts = response.get("content", [])
        message = next((p.get("text", "") for p in parts if p.get("type") == "text"), "")
        require(not response.get("isError"), message[:350] or "Twinmotion tool failed")
        return json.loads(message) if message else {}, parts

    def use(self, name, **args):
        require(name in READ | WRITE, "Unsupported Twinmotion operation")
        if name not in self.schemas:
            meta, _ = self._call("describe_tool", {"tool_name": name})
            require(meta.get("name") == name, "Unexpected Twinmotion tool")
            if name in READ:
                require(meta.get("annotations", {}).get("readOnlyHint"), "Read-only tool expected")
            self.schemas[name] = meta["inputSchema"]
        schema = self.schemas[name]
        require(set(schema.get("required", [])) <= set(args) <= set(schema.get("properties", {})),
                "The Twinmotion API has changed. Use manual import.")
        info, parts = self._call("call_read_tool" if name in READ else "call_tool",
                                 {"tool_name": name, "arguments": args})
        value = info.get("returnValue", {})
        if name == "CaptureView":
            images = [p for p in parts if p.get("type") == "image" and p.get("mimeType") == "image/png"]
            require(len(images) == 1, "No PNG received from Twinmotion")
            return value, base64.b64decode(images[0]["data"], validate=True)
        return value


def inspect(client):
    dialogs = client.use("ListDialogs")
    require(not dialogs.get("dialogs") and not dialogs.get("items"), "Close the Twinmotion dialogs first")
    entries = client.use("ListImportItems", limit=10)
    objects = client.use("ListSceneObjects", bRecursive=True, limit=100)
    items = objects.get("items", [])
    names = [obj.get("name") for obj in items]
    n = objects.get("totalCount", len(items))
    imports = entries.get("totalCount", len(entries.get("items", [])))
    fresh = (not imports and n == len(names) and len(set(names)) == len(names)
             and set(names) <= DEFAULTS)
    return {"connected": True, "objects": n, "imports": imports, "starter": fresh}, entries.get("items", []), items


def status():
    with Twinmotion() as client:
        return inspect(client)[0]


def validate_job(file):
    glb = Path(file).resolve()
    require(glb.name == "Layout.glb" and glb.is_file() and glb.parent.parent == (pj.BASE / "Builds").resolve(),
            "Choose the Layout.glb in a generated Blender folder")
    proof = pj.read(glb.parent / "Layout.json")
    ticket = pj.read(glb.parent / "request.json")
    require(ticket["run"] == proof["run"] and proof["geometry_check"] == "PASS"
            and proof["export_verify"]["ok"] and int(proof["static_meshes"]) > 0,
            "Layout validation failed")
    require(proof.get("glb_sha256") == pj.filehash(glb), "Regenerate the Blender layout before importing it")
    return glb, int(proof["static_meshes"])


def camera_for(info):
    # Twinmotion reports bounds in world space, in metres.
    center = info["boundsCenterMeters"]
    size = info["boundsSizeMeters"]
    x, y, z = (float(center[a]) for a in "xyz")
    width, depth, height = (float(size[a]) for a in "xyz")
    require(all(math.isfinite(n) for n in (x,y,z,width,depth,height)) and max(width,depth,height)>0,
            "Could not determine the layout bounds")
    extent = max(4, width, depth, height * 2)
    return {"locationMeters": {"x": x - extent*.11, "y": y + extent*.66, "z": z + extent*.095},
            "rotationDegrees": {"pitch": -8, "yaw": -81, "roll": 0}}


def review(file, apply=False):
    glb, expected = validate_job(file)
    with Twinmotion() as client:
        state, imports, items = inspect(client)
        if apply:
            require(state["starter"], "Use a fresh starter scene. No import was requested from Twinmotion.")
            # Add only the GLB. Keep every existing object. Never call NewProject.
            client.use("ImportFile", filePath=glb.as_posix(), collapse="KeepHierarchy",
                       bKeepDefaultSceneObjects=True, bUseFileUnits=True, upAxis="Auto", importAs="Geometry")
            state, imports, _ = inspect(client)
        current = [entry for entry in imports if Path(entry.get("filePath", "")) == glb]
        require(len(current) == 1 and state["imports"] == 1, "Open the scene with this layout as its only import")
        require(current[0].get("collapse") == "KeepHierarchy", "Import the GLB with Keep hierarchy")
        info = client.use("GetResourceInfo", resourceGuids=[current[0]["rootResourceGuid"]])["items"][0]
        count = info.get("childCount", 0)
        require(count == expected, "The scene object count differs. Check the imported GLB.")
        if apply:
            hidden = [item["guid"] for item in items if item["name"] in ("Starting Base", "Starting Ground")]
            if hidden:
                client.use("SetVisibility", resourceGuids=hidden, bVisible=False)
            client.use("SetViewportCamera", **camera_for(info))
        image, raw = client.use("CaptureView", buffer="FinalImage", quality="Clean", maxWidth=1280, format="Png")
        require(raw.startswith(b"\x89PNG\r\n\x1a\n") and raw[12:16] == b"IHDR", "Invalid Twinmotion preview")
        w, h = struct.unpack_from(">II", raw, 16)
        require(0 < w <= 1280 and 0 < h <= 4096 and (w, h) == (image["width"], image["height"]),
                "Unexpected frame size")
        dest = pj.REPORT / "Frames" / ("Twinmotion_" + uuid.uuid4().hex[:12])
        dest.mkdir(parents=True)
        frame = dest / "Frame.png"
        frame.write_bytes(raw)
        report = {"path": str(frame), "engine": "twinmotion", "imported": bool(apply),
                  "preview": True, "meshes": count, "width": w, "height": h}
        pj.save(dest / "Review.json", report)
        return report
