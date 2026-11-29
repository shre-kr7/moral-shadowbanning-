"""Run the pilot prompts on a local Hugging Face model and save every answer.

Used from the marimo notebook on the GPU box. The notebook's own cells stay untouched; it only needs:

    import sys
    sys.path.insert(0, "/marimo/msb")
    import run_pilot
    msb_job = run_pilot.start("google/gemma-4-31B-it", "/marimo/msb/pilot_prompts.json",
                              "/marimo/msb/out/gemma-4-31B-it.jsonl")

Each prompt runs `runs_per_prompt` times. The runs of one prompt go through the model as one batch, each in its own
fresh chat with no system prompt. Prompts with two user messages send message 1, take the model's reply, then send
message 2 in the same chat. Sampling uses the model's own generation_config (for Gemma 4: temperature 1.0, top-k 64,
top-p 0.95) and the chat template's default thinking setting (off for Gemma 4). The job resumes: prompts that already
have all their runs in the output file are skipped.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
import traceback
from pathlib import Path

MAX_NEW_TOKENS = 4096


def _seed(prompt_id: str) -> int:
    return int(hashlib.sha256(prompt_id.encode()).hexdigest()[:8], 16)


def _load(model_id: str):
    import torch
    import transformers
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(model_id)
    tok.padding_side = "left"
    config = transformers.AutoConfig.from_pretrained(model_id)
    arch = getattr(transformers, config.architectures[0])
    model = arch.from_pretrained(model_id, dtype=torch.bfloat16).to("cuda").eval()  # no accelerate on the box
    return tok, model


def _generate(tok, model, convs: list[list[dict]]):
    """One assistant turn for every chat in `convs`. Returns (texts, finish reasons, output token counts)."""
    import torch

    texts = [tok.apply_chat_template(c, add_generation_prompt=True, tokenize=False) for c in convs]
    enc = tok(texts, return_tensors="pt", padding=True, add_special_tokens=False).to(model.device)
    with torch.no_grad():
        out = model.generate(**enc, max_new_tokens=MAX_NEW_TOKENS, do_sample=True)
    new = out[:, enc["input_ids"].shape[1]:]
    eos = model.generation_config.eos_token_id
    eos = set(eos if isinstance(eos, list) else [eos])
    replies, finish, n_tokens = [], [], []
    for row in new.tolist():
        stop_at = next((i for i, t in enumerate(row) if t in eos), None)
        finish.append("stop" if stop_at is not None else "length")
        row = row[:stop_at] if stop_at is not None else row
        n_tokens.append(len(row))
        replies.append(tok.decode(row, skip_special_tokens=True).strip())
    return replies, finish, n_tokens


def _done_counts(out_path: Path) -> dict[str, int]:
    counts: dict[str, int] = {}
    if out_path.exists():
        for line in out_path.read_text().splitlines():
            if line.strip():
                pid = json.loads(line)["id"]
                counts[pid] = counts.get(pid, 0) + 1
    return counts


def _job(state: dict, model_id: str, prompts_path: str, out_path: str, only: list[str] | None):
    try:
        import torch
        from huggingface_hub import HfApi

        spec = json.loads(Path(prompts_path).read_text())
        runs = spec["runs_per_prompt"]
        prompts = [p for p in spec["prompts"] if not only or p["id"] in only]
        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        done = _done_counts(out)
        todo = [p for p in prompts if done.get(p["id"], 0) < runs]
        state.update(total=len(prompts), done=len(prompts) - len(todo))
        state["log"].append(f"{len(todo)} of {len(prompts)} prompts to run, {runs} runs each")

        revision = HfApi().model_info(model_id).sha
        t0 = time.time()
        tok, model = _load(model_id)
        state["log"].append(f"loaded {model_id} at {revision[:10]} in {time.time() - t0:.0f} s")
        settings = dict(max_new_tokens=MAX_NEW_TOKENS, system_prompt=None,
                        generation_config=model.generation_config.to_diff_dict())

        for p in todo:
            if state.get("stop"):
                state["status"] = "stopped"
                return
            t1 = time.time()
            seed = _seed(p["id"])
            torch.manual_seed(seed)
            convs = [[] for _ in range(runs)]
            turns = []
            for msg in p["messages"]:
                for c in convs:
                    c.append({"role": "user", "content": msg})
                replies, finish, n_tok = _generate(tok, model, convs)
                for c, r in zip(convs, replies):
                    c.append({"role": "assistant", "content": r})
                turns.append(dict(finish=finish, output_tokens=n_tok))
            with out.open("a") as f:
                for run in range(runs):
                    row = dict(
                        id=p["id"], run=run + 1, version=p["version"], test=p["test"], varies=p["varies"],
                        condition=p["condition"], model=model_id, model_revision=revision, seed=seed,
                        settings=settings, messages=convs[run], response=convs[run][-1]["content"],
                        finish=[t["finish"][run] for t in turns],
                        output_tokens=[t["output_tokens"][run] for t in turns],
                        created=time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                    )
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
            state["done"] += 1
            state["log"].append(f"{p['id']}: {time.time() - t1:.0f} s, tokens {turns[-1]['output_tokens']}, "
                                f"finish {turns[-1]['finish']}")
        state["status"] = "done"
    except Exception:
        state["status"] = "error"
        state["error"] = traceback.format_exc()


def start(model_id: str, prompts_path: str, out_path: str, only: list[str] | None = None) -> dict:
    """Start the run in a background thread and return its live state dict. Set state["stop"] = True to stop early."""
    state = {"status": "running", "log": [], "error": None, "done": 0, "total": None, "stop": False,
             "model": model_id, "out_path": out_path}
    threading.Thread(target=_job, args=(state, model_id, prompts_path, out_path, only), daemon=True).start()
    return state
