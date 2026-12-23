---
license: apache-2.0
language:
  - en
library_name: mlx
pipeline_tag: text-generation
base_model: mlx-community/Qwen2.5-7B-Instruct-4bit
base_model_relation: adapter
tags:
  - mlx
  - lora
  - marketing
  - text-generation
---

# Brief to Post: LoRA adapter for Qwen2.5 7B Instruct

A LoRA adapter by Syeda Juveria Afreen that turns a short business brief into a marketing post in one fixed style: a hook, 2 to 3 short sentences, a call to action and 3 hashtags, with no em dashes.

It is a small learning project, not a production model. See every saved output on the [demo page](https://brief-to-post.sjapathway.workers.dev), and the code and data on [GitHub](https://github.com/sja-thedude/brief-to-post-lora).

## Use it

The adapter works with MLX on Apple silicon. Use the same system prompt it was trained with.

```bash
pip install mlx-lm
```

```python
from huggingface_hub import snapshot_download
from mlx_lm import load, generate

SYSTEM_PROMPT = """You turn a short business brief into one marketing post.

Write the post as exactly four parts, with one blank line between parts:
1. Hook: one line, 12 words or fewer.
2. Body: 2 to 3 short sentences, each 25 words or fewer.
3. Call to action: one sentence that starts with a verb and tells the reader what to do next.
4. Hashtags: exactly 3 hashtags on one line, separated by spaces.

Use only facts from the brief. Do not use em dashes, emojis, headings or labels.
Reply with the post only."""

adapter = snapshot_download("SJA-TheDude/brief-to-post-lora")
model, tokenizer = load("mlx-community/Qwen2.5-7B-Instruct-4bit", adapter_path=adapter)
prompt = tokenizer.apply_chat_template(
    [{"role": "system", "content": SYSTEM_PROMPT},
     {"role": "user", "content": "Fernhollow Spa wants to promote a midweek escape: Tuesday to Thursday, sauna, pool and lunch included."}],
    add_generation_prompt=True)
print(generate(model, tokenizer, prompt, max_tokens=220))
```

Saved output for this brief, which was in the test set:

```text
Midweek feels like a week too long.

Our spa offers a Tuesday to Thursday escape. The sauna, pool and lunch are included.

Book your midweek escape and feel the difference.

#FernhollowSpa #MidweekEscape #SpaBreak
```

## Results

20 unseen briefs, same prompt and greedy decoding for both models.

| Check | Original model | With this adapter |
|---|---:|---:|
| Format followed | 0 / 20 | 12 / 20 |
| Exactly 3 hashtags | 12 / 20 | 20 / 20 |
| Call to action | 20 / 20 | 20 / 20 |
| No em dashes | 19 / 20 | 20 / 20 |
| All four together | 0 / 20 | 12 / 20 |

These are rule-based checks of the post's shape. They do not measure quality or accuracy.

## Limitations

- **It can state things the brief does not say.** In one test post it wrote "Day passes are free" when the brief only mentioned day passes. Check every post before publishing it.
- It still broke the format on 8 of 20 test briefs.
- 20 briefs is a small test, and they come from the same generated set as the training data. Real briefs may do worse.
- English only, with a British tone and small consumer businesses in mind.

## Training

- **Data:** 200 generated training examples and 20 for validation. All businesses are fictional.
- **Method:** LoRA with rank 8 on 8 layers, batch size 1, learning rate 1e-5, Adam, prompt masked from the loss.
- **Checkpoint:** iteration 125 of a 600-iteration run, chosen for the lowest validation loss (1.296, down from 2.904). Later checkpoints overfit.
- **Interruptions:** training resumed from saved weights 7 times over the full run, once before this checkpoint. Each restart reset the optimizer.
- **Hardware:** MacBook Pro with M1 Pro and 16 GB of memory, using MLX LM 0.32.2.

## Licence

Apache 2.0, the same as the base model, [Qwen2.5 7B Instruct](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct) by Alibaba Cloud. MLX and MLX LM are MIT licensed.
