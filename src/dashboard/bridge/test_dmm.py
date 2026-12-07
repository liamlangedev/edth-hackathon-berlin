#!/usr/bin/env python3
"""A small stand-in for a SAPIENT fusion node / DMM, to check what the bridge sends.

It accepts the nodes' TCP connections, answers each Registration with a RegistrationAck, decodes
every frame and checks it: Registration first, one stable UUID per connection, a timestamp, and
every field the official protos mark as mandatory / UUID / ULID. With --task it also sends a
MOVE_TO task to the first redeployable node and expects a TaskAck.

Run:  python3 test_dmm.py --port 5192 --duration 15 [--task]      (exit code 1 on any violation)
This is a test aid, not the Dstl test harness (which needs Windows, .NET 6 and PostgreSQL 12).
"""
import argparse
import socket
import sys
import threading
import time
import uuid

import sapient

DMM_ID = str(uuid.uuid4())


class Dmm:
    def __init__(self, port, send_task=False, quiet=False):
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind(("127.0.0.1", port))
        self.server.listen(32)
        self.port = self.server.getsockname()[1]
        self.send_task, self.quiet = send_task, quiet
        self.problems, self.nodes, self.counts, self.task_acks = [], {}, {}, []
        self.messages = []
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.task_sent = False
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        self.server.settimeout(0.3)
        while not self.stop.is_set():
            try:
                conn, _ = self.server.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            threading.Thread(target=self._serve, args=(conn,), daemon=True).start()

    def _problem(self, text):
        with self.lock:
            self.problems.append(text)
        if not self.quiet:
            print("VIOLATION:", text, flush=True)

    def _serve(self, conn):
        deframer, node_id, registered, name = sapient.Deframer(), None, False, "?"
        conn.settimeout(0.3)
        while not self.stop.is_set():
            try:
                data = conn.recv(65536)
            except socket.timeout:
                continue
            except OSError:
                break
            if not data:
                break
            try:
                msgs = deframer.feed(data)
            except Exception as err:   # not a decodable frame
                self._problem("%s: undecodable frame: %s" % (name, err))
                break
            for msg in msgs:
                kind = msg.WhichOneof("content")
                with self.lock:
                    self.messages.append(msg)
                    self.counts[kind] = self.counts.get(kind, 0) + 1
                for p in sapient.validate(msg):
                    self._problem("%s %s: %s" % (name, kind, p))
                if not msg.HasField("timestamp") or abs(msg.timestamp.ToSeconds() - time.time()) > 300:
                    self._problem("%s %s: timestamp missing or more than 5 min off" % (name, kind))
                if node_id is None:
                    node_id = msg.node_id
                elif msg.node_id != node_id:
                    self._problem("%s: node_id changed on one connection" % name)
                if kind == "registration":
                    name = msg.registration.short_name or msg.node_id[:8]
                    if registered:
                        self._problem("%s: second Registration on the same connection" % name)
                    registered = True
                    with self.lock:
                        self.nodes[msg.node_id] = msg.registration
                    ack = sapient.SapientMessage(node_id=DMM_ID, destination_id=msg.node_id)
                    ack.timestamp.CopyFrom(sapient.timestamp())
                    ack.registration_ack.acceptance = True
                    conn.sendall(sapient.frame(ack))
                    mobile = any(d.node_type == sapient.Registration.NODE_TYPE_MOBILE_NODE for d in msg.registration.node_definition)
                    if self.send_task and mobile and not self.task_sent:
                        self.task_sent = True
                        threading.Timer(1.5, self._task, args=(conn, msg.node_id)).start()
                elif not registered:
                    self._problem("%s: %s before Registration" % (name, kind))
                if kind == "task_ack":
                    with self.lock:
                        self.task_acks.append(msg.task_ack)
                if kind == "alert":
                    ack = sapient.SapientMessage(node_id=DMM_ID, destination_id=msg.node_id)
                    ack.timestamp.CopyFrom(sapient.timestamp())
                    ack.alert_ack.alert_id = msg.alert.alert_id
                    ack.alert_ack.alert_ack_status = 1   # ALERT_ACK_STATUS_ACCEPTED
                    conn.sendall(sapient.frame(ack))
                if not self.quiet:
                    print("%-10s %-16s %4d bytes" % (name, kind, msg.ByteSize()), flush=True)
        conn.close()

    def _task(self, conn, node_id):
        task = sapient.SapientMessage(node_id=DMM_ID, destination_id=node_id)
        task.timestamp.CopyFrom(sapient.timestamp())
        task.task.task_id = sapient.ulid()
        task.task.task_name = "Move to cover the gap"
        task.task.control = sapient.Task.CONTROL_START
        loc = task.task.command.move_to.locations.add(x=13.10, y=52.05)
        loc.coordinate_system, loc.datum = sapient.LATLNG, sapient.WGS84
        problems = sapient.validate(task)
        if problems:
            self._problem("test DMM built an invalid task: %s" % problems)
        try:
            conn.sendall(sapient.frame(task))
        except OSError:
            pass

    def close(self):
        self.stop.set()
        self.server.close()


def main():
    ap = argparse.ArgumentParser(description="Minimal SAPIENT fusion-node stand-in for testing the bridge")
    ap.add_argument("--port", type=int, default=5192)
    ap.add_argument("--duration", type=float, default=15.0, help="seconds to listen before reporting")
    ap.add_argument("--task", action="store_true", help="send a MOVE_TO task to the first redeployable node")
    args = ap.parse_args()
    dmm = Dmm(args.port, send_task=args.task)
    print("test DMM listening on 127.0.0.1:%d for %.0f s" % (dmm.port, args.duration), flush=True)
    time.sleep(args.duration)
    dmm.close()
    print("\nnodes registered: %d" % len(dmm.nodes))
    for nid, reg in dmm.nodes.items():
        print("  %s  %-10s %s" % (nid, reg.short_name, ", ".join(sapient.Registration.NodeType.Name(d.node_type) for d in reg.node_definition)))
    print("messages: %s" % ", ".join("%s=%d" % kv for kv in sorted(dmm.counts.items())))
    if args.task:
        print("task acks: %s" % [sapient.TaskAck.TaskStatus.Name(a.task_status) for a in dmm.task_acks])
        if not dmm.task_acks:
            dmm.problems.append("no TaskAck received for the task that was sent")
    print("violations: %d" % len(dmm.problems))
    for p in dmm.problems[:20]:
        print("  " + p)
    return 1 if dmm.problems or not dmm.nodes else 0


if __name__ == "__main__":
    sys.exit(main())
