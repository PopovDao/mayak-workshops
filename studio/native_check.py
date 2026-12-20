"""Offline data tests and actual editor tests always report different states.

Only the CLI (not MCP) launches trusted local editors, on new disposable project files.
There is no option to apply the generated proposal to an existing project.
"""
from __future__ import annotations

import math
import os
import re
import shutil
import uuid
from pathlib import Path

import actions
import projects as pj
from scene import apply, digest, require, read
from layouts import make


def case():
    doc = make("godot3d", "Native round trip", "blank")
    doc = apply(doc, [
        {"op":"add", "kind":"box", "id":"ProofBlock", "values":{
            "position":[3, .5, 4], "size":[2, 1, 3], "yaw":30, "color":"ce8043"}},
        {"op":"add", "kind":"box", "id":"SideMarker", "values":{
            "position":[-2.5, 1.125, 4.5], "size":[.25, 2.25, .75], "yaw":-90}},
        {"op":"add", "kind":"pillar", "id":"HeightCheck", "values":{
            "position":[1, 1.875, 6], "size":[.8, 3.75, .8], "yaw":17}},
        {"op":"add", "kind":"mark", "id":"Finish", "values":{
            "position":[0, 1, 7], "size":[.4, .6, .4], "yaw":0}}
    ])
    changes = [{"op":"set", "id":"ProofBlock", "values":{
        "position":[4.25, .75, 5], "size":[1.75, 1.5, 2.25], "yaw":-42}}]
    return doc, changes


def compare(reference, snapshot, fingerprint):
    require(snapshot.get("source_file_hash")==fingerprint, "Stale snapshot")
    require(snapshot.get("units")=="mayak_m" and not snapshot.get("unsupported"),
            "Invalid units or unsupported transforms")
    rows=snapshot["items"]
    nodes={part["id"]:part for part in rows}
    require(len(rows)==len(nodes)==len(reference["items"]), "Missing or duplicate node")
    maximum=0.0
    angle=0.0
    for ref in reference["items"]:
        key=ref["id"]
        row=nodes.get(key)
        require(row is not None and row["kind"]==ref["kind"], "Missing or wrong node "+key)
        for attr in ("position","size"):
            delta=math.dist(ref[attr],row[attr])
            require(delta<=.001, f"{key} {attr}: {delta:g} m")
            maximum=max(maximum,delta)
        delta=abs((row["yaw"]-ref["yaw"]+180)%360-180)
        require(delta<=.1, f"{key} yaw: {delta:g} degrees")
        angle=max(angle,delta)
    return {"items":len(rows),"worst_mm":round(maximum*1000,6),"worst_degrees":round(angle,6)}


def render_command(target, exe, root, log):
    if target=="unity":
        return [exe,"-batchmode","-nographics","-quit","-projectPath",root,
                "-executeMethod","Mayak.EditorTools.NativeUnity.Run","-logFile",log]
    return [exe,root/"Mayak.uproject","-unattended","-NoSound","-NoSplash","-NoP4",
            "-NoLiveCoding","-ExecutePythonScript="+(root/"Content/Python/native_unreal.py").as_posix(),
            "-abslog="+(log).as_posix()]


def verify(target):
    require(target in ("unity","unreal"),"Expected unity or unreal")
    exe=actions.available(target)
    key="Probe_"+uuid.uuid4().hex[:10]
    job=pj.stage_dir(pj.BASE/"Cache"/"Native"/key)
    evidence=pj.stage_dir(pj.REPORT/"Native"/key)
    original=pj.WORK
    # Confine all project helpers to a new folder for this CLI process.
    pj.WORK=job/"Projects"
    outcome={"status":"incomplete","target":target,"native":False,"work":str(job),
             "editor":pj.editor_id(exe),"adapter":pj.adapter_id(target)}
    marker=pj.REPORT/"Native"/(target+"-latest.json")
    pj.save(marker,outcome)
    try:
        doc,changes=case()
        pj.transfer(doc,key,target)
        root,meta,stored=pj.load(key)
        before=pj.filehash(pj.path_scene(root,target))
        pj.send_offer(key, changes, digest(stored))
        pj.save(root/"fixture.txt","Mayak native verification v1\n")
        script="NativeUnity.cs" if target=="unity" else "native_unreal.py"
        directory=root/("Assets/Mayak/Editor" if target=="unity" else "Content/Python")
        shutil.copyfile(pj.BASE/"Verification"/script,directory/script)
        log=evidence/"Editor.log"
        cmd=render_command(target,exe,root,log)
        try:
            actions.record(cmd,root,evidence/"Process.log",limit=2400,verdict=False)
        except ValueError as problem:
            raise ValueError(f"{problem} — {log}") from problem
        require((root/"ProbeResult.json").is_file(), "No completion receipt. See "+str(log))
        receipt=read(root/"ProbeResult.json")
        require(receipt.get("engine")==target and receipt.get("reopened") and receipt.get("conflict"),
                "Save, reload, or conflict handling failed")
        if target=="unity":
            require(receipt.get("undo") and receipt.get("redo"),"Undo / redo failed")
            require(re.fullmatch(r"Assets/Mayak/Generated/Workshop(?: \d+)?\.unity",receipt["scene"]), "Unexpected scene name")
            scene=root/receipt["scene"]
        else:
            require(re.fullmatch(r"/Game/Mayak/Maps/Workshop_[a-f0-9]{12}",receipt["scene"]), "Unexpected level name")
            scene=root/"Content"/(receipt["scene"][6:]+".umap")
        require(scene.is_file() and scene.stat().st_size>256, "Missing saved scene")
        require(pj.filehash(pj.path_scene(root,target))==before, "Input document changed")
        first=compare(doc,read(root/"Baseline.json"),before)
        after=apply(doc,changes)
        last=compare(after,read(root/"MayakLive.json"),before)
        pj.merge_live(key)
        outcome.update(status="passed",native=True,receipt=receipt,initial=first,
                       final=last,scene=str(scene),source_unchanged=True)
        return outcome
    except Exception as err:
        outcome.update(status="failed",reason=str(err)[:540])
        raise
    finally:
        pj.WORK=original
        pj.save(evidence/"native.json",outcome)
        pj.save(marker,outcome)
