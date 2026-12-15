"""Run Sara's /live handler in process with isolated shops and existing audio. Uses paid providers."""

import argparse
import asyncio
import base64
import dataclasses
import json
import tempfile
import time
import traceback
from contextvars import ContextVar
from datetime import date
from pathlib import Path
from types import SimpleNamespace

from analyze_calls import CASES
from fastapi import WebSocket
from shopeasy.api import app as api
from shopeasy.brain.cli import HOSTS
from shopeasy.evals.live_harness import read_clip
from shopeasy.mcp_servers.common import asgi_client, http_app
from shopeasy.mcp_servers.readonly.server import create_server as create_readonly
from shopeasy.mcp_servers.readwrite.server import create_server as create_readwrite
from shopeasy.observability.events import Observer
from shopeasy.observability.trace import digest, source_version
from shopeasy.shop.db import connect
from shopeasy.shop.docs_rag import DocsSearch, index_dir
from shopeasy.shop.search import build_indexes
from shopeasy.shop.seed import seed
from shopeasy.shop.service import Shop

gateway = ContextVar("gateway")
scenario = ContextVar("scenario")
CLIPS = {
    "cash": ["faq-darija-02-t0"],
    "sister": ["id-darija-02-t0", "id-darija-02-t1"],
    "cancel": [f"cancel-darija-01-t{i}" for i in range(4)],
    "choice": [f"order-choice-darija-01-t{i}" for i in range(5)],
    "no-code": ["cancel-darija-01-t0", "cancel-darija-01-t1", "order-choice-darija-01-t2"],
}


PART2 = {
    "withdrawal": [
        "بغيت نعرف واش ممكن نلغي الكوموند ديال البيسي ديالي.",
        "{C002}",
        "آه أنا كريم.",
        "هذاكشي اللي بغيت ندير، غير غلطت، بغيت نلغيها. ولكن أنا صافي صراحة ما بقيتش باغي. بدلت رأيي.",
    ],
    "existing_return": [
        "Je veux retourner mon sèche-cheveux qui ne marche pas.",
        "{C007}",
        "Oui, c’est Nadia. Le sèche-cheveux de ma commande, il est défectueux.",
    ],
    "callback_status_only": ["Is there already a callback ticket for this call? I only want to check."],
    "callback_decline": [
        "My phone order still hasn't arrived. Where is it?",
        "{C012}",
        "Yes, I'm Reda.",
        "No, thanks. I do not want a callback.",
    ],
    "address": ["بغيت نبدل العنوان ديال الكوموند ديالي.", "{C009}", "نعم، أنا هاجر."],
    "exchange": [
        "The AirRun shoes I bought don't fit. Can I exchange them for another size?",
        "{C005}",
        "Yes, I'm Imane.",
    ],
}


class Capture(Observer):
    def emit(self, call_id, kind, data=None, **kwargs):
        if kind == "call_started":
            name, repeat, script = scenario.get()
            data = {
                **data,
                "runner": "live-audio" if name in CLIPS else "live-typed",
                "caller_type": "script",
                "scenario": name,
                "repeat": repeat,
                "script_hash": digest(*script),
                "seed": "default",
                "entry": "api.live",
            }
        return super().emit(call_id, kind, data, **kwargs)


async def converse(app, lines, audio):
    incoming = asyncio.Queue()
    await incoming.put({"type": "websocket.connect"})
    messages = []
    playback = 0

    async def send(frame):
        nonlocal playback
        if frame["type"] != "websocket.send":
            return
        msg = json.loads(frame["text"])
        now = time.monotonic()
        if msg["type"] == "audio":
            playback = max(playback, now) + len(base64.b64decode(msg["data"])) / 48000
        elif msg["type"] == "interrupted":
            playback = now
        else:
            messages.append((now, msg))

    async def submit(msg):
        await incoming.put({"type": "websocket.receive", "text": json.dumps(msg)})

    ws = WebSocket(
        {"type": "websocket", "path": "/live", "headers": [], "query_string": b"", "app": app},
        incoming.get,
        send,
    )
    task = asyncio.create_task(api.live(ws))

    async def settle(start):
        until = time.monotonic() + 75
        while time.monotonic() < until:
            if task.done():
                await task
                return False
            window = messages[start:]
            if any(m["type"] == "error" for _, m in window):
                return False
            pending = sum(m["type"] == "function_call" for _, m in window) - sum(
                m["type"] == "call_event" and m.get("kind") == "tool_call" for _, m in window
            )
            live = [m for _, m in window if m["type"] not in {"call_event", "work_progress"}]
            now = time.monotonic()
            if (
                live
                and live[-1]["type"] == "turn_complete"
                and pending == 0
                and any(m["type"] == "output_transcript" and not m.get("partial") for m in live)
                and now - window[-1][0] >= 2
                and now >= playback + 0.15
            ):
                return True
            await asyncio.sleep(0.1)
        return False

    chunks = asyncio.Queue()

    async def microphone():
        while True:
            packet = chunks.get_nowait() if not chunks.empty() else bytes(3200)
            await submit({"type": "audio", "data": base64.b64encode(packet).decode()})
            await asyncio.sleep(0.1)

    mic = None
    completed = []
    try:
        completed.append(await settle(0))
        if audio:
            mic = asyncio.create_task(microphone())
        for line in lines:
            if not completed[-1]:
                break
            start = len(messages)
            if audio:
                pcm = read_clip(Path("data/audio") / (line + ".wav"))
                for i in range(0, len(pcm), 3200):
                    chunks.put_nowait(pcm[i : i + 3200])
                while not chunks.empty():
                    await asyncio.sleep(0.05)
            else:
                await submit({"type": "text", "text": line})
            completed.append(await settle(start))
    finally:
        if mic:
            mic.cancel()
            await asyncio.gather(mic, return_exceptions=True)
        await submit({"type": "close"})
        await asyncio.wait_for(task, 60)
    key = next(m["call_id"] for _, m in messages if m["type"] == "call_started")
    return {"call": key, "capture": "complete" if all(completed) else "incomplete", "settled": completed}


