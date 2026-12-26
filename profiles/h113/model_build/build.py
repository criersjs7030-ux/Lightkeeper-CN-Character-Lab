"""Build the private h113 rig from a locally supplied 8464 package."""
from pathlib import Path
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import zlib

HERE = Path(__file__).resolve().parent
DIGEST = "98835939208c6f5c124d3e01db50fb73161ab780142aa5a8db4e1c06b037c925"
OUTPUTS = {
    "261206ffde21ed04db2248478fbb37c0": ("Mesh/yes.fbx", "osiris.fbx"),
    "69ba82017aaf39e4386d320150a689a4": ("Textures/Atlas_80357.png", "atlas.png"),
    "97dc0c56f1ee083489cadf484ee2e44b": ("Textures/black white ao.png", "ao.png"),
    "ebe18b2c6d7af014f8688825b27ed610": ("Textures/Emmission.png", "emission.png"),
    "f667af8dd55caaf468285f987e5ca7d8": ("Textures/normal map.png", "normal.png"),
}
NOTES = {"53e23cab229c9c0479be5f4fd12fa78d":"Osiris.unity",
         "76ac0ac30ae999e4cb4c516d92cda2e6":"Materials/Gaunlet.mat",
         "a30e2f3a1c181b9429f860bb53a513ae":"Materials/Metal.mat",
         "a6b1aabc836929b49b7e1459b780bb69":"Materials/Hairfeathers.mat",
         "d5a41d722d46d2d4aa9678d458b9129b":"Materials/Clothes.mat",
         "fdf777f2e721a164abd691e571286e44":"Materials/Face.mat"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(good, msg):
    if not good:
        raise ValueError(msg)


def scan(src):
    check(src.is_file() and src.stat().st_size == 68735497, "Wrong package size")
    data = src.read_bytes()
    check(sha(data) == DIGEST, "Wrong revision of item 8464")
    records = {g:{} for g in (*OUTPUTS, *NOTES)}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r|gz") as tf:
        for i, entry in enumerate(tf):
            check(i < 128 and entry.offset_data + entry.size <= 90000000, "Over scan limit")
            if entry.isdir():
                continue
            match = re.fullmatch(r"(?:\./)?([0-9a-f]{32})/(asset|asset\.meta|preview\.png|pathname)",entry.name)
            check(match and entry.isreg() and not entry.issparse(), "Invalid archive entry")
            guid, tag = match.groups()
            if guid not in records or tag == "preview.png":
                continue
            limit = 33554432 if tag == "asset" and guid in OUTPUTS else 100000
            check(tag not in records[guid] and 0 < entry.size <= limit, "Repeated or oversized member")
            with tf.extractfile(entry) as fp:
                content = fp.read(entry.size)
            check(len(content) == entry.size, "Incomplete member")
            records[guid][tag] = content
    for guid, row in records.items():
        path = "Assets/Osiris/" + (NOTES[guid] if guid in NOTES else OUTPUTS[guid][0])
        check(row["pathname"].decode() == path, "Wrong asset path")
        check(re.search(r"(?m)^guid: "+guid+r"\s*$", row["asset.meta"].decode("utf-8-sig")), "GUID mismatch")
        row["path"] = path
    return records


def inspect(data, filename):
    if filename.endswith(".fbx"):
        check(data.startswith(b"Kaydara FBX Binary  \0\x1a\0"), "Unexpected FBX")
        return {"fbx_version":struct.unpack_from("<I", data, 23)[0]}
    check(data.startswith(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR"), "Unexpected PNG")
    w,h,bits,color = struct.unpack_from(">IIBB", data,16)
    check((w,h,bits,color)==(8192,8192,8,6), "Wrong texture dimensions")
    pos=8
    while pos < len(data):
        length, kind = struct.unpack_from(">I4s",data,pos)
        end=pos+length+8
        check(end+4 <= len(data) and zlib.crc32(memoryview(data)[pos+4:end]) == struct.unpack_from(">I",data,end)[0],
              "Bad PNG chunk")
        pos=end+4
        if kind==b"IEND":
            break
    check(kind==b"IEND" and pos==len(data), "Incomplete PNG")
    return {"width":w,"height":h,"channels":"RGBA8"}


def put(root,name,data):
    path = root/name
    check(path.resolve().parent == root.resolve() and not path.is_symlink(), "Unsafe output path")
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
    check(path.is_file() and path.stat().st_size == len(data) and sha(path.read_bytes()) == sha(data), "Different existing file: "+name)


def numeric_fields(txt, names):
    found={}
    for key in names.split():
        match=re.search(r"(?m)^ +(?:- )?"+re.escape(key)+r": ([-+0-9.eE]+) *$",txt)
        if match:
            found[key]=json.loads(match[1])
    return found


def material(row):
    text=row["asset"].decode("utf-8-sig")
    fields=numeric_fields(text,"_BumpScale _Cull _Cutoff _EmissionStrength _EnableEmission _Metallic _Glossiness _Smoothness _Mode")
    for key in ("_Color","_EmissionColor"):
        rgba=re.search(r"(?m)^ +- "+key+r": \{([^}\n]+)\}",text)
        values={k:float(v) for k,v in re.findall(r"([rgba]): ([-+0-9.eE]+)",rgba[1])}
        check(set(values)==set("rgba"),"Color missing")
        fields[key]=values
    shader=re.search(r"m_Shader: \{[^}\n]+guid: ([a-f0-9]{32})",text)[1]
    texture_refs=re.findall(r"(?m)^ +- ([^ :\n]+): *\n +m_Texture: \{fileID: (-?\d+), guid: ([a-f0-9]{32}), type: \d+\}",text)
    textures={slot:OUTPUTS[g][1] for slot,_,g in texture_refs if g in OUTPUTS}
    external={slot:g for slot,_,g in texture_refs if g not in OUTPUTS}
    check(set(textures)=={"_MainTex","_BumpMap","_EmissionMap"}, "Unexpected image references")
    check(len(texture_refs)==text.count("guid: ")-1,"Unmapped material reference")
    return {"unity_path":row["path"],"sha256":sha(row["asset"]),"textures":textures,
            "shader_guid_not_bundled":shader,"external_texture_refs":external,"unity_values":fields}


def metadata(rows):
    model_id=next(g for g,(_,name) in OUTPUTS.items() if name.endswith(".fbx"))
    mesh=rows[model_id]["asset.meta"].decode("utf-8-sig")
    importer=numeric_fields(mesh,"animationType avatarSetup useFileScale useFileUnits globalScale importBlendShapes maxBonesPerVertex minBoneWeight")
    slots=re.findall(r"(?m)^      name: ([^\n]+)\n    second: \{fileID: 2100000, guid: ([0-9a-f]{32})",mesh)
    check(len(slots)==5 and len(set(g for _,g in slots))==5,"Incomplete material mapping")
    mapped={slot:{"material_guid":g,**material(rows[g])} for slot,g in slots}
    human=re.findall(r"(?m)^    - boneName: ([^\n]+)\n      humanName: ([^\n]+)",mesh)
    bones=re.findall(r"(?m)^    - name: ([^\n]+)\n      parentName: *([^\n]*)",mesh)
    check(human and bones and len(bones)==mesh.count("      parentName:"),"Missing rig metadata")
    scene=next(row for row in rows.values() if row["path"].endswith(".unity"))
    text=scene["asset"].decode("utf-8-sig")
    refs=re.findall(r"(?m)^  (m_SourcePrefab|m_CorrespondingSourceObject): \{fileID: (-?\d+), guid: "+model_id+",",text)
    check(any(a=="m_SourcePrefab" for a,b in refs),"Scene does not reference this mesh")
    textures={}
    for guid,(_,name) in OUTPUTS.items():
        if name.endswith(".png"):
            tex=rows[guid]["asset.meta"].decode("utf-8-sig")
            textures[name]=numeric_fields(tex,"sRGBTexture textureType alphaIsTransparency convertToNormalMap enableMipMap")
    return {"scope":"Selected fields read from Unity text metadata. Values are shader inputs.",
            "package_sha256":DIGEST,"asset_meta_sha256":{r["path"]:sha(r["asset.meta"]) for r in rows.values()},
            "scene":{"path":scene["path"],"sha256":sha(scene["asset"]),"fbx_guid":model_id,
                     "references":[{"field":a,"fileID":b} for a,b in refs]},
            "slots":mapped,"texture_import":textures,"mesh_import":importer,
            "human_mapping":[{"boneName":a,"humanName":b} for a,b in human],
            "unity_skeleton":[{"name":a,"parentName":b} for a,b in bones]}


def unpack(src, root):
    check(root.resolve()==root, "Output path redirected")
    rows=scan(src)
    files={}
    for guid,(_,name) in OUTPUTS.items():
        row=rows[guid]
        data=row["asset"]
        files[name]={"guid":guid,"unity_path":row["path"],"sha256":sha(data),"bytes":len(data),**inspect(data,name)}
    for guid,(_,name) in OUTPUTS.items():
        put(root, name, rows[guid]["asset"])
    report={"source":src.name,"sha256":DIGEST,"source_bytes":src.stat().st_size,"files":files}
    put(root, "manifest.json",(json.dumps(report,ensure_ascii=False,indent=2)+"\n").encode())
    meta=metadata(rows)
    put(root, "materials.json",(json.dumps(meta,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode())
    print("Slots",len(meta["slots"]),"humanoid entries",len(meta["human_mapping"]),"Unity skeleton entries",len(meta["unity_skeleton"]))
    print("Verified",len(files),"assets,",sum(k["bytes"] for k in files.values()),"bytes")



def joint_parents():
    """Common helper layout. Preserve parent-first order when creating Blender joints."""
    tree = {"RootNode": None}

    def chain(parent, names):
        for child in names.split():
            tree[child] = parent
            parent = child

    chain("RootNode", "b_pedestal b_pelvis b_spine_1 b_spine_2 b_spine_3")
    for prefix in ("b_r_", "b_l_"):
        chain("b_spine_3", " ".join(prefix + name for name in ("clav", "upperarm", "forearm", "hand")))
        for digit in ("index", "middle", "ring", "pinky", "thumb"):
            chain(prefix + "hand", " ".join(prefix + digit + "_" + n for n in ("1", "2", "3", "null")))
        for part in ("hand_null", "grip"):
            tree[prefix + part] = prefix + "hand"
        tree[prefix + "wrist_twist_fixup"] = prefix + "forearm"
        tree[prefix + "shoulder_twist_fixup"] = prefix + "upperarm"
    chain("b_spine_3", "b_neck_1 b_neck_2 b_head b_jaw")
    for n in ("b_r_lower_lip_corner", "b_l_lower_lip_corner", "b_jaw_null", "b_mouth_null"):
        tree[n] = "b_jaw"
    for prefix in ("b_l_", "b_r_"):
        for part in ("upper_eyelid", "eye"):
            chain("b_head", prefix + part + " " + prefix + part + "_null")
    for n in ("b_head_null", "b_r_brow_1", "b_l_brow_1", "b_r_upper_lip_corner", "b_l_upper_lip_corner"):
        tree[n] = "b_head"
    for prefix in ("b_r_", "b_l_"):
        chain("b_pelvis", " ".join(prefix + name for name in ("thigh", "calf", "foot", "toe")))
        for part in ("ball_contact_null", "toe_contact_null"):
            tree[prefix + part] = prefix + "toe"
        for part in ("foot_null", "heel_contact_null"):
            tree[prefix + part] = prefix + "foot"
    tree["b_cog_null"] = "b_pelvis"
    for n in ("b_aim_pitch", "b_aim_yaw", "b_utility", "motion_node"):
        tree[n] = "b_pedestal"
    check(len(tree) == 104, "Invalid helper layout")
    return tree


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--package", type=Path, required=True, help="Original 8464 Unity package, download #2")
    p.add_argument("--blender", default="blender", help="Blender 4.5 executable")
    p.add_argument("--out", type=Path, required=True, help="New directory outside this checkout")
    p.add_argument("--reference", type=Path, help="Optional, already decoded static n_sjureido_female_lv1.anim")
    args = p.parse_args()
    if not __debug__:
        p.error("Use Python without -O to keep mesh validation enabled.")
    try:
        import numpy as np
    except ImportError:
        p.error("Install NumPy in the Python environment running build.py.")
    blender = shutil.which(args.blender)
    if not blender:
        p.error("Set --blender to the path of the Blender 4.5 executable.")
    package = args.package.resolve(strict=True)
    if package.stat().st_size != 68735497 or sha(package.read_bytes()) != DIGEST:
        p.error("Use the unmodified second package from item 8464. Verify its SHA-256 in README.md.")
    root = args.out.resolve()
    if root.exists():
        p.error("Choose a new --out directory. Existing files are never replaced.")
    reference = []
    if args.reference:
        path = args.reference.resolve(strict=True)
        if path.stat().st_size != 21616 or sha(path.read_bytes()) != "f8eefde10a78ebba29fb02062cafc3583668dc4297e350faa91f008e8dc76f65":
            p.error("Unknown static reference. Omit --reference for the standalone alignment.")
        reference = [str(path)]
    source = root / "source"
    rig = root / "rig"
    root.mkdir(parents=True)
    for folder in (source, rig, root / "headers"):
        folder.mkdir()
    unpack(package, source)
    (root / "tps_parents.json").write_text(json.dumps(joint_parents(), indent=2), encoding="utf8")
    env = {**os.environ, "OSIRIS_BUILD_ROOT": str(root), "PYTHONDONTWRITEBYTECODE": "1"}
    sys.stdout.flush()
    runner = [str(Path(blender).resolve()), "--background", "--factory-startup", "-noaudio",
              "--disable-autoexec", "--python-exit-code", "1", "--python", str(HERE / "blender_rig.py")]
    subprocess.run(runner, check=True, env=env)
    for file, inputs in (("fit.py", reference), ("fire_mesh.py", [])):
        subprocess.run([sys.executable, "-E", "-B", str(HERE / file), *inputs], check=True, env=env)
    arrays = np.load(rig / "tps_pose.npy", allow_pickle=False)
    check(arrays.shape == (143, 4, 4) and np.isfinite(arrays).all(), "Unexpected pose")
    hdr = struct.unpack_from("<4I", (rig / "actor.dat").read_bytes())
    check(hdr == (0x38534F4D, 24277, 113319, 68), "Unexpected vertex count or layout")
    items = ["actor.dat", "fire_mesh.dat", "atlas.rgba", "normal.rgba", "emission.rgba", "ao.rgba"]
    hashes = {n: sha((rig / n).read_bytes()) for n in items}
    check(all((rig / n).stat().st_size == 2048 ** 2 * 4 for n in items[2:]), "Unexpected texture size")
    report = {"alignment": "reference" if reference else "standalone", "package_sha256": DIGEST,
              "numpy": np.__version__, "rig_sha256": hashes}
    (root / "build.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(f"Verified {report['alignment']} model in {rig}")


if __name__ == "__main__":
    main()
