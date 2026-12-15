import json
import queue
import socket
import threading


class Connection:
    """行分隔 JSON 的长连接封装：后台线程收包，主线程发包。"""

    def __init__(self, sock):
        self.sock = sock
        self.rx = queue.Queue()
        self.alive = True
        self._t = threading.Thread(target=self._reader, daemon=True)
        self._t.start()

    def _reader(self):
        buf = b""
        try:
            while self.alive:
                data = self.sock.recv(4096)
                if not data:
                    break
                buf += data
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        self.rx.put(json.loads(line.decode("utf-8")))
                    except Exception:
                        continue
        except OSError:
            pass
        self.alive = False
        self.rx.put(None)   # 哨兵：连接断开

    def send(self, obj):
        if not self.alive:
            return False
        try:
            self.sock.sendall((json.dumps(obj) + "\n").encode("utf-8"))
            return True
        except OSError:
            self.alive = False
            return False

    def drain(self):
        items = []
        while True:
            try:
                items.append(self.rx.get_nowait())
            except queue.Empty:
                break
        return items

    def close(self):
        self.alive = False
        try:
            self.sock.close()
        except OSError:
            pass