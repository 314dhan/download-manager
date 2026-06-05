"""
VDM Native Messaging Host
Chrome/Edge launches this via the registered native host manifest.
Reads one message from stdin, forwards URL to running VDM via TCP,
or launches VDM directly if it isn't running.
"""
import sys
import json
import struct
import socket
import subprocess
import os

LOCK_PORT = 59871


def read_message():
    raw_len = sys.stdin.buffer.read(4)
    if not raw_len or len(raw_len) < 4:
        return None
    msg_len = struct.unpack('<I', raw_len)[0]
    raw_msg = sys.stdin.buffer.read(msg_len)
    return json.loads(raw_msg.decode('utf-8'))


def send_message(msg: dict) -> None:
    encoded = json.dumps(msg).encode('utf-8')
    sys.stdout.buffer.write(struct.pack('<I', len(encoded)))
    sys.stdout.buffer.write(encoded)
    sys.stdout.buffer.flush()


def try_forward_to_running(url: str, dl_type: str) -> bool:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(1.0)
        s.connect(("127.0.0.1", LOCK_PORT))
        s.sendall(json.dumps({"url": url, "type": dl_type}).encode())
        s.close()
        return True
    except Exception:
        return False


def launch_vdm(url: str, dl_type: str) -> None:
    app_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.py")
    subprocess.Popen(
        [sys.executable, app_path, "--url", url, "--type", dl_type],
        creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
    )


if __name__ == "__main__":
    msg = read_message()
    if not msg:
        send_message({"status": "error", "message": "empty message"})
        sys.exit(0)

    url = msg.get("url", "")
    dl_type = msg.get("type", "auto")

    if not url:
        send_message({"status": "error", "message": "no url"})
        sys.exit(0)

    if try_forward_to_running(url, dl_type):
        send_message({"status": "ok", "message": "forwarded"})
    else:
        launch_vdm(url, dl_type)
        send_message({"status": "ok", "message": "launched"})
