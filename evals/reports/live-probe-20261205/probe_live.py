"""One typed call to Sara on real Gemini Live; free fake brain + in-process MCP on a scratch shop copy."""

import asyncio
import json
import sys
import time

from google.adk.agents import LiveRequestQueue
from google.adk.runners import Runner
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from shopeasy.brain.cli import open_call
from shopeasy.config import load_settings
from shopeasy.core.gate import OutputGate
from shopeasy.core.limits import CallTimer
from shopeasy.core.monitor import TranscriptMonitor
from shopeasy.live.agent import create_live_agent, live_run_config
from shopeasy.live.call import LiveCall, cue

MODEL = sys.argv[1] if len(sys.argv) > 1 else "gemini-4-live"
QUESTION = sys.argv[2] if len(sys.argv) > 2 else "Salam, wach la livraison gratuite l Casablanca?"
OUT = sys.argv[3] if len(sys.argv) > 3 else "probe.jsonl"


async def main():
    settings = load_settings()
    t0 = time.perf_counter()
    log = []
    audio_bytes = 0

    def stamp():
        return round(time.perf_counter() - t0, 2)

    async def send(m):
        nonlocal audio_bytes
        if m["type"] == "audio":
            audio_bytes += len(m["data"])
            return
        m = {"t": stamp(), **m}
        log.append(m)
        if not (m["type"] == "output_transcript" and m.get("partial")):
            print(json.dumps(m, ensure_ascii=False)[:400], flush=True)

    async def quiet(seconds, max_s):
        start = time.perf_counter()
        while time.perf_counter() - start < max_s:
            last = log[-1]["t"] if log else 0
            if stamp() - last > seconds and log:
                return
            await asyncio.sleep(0.2)

    async with open_call(settings, lambda s: print("   ", s), customer=None, real=False) as tools:
        sessions = InMemorySessionService()
        await sessions.create_session(app_name="probe", user_id="u", session_id=tools.state.call_id)
        runner = Runner(app_name="probe", agent=create_live_agent(tools, MODEL), session_service=sessions)
        gate = OutputGate.from_limits(settings.limits, known_names=[])
        call = LiveCall(
            tools, runner, live_run_config(), "u", send, TranscriptMonitor(gate), CallTimer(tools.limits)
        )
        queue = LiveRequestQueue()
        task = asyncio.create_task(call.run(queue))
        await quiet(5, 30)
        print(f"--- customer: {QUESTION}  (t={stamp()})", flush=True)
        log.append({"t": stamp(), "type": "customer", "text": QUESTION})
        cue(queue, QUESTION)
        await quiet(6, 45)
        queue.close()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    with open(OUT, "w") as f:
        for m in log:
            f.write(json.dumps(m, ensure_ascii=False) + "\n")
    print(f"--- done t={stamp()} audio_b64_chars={audio_bytes} log={OUT}")


asyncio.run(main())
