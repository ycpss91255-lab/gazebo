import asyncio

import websockets


async def receive(socket):
    frame = await asyncio.wait_for(socket.recv(), 8)
    return frame.encode() if isinstance(frame, str) else frame


async def main():
    async with websockets.connect("ws://127.0.0.1:9002", max_size=8_000_000) as socket:
        await socket.send("protos,,,")
        schema = await receive(socket)
        assert b"message Scene" in schema and b"message Clock" in schema
        print(f"WebSocket protobuf schema: {len(schema)} bytes")

        await socket.send("scene,pendulum,,")
        op, topic, kind, payload = (await receive(socket)).split(b",", 3)
        assert (op, topic, kind) == (b"pub", b"scene", b"gz.msgs.Scene")
        assert b"pendulum" in payload and b"arm" in payload
        print(f"WebSocket pendulum scene: {len(payload)} protobuf bytes")

        await socket.send("sub,/clock,,")
        samples = []
        for _ in range(3):
            op, topic, kind, payload = (await receive(socket)).split(b",", 3)
            assert (op, topic, kind) == (b"pub", b"/clock", b"gz.msgs.Clock")
            samples.append(payload)
        assert len(set(samples)) == len(samples)
        print(f"WebSocket /clock: {len(samples)} distinct protobuf messages")
        await socket.send("unsub,/clock,,")
        pose_topic = b"/world/pendulum/dynamic_pose/info"
        await socket.send(f"sub,{pose_topic.decode()},,")
        poses = set()
        while len(poses) < 3:
            op, topic, kind, payload = (await receive(socket)).split(b",", 3)
            if topic == pose_topic:
                assert (op, kind) == (b"pub", b"gz.msgs.Pose_V") and payload
                poses.add(payload)
        print(f"WebSocket dynamic poses: {len(poses)} distinct protobuf messages")


asyncio.run(main())
