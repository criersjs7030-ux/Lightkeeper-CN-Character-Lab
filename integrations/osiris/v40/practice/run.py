"""Run the CN V40 practice profile with your compatible local host."""
import argparse
import stat
import os
from pathlib import Path
import socket
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from seed import location, single
FLAG = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def check_port(port, kind):
    with socket.socket(socket.AF_INET, kind) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            s.bind(("127.0.0.1", port))
        except OSError as e:
            if e.winerror in (10013, 10048):
                return False
            raise
    return True


def private(TEST, path):
    if not path.is_relative_to(TEST) or path.resolve()!=path:
        raise ValueError("Redirected profile path.")
    for item in (path, *path.parents):
        if item == TEST:
            break
        if item.exists():
            info = item.lstat()
            if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT or (item.is_file() and info.st_nlink != 1):
                raise ValueError("Expected independent local files.")


def parse(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    parser.add_argument("--lang", choices=("en", "cn"), default="en")
    parser.add_argument("--check", action="store_true", help="Check the installation without launching")
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--draw", choices=("1280x720","1600x900","1920x1080","auto"), default="1920x1080")
    parser.add_argument("--growth", action="store_true", help="Use the separate progression profile")
    options = parser.parse_args(argv)
    if not (320 <= options.width <= 7680 and 180 <= options.height <= 4320):
        parser.error("Window dimensions out of range")
    return options


def launch_data(options):
    TEST = Path(os.path.abspath(options.profile))
    save = single(location(TEST, options.growth))
    ROOT = TEST.parents[2]
    SSL = ROOT / "toolchain/portable/ucrt64/bin/openssl.exe"
    env = {k:v for k,v in os.environ.items() if not k.startswith(("DRGATE_", "H113_"))}
    env.update(H113_TALENTS40="1", H113_TALENTS39="0", H113_TALENTS38="0", H113_LANG=options.lang)
    env.update(PYTHONUTF8="1", DRGATE_PROLOGUE="0",
               DRGATE_SPACENO="9982", OPENSSL_CONF=str(ROOT/"toolchain/openssl.cnf"))
    env["PATH"] = str(SSL.parent) + os.pathsep + env.get("PATH", "")
    env["DRGATE_SPAWN"] = "-25.5,-10.8,-74.6"
    env["DRGATE_OSIRIS_RANGE"] = "1"
    env["DRGATE_OSIRIS"] = "1"
    env["DRGATE_NATIVE16_UI"] = "1"
    env["H113_VARIANT"]="growth" if options.growth else "full"
    args = ["--mouse", "--width", str(options.width), "--height", str(options.height)]
    args += ["--fit-window"]
    if options.draw != "auto":
        args += ["--draw-size", options.draw]
    env["TAN_CASE"] = "panel10"
    env["DRGATE_DB"] = str(save)
    return env, args, save


def main():
    options = parse()
    env, args, save = launch_data(options)
    TEST = Path(os.path.abspath(options.profile))
    ROOT = TEST.parents[2]
    OUTPUT = TEST / "runtime"
    RIG = TEST.parent / "model_v8/rig"
    PY = ROOT / "toolchain/py314/python.exe"
    SSL = ROOT / "toolchain/portable/ucrt64/bin/openssl.exe"
    loader = TEST / "hand31.exe"
    for name in ("launcher.lock","server.out.txt","client.out.txt","server.log","drloader.log","portrait.owner","portrait.levels",save.name,save.name+".tmp"):
        private(TEST, OUTPUT/name)
    private(TEST, TEST/"server_hand23/drserver.py")
    private(TEST, loader)
    for key in ("portrait.motion","portrait.motion-new","body16.slot","camera18.form","gesture23.bin","wing23.bin","range23.bin","dawn23.bin","route28.bin","eye29.intent","pose40.bin","editor.intent","editor.applied"):
        private(TEST, OUTPUT/key)
    required = (loader, RIG/"actor.dat", RIG/"atlas.rgba", RIG/"emission.rgba", RIG/"normal.rgba",
                PY, SSL, ROOT/"toolchain/openssl.cnf", TEST/"server_hand23/drserver.py",
                ROOT/"dump/apk/base.apk", ROOT/"dump/apk/lib/x86_64/libGame.so",
                ROOT/"dump/apk/lib/x86_64/libNgSocialNet.so",
                ROOT/"dump/data/com.netease.g108na/files/LocalData/Patch/Patch.mpk")
    required += tuple(TEST / "server_hand23" / name for name in
                      ("hotfix.py","TrainingGround.json","relic35.py","motion40.py","relic_en40.py",
                       "tips_en40.py","hud_en40.py"))
    required += (RIG / "fire_mesh.dat",TEST/"avatar148.bc7",TEST/"avatar60.bc7")
    required += (TEST.parent/"native16/hd/full8192.bin",TEST.parent/"native16/hands/gloves.dat")
    studio = TEST.parent/"native16/suite23/studio20.dat"
    for f in (*required, studio):
        if not f.is_file():
            raise FileNotFoundError(f)
    for path, size in zip(required[-2:], (310712196,2671964)):
        if path.stat().st_size != size:
            raise ValueError(f"Unexpected model data length in {path.name}")
    if b"fitQA: hidden at creation" in loader.read_bytes() or not studio.stat().st_size:
        raise RuntimeError("Check the manual renderer and studio mesh")
    if options.check:
        print("Prerequisite files found for", save.name, "language", options.lang)
        return
    import msvcrt
    os.chdir(TEST)
    lock = (OUTPUT / "launcher.lock").open("a+b")
    lock.seek(0)
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        raise RuntimeError("Another practice session is active.") from None
    port = next((p for p in range(47000, 47050) if check_port(p, socket.SOCK_STREAM)
                 and check_port(p, socket.SOCK_DGRAM)), None)
    if port is None:
        raise RuntimeError("No local port available.")
    for filename in ("editor.intent","editor.applied"):
        private(TEST, OUTPUT/filename)
        (OUTPUT/filename).write_bytes(b"")
    # Invalidate the previous session's volatile display state under the profile lock.
    (OUTPUT/"body16.slot").write_bytes(b"BS16"+bytes(8))
    (OUTPUT/"portrait.motion").write_bytes(bytes(12))
    (OUTPUT/"gesture23.bin").write_bytes(bytes(40))
    (OUTPUT/"range23.bin").write_bytes(bytes(8))
    (OUTPUT/"wing23.bin").write_bytes(bytes(1304))
    (OUTPUT/"dawn23.bin").write_bytes(bytes(16))
    (OUTPUT/"route28.bin").write_bytes(bytes(32))
    (OUTPUT/"eye29.intent").write_bytes(bytes(32))
    (OUTPUT/"pose40.bin").write_bytes(bytes(16))
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 4
    with (OUTPUT/"server.out.txt").open("wb") as so, (OUTPUT/"client.out.txt").open("wb") as co:
        server = subprocess.Popen([str(PY), "-I", "-B", "-X", "utf8", "server_hand23/drserver.py", "--port", str(port)],
                                  env=env, stdin=subprocess.DEVNULL, stdout=so, stderr=subprocess.STDOUT,
                                  creationflags=FLAG)
        try:
            deadline = time.monotonic() + 30
            while True:
                if server.poll() is not None:
                    raise RuntimeError(r"Server failed. See runtime\server.out.txt")
                if not check_port(port, socket.SOCK_DGRAM) and not check_port(port, socket.SOCK_STREAM):
                    break
                if time.monotonic() > deadline:
                    raise RuntimeError("Local server startup timed out.")
                time.sleep(0.2)
            cmd = [str(loader), "--lib-dir", r"..\..\..\dump\apk\lib\x86_64", "--data-root", "runtime",
                   "--dump-root", r"..\..\..\dump", "--apk", r"..\..\..\dump\apk\base.apk", "--server", str(port),
                   "--run-seconds", "0"]
            with subprocess.Popen(cmd+args, startupinfo=si, stdin=subprocess.DEVNULL, stdout=co, stderr=subprocess.STDOUT,
                                  creationflags=FLAG) as client:
                code = client.wait()
            if code != 0:
                raise RuntimeError(f"Client exited with code {code}. See runtime\\drloader.log。")
        finally:
            if server.poll() is None:
                server.terminate()
            server.wait(timeout=10)
            lock.close()


if __name__ == "__main__":
    main()