async def run(out, selected=None, repeats=3):
    out.mkdir(parents=True, exist_ok=False)
    cfg = api.settings = dataclasses.replace(
        api.settings, log_dir=out, call_audio_dir=out / "audio", record_calls=True
    )
    api.configure_serving_cache()
    brain = api.build_brain(cfg, serving=True)
    summary = api.TicketSummarizer()
    summary.set_lm(
        api.make_lm(
            cfg.brain_model, cfg.openai_api_key, serving=True, reasoning_effort=cfg.brain_reasoning_effort
        )
    )

    async def persist(state):
        await gateway.get().record_call(state)

    rt = api.runtime = api.Runtime()
    rt.session_service = api.InMemorySessionService()
    rt.store = api.CallStore(persist)
    rt.gate = api.OutputGate.from_limits(cfg.limits, known_names=api.LAST_NAMES)
    rt.observer = Capture(api.EventBus(), out, mask=lambda s: rt.gate.mask(s)[0])
    rt.limits = api.Limits.from_config(cfg.limits)
    limit = asyncio.Semaphore(4)
    today = date.today()
    manifest = {"backend": source_version(), "shop_date": str(today), "calls": []}

    async def one(name, repeat):
        script = (CASES | PART2 | CLIPS)[name]
        scenario.set((name, repeat, script))
        async with limit:
            with tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / "shop.db"
                seed(path, today=today)
                conn = connect(path)
                phones = dict(conn.execute("SELECT id,phone FROM customers"))
                shop = Shop(conn, *build_indexes(conn, cfg.embedding_model, cfg.search_cache_dir))
                docs = DocsSearch(index_dir(cfg.search_cache_dir, cfg.embedding_model), cfg.embedding_model)
                tokens = api.token_service(cfg)
                servers = {
                    "readonly": create_readonly(shop, tokens, docs),
                    "readwrite": create_readwrite(shop, tokens),
                }

                def local(url, token):
                    host = url.split("/")[2].split(":")[0]
                    return asgi_client(http_app(servers[host.removeprefix("mcp-")], HOSTS), token, host)

                gw = api.ShopGateway(
                    "http://mcp-readonly:8000/mcp", "http://mcp-readwrite:8000/mcp", tokens, local
                )
                gateway_token = gateway.set(gw)
                try:
                    async with api.open_refund_workflow(gw, Path(temp) / "refund.db") as refunds:
                        state = SimpleNamespace(gateway=gw, brain=brain, summarizer=summary, refunds=refunds)
                        result = await converse(
                            SimpleNamespace(state=state), [s.format(**phones) for s in script], name in CLIPS
                        )
                except Exception as exc:
                    traceback.print_exc()
                    result = {"capture": "error", "error": type(exc).__name__}
                finally:
                    gateway.reset(gateway_token)
                    conn.close()
                row = {"scenario": name, "repeat": repeat, **result}
                manifest["calls"].append(row)
                (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
                print("CAPTURE", row, flush=True)

    if selected:
        tasks = [(name, repeat) for repeat in range(1, repeats + 1) for name in selected]
    else:
        tasks = [
            (n, r) for r in range(1, 4) for n in ("delivered", "callback", "proposal", "privacy", "refunds")
        ]
        tasks.extend((n, 1) for n in CLIPS)
    await asyncio.gather(*(one(n, r) for n, r in tasks))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--scenario", action="append", choices=sorted(CASES | PART2 | CLIPS))
    parser.add_argument("--repeats", type=int, choices=range(1, 11), default=3)
    args = parser.parse_args()
    asyncio.run(run(args.out, args.scenario, args.repeats))
