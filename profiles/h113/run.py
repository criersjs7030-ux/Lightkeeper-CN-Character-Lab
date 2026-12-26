"""CN h113 diagnostic profile. Use only the isolated profile and the installed CN client."""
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


def parse(argv=None):
    parser = argparse.ArgumentParser(description="Isolated CN Osiris practice profile")
    parser.add_argument("--range113", action="store_true", help="Use the practice range")
    parser.add_argument("--graphics113", action="store_true",
                        help="Use the optional local h113 renderer and rig in this profile")
    tips = parser.add_mutually_exclusive_group()
    tips.add_argument("--tips", choices=("en", "zh", "off"), default="en",
                      help="Osiris combat prompts (default: en)")
    tips.add_argument("--quiet-tips", dest="tips", action="store_const", const="off",
                      help="Hide Osiris combat prompts and keep damage numbers")
    parser.add_argument("--verify113", action="store_true", help="Reset and use the isolated verification save")
    parser.add_argument("--active113", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--seconds", type=int, help="Session length in seconds, 0 for unlimited")
    parser.add_argument("--levels", action="store_true")
    parser.add_argument("--check-skill", action="store_true")
    options, args = parser.parse_known_args(argv)
    if options.seconds is not None and options.seconds < 0:
        parser.error("--seconds must be nonnegative")
    return options, args


def main():
    options, args = parse()
    os.chdir(TEST)
    OUTPUT.mkdir(exist_ok=True)
    lock = (OUTPUT / "launcher.lock").open("a+b")
    lock.seek(0)
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        raise RuntimeError("Close the existing Osiris session before starting another one.") from None
    loader = TEST / "drloader-h113.exe" if options.graphics113 else LOADER
    required = (loader, PY, SSL, ROOT/"toolchain/openssl.cnf", TEST/"server/drserver.py",
                ROOT/"dump/apk/base.apk", ROOT/"dump/apk/lib/x86_64/libGame.so",
                ROOT/"dump/apk/lib/x86_64/libNgSocialNet.so",
                ROOT/"dump/data/com.netease.g108na/files/LocalData/Patch/Patch.mpk")
    if options.graphics113:
        required += tuple(TEST / "rig" / name for name in
                          ("actor.dat", "atlas.rgba", "normal.rgba", "emission.rgba", "fire_mesh.dat"))
    for f in required:
        if not f.is_file():
            raise FileNotFoundError("Missing file " + str(f))
    port = next((p for p in range(47000, 47050) if check_port(p, socket.SOCK_STREAM)
                 and check_port(p, socket.SOCK_DGRAM)), None)
    if port is None:
        raise RuntimeError("No local port is available.")
    env = {k:v for k,v in os.environ.items() if not k.startswith("DRGATE_")}
    env["PATH"] = str(SSL.parent) + os.pathsep + env.get("PATH", "")
    env["OPENSSL_CONF"] = r"..\..\..\toolchain\openssl.cnf"
    seconds = options.seconds if options.seconds is not None else (180 if options.verify113 else 0)
    if options.levels:
        env["DRGATE_LEVELS"] = "1"
    env["DRGATE_RELIQUARY"] = "113"
    env["DRGATE_OSIRIS_TIPS"] = options.tips
    client_env = {k: v for k, v in os.environ.items() if k != "DRGATE_H113_RENDER"}
    marker = OUTPUT / "portrait.owner"
    if options.graphics113:
        client_env["DRGATE_H113_RENDER"] = "1"
        # A roster server chooses the owner on login. The single-character
        # practice profile always starts with Osiris.
        marker.write_text("" if env.get("DRGATE_OSIRIS_OWNER") else "h113", encoding="ascii")
    panel = TEST / "Relic113.exe"
    menu = OUTPUT / "relic113.menu"
    menu.write_text("closed", encoding="utf-8")
    env["DRGATE_OSIRIS_MENU"] = str(menu)
    env["DRGATE_SPACENO"] = "100201"
    env["DRGATE_SPAWN"] = "-665.5,3.85,301.0" if options.range113 else "-576.21,25.46,276.01"
    if options.range113:
        env["DRGATE_OSIRIS_RANGE"] = "1"
    save = OUTPUT / ("training.json" if options.range113 else "probe.json")
    if options.verify113:
        save = OUTPUT / "verify113.json"
        env["DRGATE_LOG_ARG"] = "1900"
    elif options.check_skill:
        env["DRGATE_LOG_ARG"] = "380"
    if options.verify113 or not save.exists():
        copyfile(TEST / "restore/probe.json", save)
    env["DRGATE_DB"] = str(save)
    with (OUTPUT/"server.out.txt").open("wb") as so, (OUTPUT/"client.out.txt").open("wb") as co:
        server = subprocess.Popen([str(PY), "-I", "-B", "server/drserver.py", "--port", str(port)],
                                  env=env, stdin=subprocess.DEVNULL, stdout=so, stderr=subprocess.STDOUT,
                                  creationflags=FLAG)
        try:
            deadline = time.monotonic() + 30
            while True:
                if server.poll() is not None:
                    raise RuntimeError(r"Server startup failed. Check runtime\server.out.txt.")
                if not check_port(port, socket.SOCK_DGRAM) and not check_port(port, socket.SOCK_STREAM):
                    break
                if time.monotonic() > deadline:
                    raise RuntimeError("The local server timed out during startup.")
                time.sleep(0.2)
            cmd = [str(loader), "--lib-dir", r"..\..\..\dump\apk\lib\x86_64", "--data-root", "runtime",
                   "--dump-root", r"..\..\..\dump", "--apk", r"..\..\..\dump\apk\base.apk", "--server", str(port),
                   "--run-seconds", str(seconds)]
            if "--touch-keys" not in args and "--mouse" not in args:
                cmd.append("--mouse")
            with subprocess.Popen(cmd+args, env=client_env, stdin=subprocess.DEVNULL, stdout=co, stderr=subprocess.STDOUT,
                                  creationflags=FLAG) as client:
                view = None
                if panel.is_file() and (TEST / 'relic113.json').is_file():
                    try:
                        view = subprocess.Popen([str(panel), str(client.pid)], stdin=subprocess.DEVNULL,
                                                stdout=co, stderr=subprocess.STDOUT, creationflags=FLAG)
                    except OSError as exc:
                        print(f'Could not start the relic panel. {exc}', file=sys.stderr)
                code = client.wait()
                if view:
                    try:
                        view.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        view.terminate()
                        view.wait(timeout=3)
            if code != 0:
                raise RuntimeError(f"Game exited with code {code}. Check runtime\\drloader.log.")
        finally:
            if server.poll() is None:
                server.terminate()
            server.wait(timeout=10)
            if options.graphics113 or env.get("DRGATE_OSIRIS_OWNER"):
                marker.write_text("", encoding="ascii")
            lock.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        if sys.stdout is None:
            ctypes.windll.user32.MessageBoxW(0, str(error), "Project Lightkeeper", 0x10)
            sys.exit(1)
        raise
