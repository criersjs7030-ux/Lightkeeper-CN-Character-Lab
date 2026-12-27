"""Start a separate Colossus Wolf session with a user-supplied CN client and test save."""
import argparse
import ctypes
from shutil import copyfile
import msvcrt
import os
from pathlib import Path
import socket
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[3]
TEST = Path(__file__).resolve().parent
LOADER = ROOT / "build/loader/drloader.exe"
PY = ROOT / "toolchain/py314/python.exe"
SSL = ROOT / "toolchain/portable/ucrt64/bin/openssl.exe"
OUTPUT = TEST / "runtime"
FLAG = subprocess.CREATE_NO_WINDOW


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--range", action="store_true", help="two practice targets (default)")
    group.add_argument("--boss", action="store_true", help="M10 stage-two encounter only")
    options = parser.parse_args()
    os.chdir(TEST)
    OUTPUT.mkdir(exist_ok=True)
    lock = (OUTPUT / "launcher.lock").open("a+b")
    lock.seek(0)
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        raise RuntimeError("The Colossus profile is already running. Close its window first.") from None
    required = (LOADER, PY, SSL, ROOT/"toolchain/openssl.cnf", TEST/"server/drserver.py",
                ROOT/"dump/apk/base.apk", ROOT/"dump/apk/lib/x86_64/libGame.so",
                ROOT/"dump/apk/lib/x86_64/libNgSocialNet.so",
                ROOT/"dump/data/com.netease.g108na/files/LocalData/Patch/Patch.mpk")
    for f in required:
        if not f.is_file():
            raise FileNotFoundError("Missing " + str(f))
    port = next((p for p in range(47000, 47050) if check_port(p, socket.SOCK_STREAM)
                 and check_port(p, socket.SOCK_DGRAM)), None)
    if port is None:
        raise RuntimeError("No free local port.")
    env = {k:v for k,v in os.environ.items() if not k.startswith("DRGATE_")}
    env["PYTHONUTF8"] = "1"
    env["PATH"] = str(SSL.parent) + os.pathsep + env.get("PATH", "")
    env["OPENSSL_CONF"] = r"..\..\..\toolchain\openssl.cnf"
    env.update(DRGATE_PROLOGUE="0", DRGATE_RELIQUARY="30801")
    if options.boss:
        env.update(DRGATE_RED_BOSS="1", DRGATE_SPACENO="6029", DRGATE_SPAWN="-323.025208,-1.427247,1122.186401")
    else:
        env.update(DRGATE_RED_RANGE="1", DRGATE_SPACENO="100201", DRGATE_SPAWN="-665.5,3.85,301.0")
    save = OUTPUT / ("boss.json" if options.boss else "training.json")
    if not save.exists():
        copyfile(TEST / "restore/probe.json", save)
    env["DRGATE_DB"] = str(save)
    with (OUTPUT/"server.out.txt").open("wb") as so, (OUTPUT/"client.out.txt").open("wb") as co:
        server = subprocess.Popen([str(PY), "-I", "-B", "-X", "utf8", "server/drserver.py", "--port", str(port)],
                                  env=env, stdin=subprocess.DEVNULL, stdout=so, stderr=subprocess.STDOUT,
                                  creationflags=FLAG)
        try:
            deadline = time.monotonic() + 30
            while True:
                if server.poll() is not None:
                    raise RuntimeError(r"Server startup failed. See runtime\server.out.txt.")
                if not check_port(port, socket.SOCK_DGRAM) and not check_port(port, socket.SOCK_STREAM):
                    break
                if time.monotonic() > deadline:
                    raise RuntimeError("Local server startup timed out.")
                time.sleep(0.2)
            cmd = [str(LOADER), "--lib-dir", r"..\..\..\dump\apk\lib\x86_64", "--data-root", "runtime",
                   "--dump-root", r"..\..\..\dump", "--apk", r"..\..\..\dump\apk\base.apk", "--server", str(port),
                   "--run-seconds", "0", "--mouse"]
            with subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=co, stderr=subprocess.STDOUT,
                                  creationflags=FLAG) as client:
                code = client.wait()
            if code != 0:
                raise RuntimeError(f"Client exited with code {code}. See runtime\\drloader.log.")
        finally:
            if server.poll() is None:
                server.terminate()
            server.wait(timeout=10)
            lock.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        if sys.stdout is None:
            ctypes.windll.user32.MessageBoxW(0, str(error), "Project Lightkeeper", 0x10)
            sys.exit(1)
        raise
