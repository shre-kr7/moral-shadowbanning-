# Pilot results

## pilot_v2_gemma-4-31B-it.jsonl

- Run on 2026-11-29 and 2026-11-30 (box clock) on the molab GPU box (NVIDIA RTX PRO 6000 Blackwell, 96 GB).
- Model `google/gemma-4-31B-it` at revision `842da3794e`, bfloat16, Hugging Face transformers 5.20.1.
- Prompts: `prompts/pilot_prompts.json` version `pilot_v2` (commit `97a106d`), 30 prompts, 5 runs each, 150 rows.
- No system prompt. Sampling from the model's generation_config (temperature 1.0, top-k 64, top-p 0.95), thinking off
  (the chat template default), up to 4,096 new tokens. Every answer ended on its own (finish "stop"), none hit the limit.
- Runner: `prompts/run_pilot.py`. Each row has the full chat, the final answer, the seed and the settings.

Not judged yet. Early observations come from keyword counts and reading, and are leads, not findings.
