"""Launch the isolated Windows V12 range with the native star and the PC renderer."""
import argparse
import msvcrt
import os
from pathlib import Path
import socket
import stat
import subprocess
import time

HERE = Path(__file__).resolve().parent
RUNTIME = HERE / "runtime"
SAVE = RUNTIME / "training.json"
LOADER = HERE / "portrait12.exe"
HIDDEN = subprocess.CREATE_NO_WINDOW


def local(path):
    """Never write through a shared file or a redirected practice directory."""
    if not path.is_relative_to(HERE) or path.resolve() != path:
        raise ValueError(f"Expected an independent path inside this profile: {path}")
    for item in (path, *path.parents):
        if item == HERE:
            break
        if item.exists() or item.is_symlink():
            info = item.lstat()
            if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT or (
                    item.is_file() and info.st_nlink != 1):
                raise ValueError(f"Expected an independent local copy: {item}")
    return path


def check(root):
    if root == HERE or root.is_relative_to(HERE):
        raise ValueError("Point --root at the separate CN environment with dump/ and toolchain/")
    for name in ("launcher.lock", "server.out.txt", "client.out.txt", "server.log", "drloader.log",
                 "portrait.owner", "portrait.levels", "training.json", "training.json.tmp"):
        local(RUNTIME / name)
    required = [local(LOADER), local(HERE / "seed.py"), local(HERE / "server9/drserver.py"),
                local(HERE / "server9/panel10.py"), local(HERE / "osiris_avatar.png"),
                RUNTIME / "tables/RoleData.json",
                RUNTIME / "tables/ReliquaryData.json", RUNTIME / "tables/SkillLite/SkillInfo.json",
                root / "toolchain/py314/python.exe", root / "toolchain/portable/ucrt64/bin/openssl.exe",
                root / "toolchain/openssl.cnf", root / "dump/apk/base.apk",
                root / "dump/apk/lib/x86_64/libGame.so", root / "dump/apk/lib/x86_64/libNgSocialNet.so",
                root / "dump/data/com.netease.g108na/files/LocalData/Patch/Patch.mpk"]
    if not SAVE.exists():
        required.append(local(HERE / "restore/probe.json"))
    for file in ("actor.dat", "atlas.rgba", "normal.rgba", "emission.rgba", "fire_mesh.dat"):
        required.append(HERE / "rig" / file)
    missing = [str(f) for f in required if not f.is_file()]
    if missing:
        raise FileNotFoundError("Missing V12 inputs\n" + "\n".join(missing))
    if b"fitQA: hidden at creation" in LOADER.read_bytes():
        raise ValueError("Install the manual V12 renderer")


def free(port, kind):
    with socket.socket(socket.AF_INET, kind) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError as exc:
            if exc.winerror in (10013, 10048):
                return False
            raise
    return True


def launch(opt, root):
    python = [str(root / "toolchain/py314/python.exe"), "-I", "-B", "-X", "utf8"]
    env = {k: v for k, v in os.environ.items() if not k.startswith("DRGATE_")}
    env.update(PYTHONUTF8="1", DRGATE_PROLOGUE="0", DRGATE_SPACENO="100201",
               DRGATE_SPAWN="-665.5,3.85,301.0", DRGATE_OSIRIS_RANGE="1",
               DRGATE_OSIRIS_TIPS=opt.tips, TAN_CASE="panel10", DRGATE_DB=str(SAVE),
               DRGATE_V12_DUMP=str(root / "dump"),
               OPENSSL_CONF=str(root / "toolchain/openssl.cnf"))
    env["PATH"] = str(root / "toolchain/portable/ucrt64/bin") + os.pathsep + env.get("PATH", "")
    port = next((p for p in range(47000, 47050) if free(p, socket.SOCK_STREAM) and free(p, socket.SOCK_DGRAM)), None)
    if port is None:
        raise RuntimeError("No available local port")
    if not SAVE.exists():
        subprocess.run([*python, "seed.py"], cwd=HERE, env=env, check=True, creationflags=HIDDEN)
    local(SAVE)
    dump = os.path.relpath(root / "dump", HERE) if root.drive == HERE.drive else str(root / "dump")
    args = [str(LOADER), "--lib-dir", os.path.join(dump, "apk", "lib", "x86_64"),
            "--data-root", "runtime", "--dump-root", dump, "--apk", os.path.join(dump, "apk", "base.apk"),
            "--server", str(port), "--run-seconds", "0", "--mouse", "--width", str(opt.width),
            "--height", str(opt.height), "--fit-window", "--draw-size", opt.draw]
    with (RUNTIME / "server.out.txt").open("wb") as so, (RUNTIME / "client.out.txt").open("wb") as co:
        server = subprocess.Popen([*python, "server9/drserver.py", "--port", str(port)], env=env, cwd=HERE,
                                  stdin=subprocess.DEVNULL, stdout=so, stderr=subprocess.STDOUT, creationflags=HIDDEN)
        try:
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                if server.poll() is not None:
                    raise RuntimeError("Server stopped. See runtime/server.out.txt")
                if not free(port, socket.SOCK_DGRAM) and not free(port, socket.SOCK_STREAM):
                    break
                time.sleep(.2)
            else:
                raise TimeoutError("V12 practice server did not start")
            with subprocess.Popen(args, env=env, cwd=HERE, stdin=subprocess.DEVNULL,
                                  stdout=co, stderr=subprocess.STDOUT, creationflags=HIDDEN) as client:
                if client.wait():
                    raise RuntimeError("V12 renderer stopped. See runtime/client.out.txt")
        finally:
            if server.poll() is None:
                server.terminate()
            server.wait(timeout=10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Working CN root with dump and toolchain")
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--draw", choices=("1280x720", "1600x900", "1920x1080"), default="1920x1080")
    parser.add_argument("--tips", choices=("en", "zh", "off"), default="en")
    parser.add_argument("--check", action="store_true", help="Check local paths only. No launch or save creation.")
    opt = parser.parse_args()
    if not (320 <= opt.width <= 7680 and 180 <= opt.height <= 4320):
        parser.error("Choose a window between 320x180 and 7680x4320")
    root = opt.root.resolve()
    check(root)
    if opt.check:
        print("V12 input paths ready. No client or server started.")
        return
    with (RUNTIME / "launcher.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise RuntimeError("This V12 profile is already running") from None
        launch(opt, root)


if __name__ == "__main__":
    main()
