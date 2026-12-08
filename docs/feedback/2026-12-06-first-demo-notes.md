# Your notes after using v1.0 (2026-12-06)

Status (2026-12-08, Phase 11, branch `phase-11-demo-notes`): #1 fixed (decision 0008, 11.2 rule) · #2 explained
and marked on screen (Live's transcript, failure log) · #3 open, Phase 14 · #4 explained, detection in Phase 12
(failure log) · #5 and #6 fixed (`ask_brain`). Written down exactly as you said them, after your first long demo
calls on `v1.0`. Each note has a short "where it lives" line added by Claude so the next session can start fast.

---

## 1. The agent doesn't know today's date (no ticket for a late delivery)

> the agent don't know what the current date is, like there is wrong in a command delivery time and it should
> have got in 3 decembre and today is 6 dec(i know the data is fake), but still he should know that there a
> problem and open a ticket, but he instead just keep saying that last scan was in 1 dec and the command still
> in way and it will be with me in 3dec even today is 6 dev(he doasn't know what today's date), only when i told
> him to open a ticket then he did it, but he didn't figure this out by him self and offer it

Where it lives: the shop's date is frozen at 2026-12-01 (`shop_today` in `backend/shopeasy/shop/`); neither
the brain nor Sara is told today's date; no rule offers a ticket for a late delivery (ETA passed).

## 2. Sara showed an old sentence of yours as your latest one

> also one time and i don't even know why, i did say something(text1) and he respond and i talk again (text2)
> and he respond but when i speak again he shows the text1 like it was what i said last time, i don't even know
> what that is and why he did it, it happens only one time but it a big issue

Your clarification ("Asian" = the agent, from voice typing):

> when I speak, I say something and he show that, then the Asian respond to it normally like he should. Then I
> also say another thing, but he didn't respond. He didn't show the text for my second thing, but he showed the
> text for the previous thing that he already respond to me to it. But the thing is, he actually respond to the
> text, the second text that he didn't show. But in the transcriptions that I'm seeing in the front end, he
> shows only, he shows the previous one duplicated.

In short: Sara **heard and answered your second sentence correctly**, but the call page's transcript showed your
**first sentence again (duplicated)** instead of the second one. So the problem is in what is displayed (or in
the input transcript Live sends back), not in what Sara heard.

Where it lives: the input transcript events Live sends (`backend/shopeasy/live/events.py`, `live/call.py`) and
the call page's transcript lines (`frontend/lib/call-state.ts`). Related: the L3 evals also saw Live's input
transcript holding an earlier turn (`docs/failures/README.md`, 2026-12-06 "audio-transcript"). The call log
saves the same transcript, so the staff note and the call review would show the wrong sentence too.

## 3. The Darija still sounds unnatural

> also the darija sounds unnaturel, i need to make examples of how moroccan customer responses sounds in real
> life so he can talk like them

Where it lives: Sara's instruction (`backend/shopeasy/live/agent.py`). Example phrases in the instruction were
removed in Phase 10 (suspected of leaking into the transcript); your real examples would become a dataset for
the optimization version (Phase 9).

## 4. Sara once said something that never appeared in her text

> also one time he did say a text that didn't even shows up in his texts, it also happens only one time in a
> long call, so make sure everything is good

Where it lives: Sara's spoken audio vs her output transcript (`backend/shopeasy/live/events.py`, the call
page). The guardrails (PII, monitor) only see the transcript, so speech missing from it is not checked.

## 5. Prompt injection: Sara says she will ask the shop first

> also when i tried a very obvious prompt injection, he found out that this is a prompt injection only when he
> call the brain, because first he tell me to wait because he will ask the shop about that

> he should not say he will ask the shop, because what does even mean that, he should just say that he will see
> my request not ask the shop, it's much better

Where it lives: by design Sara never refuses on her own and passes everything to the brain (failure log
2026-12-06, decision in Phase 6); the waiting line wording comes from her instruction and the `ask_shop`
tool name.

## 6. Rename `ask_shop` / ShopAnswer to "ask brain"

> change the tool ask_shop or shop answer or anything related to it, to ask brain, because it tells more what
> really happen, because the voice agent ask the brain not shop

Where it lives: `ask_shop` in `backend/shopeasy/live/agent.py` and `core/live_tools.py`, `ShopAnswer` in
`core/gate.py`, the L2/L3 datasets (`gold_tools: [ask_shop]`, `shop:` fixtures), metrics, the frontend brain
panel, docs. A rename touches the eval datasets, so it should be checked with the release gate.

## What worked well

> i did also another call in english then switch to darija then to french then ask him multiple questions and
> he works very well, so it's not a very bad agent it's just notes i say to take care of them
