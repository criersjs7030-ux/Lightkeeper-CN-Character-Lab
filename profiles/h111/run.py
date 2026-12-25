"""CN h111 diagnostic profile. Use only the isolated profile and the installed CN client."""
import ctypes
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
    os.chdir(TEST)
    OUTPUT.mkdir(exist_ok=True)
    lock = (OUTPUT / "launcher.lock").open("a+b")
    lock.seek(0)
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        raise RuntimeError("本机版已在运行，请先关闭原窗口。") from None
    required = (LOADER, PY, SSL, ROOT/"toolchain/openssl.cnf", TEST/"server/drserver.py",
                ROOT/"dump/apk/base.apk", ROOT/"dump/apk/lib/x86_64/libGame.so",
                ROOT/"dump/apk/lib/x86_64/libNgSocialNet.so",
                ROOT/"dump/data/com.netease.g108na/files/LocalData/Patch/Patch.mpk")
    for f in required:
        if not f.is_file():
            raise FileNotFoundError("找不到 " + str(f))
    port = next((p for p in range(47000, 47050) if check_port(p, socket.SOCK_STREAM)
                 and check_port(p, socket.SOCK_DGRAM)), None)
    if port is None:
        raise RuntimeError("没有可用的本地端口。")
    env = {k:v for k,v in os.environ.items() if not k.startswith("DRGATE_")}
    env["PATH"] = str(SSL.parent) + os.pathsep + env.get("PATH", "")
    env["OPENSSL_CONF"] = r"..\..\..\toolchain\openssl.cnf"
    args = sys.argv[1:]
    verification = "--verify111" in args
    if verification:
        args.remove("--verify111")
    if "--levels" in args:
        args.remove("--levels")
        env["DRGATE_LEVELS"] = "1"
    if not (OUTPUT / "probe.json").is_file():
        raise FileNotFoundError("找不到技能试验专用存档 probe.json。")
    env["DRGATE_DB"] = str(OUTPUT / "probe.json")
    if "--reference114" in args:
        args.remove("--reference114")
        env["DRGATE_RELIQUARY"] = "114"
        env["DRGATE_DB"] = str(OUTPUT / "reference114.json")
    elif "--active111" in args:
        args.remove("--active111")
        env["DRGATE_RELIQUARY"] = "111"
    else:
        if "--control" in args:
            args.remove("--control")
        env["DRGATE_RELIQUARY"] = "308"
    practice = "--range111" in args
    if practice:
        args.remove("--range111")
        env["DRGATE_ANTONIO_RANGE"] = "1"
        if not verification:
            from shutil import copyfile
            training = OUTPUT / "training.json"
            if not training.exists():
                copyfile(TEST / "restore/probe.json", training)
            env["DRGATE_DB"] = str(training)
    env["DRGATE_SPACENO"] = "100201"
    env["DRGATE_SPAWN"] = "-665.5,3.85,301.0" if verification or practice else "-576.21,25.46,276.01"
    if verification:
        from shutil import copyfile
        trial = OUTPUT / "verify111.json"
        copyfile(TEST / "restore/probe.json", trial)
        env["DRGATE_DB"] = str(trial)
        env["DRGATE_LOG_ARG"] = "1900"
    if "--check-skill" in args:
        args.remove("--check-skill")
        env["DRGATE_LOG_ARG"] = "380"
    with (OUTPUT/"server.out.txt").open("wb") as so, (OUTPUT/"client.out.txt").open("wb") as co:
        server = subprocess.Popen([str(PY), "-I", "-B", "server/drserver.py", "--port", str(port)],
                                  env=env, stdin=subprocess.DEVNULL, stdout=so, stderr=subprocess.STDOUT,
                                  creationflags=FLAG)
        try:
            deadline = time.monotonic() + 30
            while True:
                if server.poll() is not None:
                    raise RuntimeError(r"服务端启动失败，请查看 runtime\server.out.txt。")
                if not check_port(port, socket.SOCK_DGRAM) and not check_port(port, socket.SOCK_STREAM):
                    break
                if time.monotonic() > deadline:
                    raise RuntimeError("本地服务启动超时。")
                time.sleep(0.2)
            cmd = [str(LOADER), "--lib-dir", r"..\..\..\dump\apk\lib\x86_64", "--data-root", "runtime",
                   "--dump-root", r"..\..\..\dump", "--apk", r"..\..\..\dump\apk\base.apk", "--server", str(port),
                   "--run-seconds", "123" if verification else "0"]
            if "--touch-keys" not in args:
                cmd.append("--mouse")
            result = subprocess.run(cmd+args, stdin=subprocess.DEVNULL, stdout=co, stderr=subprocess.STDOUT,
                                    creationflags=FLAG)
            if result.returncode != 0:
                raise RuntimeError(f"游戏已关闭，退出码 {result.returncode}。请查看 runtime\\drloader.log。")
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
