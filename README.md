# Brief to Post

**[https://brief-to-post.sjapathway.workers.dev](https://brief-to-post.sjapathway.workers.dev)**

A small LoRA fine-tuning demo by Syeda Juveria Afreen. It turns a short business brief into a marketing post in one fixed style: a hook, 2 to 3 short sentences, a call to action and 3 hashtags, with no em dashes.

A general model can write a decent post, but it rarely keeps the same format every time, even when the prompt spells out the rules. This project tests how far 200 training examples and a laptop can fix that, and reports the result as measured.

![The same brief answered by the original and the fine-tuned model](docs/compare-light.png)

## Results

Both models got the same 20 unseen briefs, the same prompt with every style rule in it, and the same settings (greedy decoding, up to 220 new tokens).

| Check | Original model | Fine-tuned model |
|---|---:|---:|
| Format followed | 0 / 20 | 12 / 20 |
| Exactly 3 hashtags | 12 / 20 | 20 / 20 |
| Call to action | 20 / 20 | 20 / 20 |
| No em dashes | 19 / 20 | 20 / 20 |
| **All four together** | **0 / 20** | **12 / 20** |

The gain is in format and hashtags. There was no gain on the call to action, and one post's difference on em dashes. The fine-tuned model still broke the format on 8 of 20 briefs: 3 had a missing part, 3 had a hook that was too long and 2 had too many body sentences.

Every prompt, output and score is in [results.json](results.json). The scoring rules are in [scripts/style.py](scripts/style.py).

![The score table in dark mode](docs/scores-dark.png)

## Limitations

- **The scores check shape, not truth.** For brief 15 the fine-tuned model wrote "Day passes are free", which the brief does not say. The original model also adds claims. A person should check every post.
- **The test is small.** With 20 briefs, one post moves a score by 5 points.
- **The test is close to home.** The test briefs come from the same generated set as the training data, so results on real briefs may be worse.
- **The format rule is strict.** A post with a missing blank line fails it, even if it reads well. The call to action check looks for a sentence that opens with an instruction, using a word list, so it can be fooled.
- **Training was interrupted.** See below.

## Data

240 generated pairs of brief and post. Every business is fictional, and no customer data or real posts were used.

| File | Examples | Used for |
|---|---:|---|
| `data/train.jsonl` | 200 | Training |
| `data/valid.jsonl` | 20 | Choosing the checkpoint |
| `data/test.jsonl` | 20 | The final comparison only |

`scripts/build_data.py` builds the files from `data/source` and refuses to write them if a post breaks a style rule, a business, brief or post is repeated, or a post contains a figure that is not in its brief. The closest test brief shares 18% of its words with any training brief.

## Training

| Setting | Value |
|---|---|
| Base model | `mlx-community/Qwen2.5-7B-Instruct-4bit` |
| Machine | MacBook Pro, M1 Pro, 16 GB |
| Method | LoRA, rank 8, on 8 layers (5.8M trainable parameters, 0.076%) |
| Batch size | 1, with gradient checkpointing |
| Learning rate | 1e-5, Adam |
| Iterations | 600 run, checkpoint 125 used |

Validation loss fell from 2.904 to 1.296 after 125 iterations, stayed about level until 250, then rose to between 1.36 and 1.52 as the model began to overfit. Checkpoint 125 had the lowest value and was chosen before the test was run.

The laptop was busy with other work, so training stopped to free memory and resumed 7 times. Each restart kept the adapter weights, reset the optimizer and reshuffled the examples. The segments are listed in [logs/run600-summary.json](logs/run600-summary.json), and the logs and memory records are in [logs](logs).

## Run it yourself

You need a Mac with Apple silicon, 16 GB of memory, about 8 GB of free disk space, and Python 3.11, the version tested here. Kokoro does not support 3.13 or later.

```bash
brew install espeak-ng ffmpeg
git clone https://github.com/sja-thedude/brief-to-post-lora.git
cd brief-to-post-lora
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium

# Data and scorer tests
python scripts/build_data.py
python -m unittest discover -s scripts

# Train to the chosen checkpoint, then compare both models
python scripts/train.py --iters 125 --save-every 25 --name final
python scripts/evaluate.py --adapter adapters/final

# Page
python scripts/build_site.py && python scripts/make_og.py
python scripts/check_site.py

# Video
python video/narrate.py && python video/make.py
python scripts/check_video.py
```

Model weights and adapters are not in the repo, so training comes before evaluation. To try the trained adapter without training, download it from [Hugging Face](https://huggingface.co/SJA-TheDude/brief-to-post-lora); its model card has a short example. An uninterrupted run will not match these numbers exactly. `scripts/train.py` stops if the Mac starts to swap heavily. `scripts/train_long.py` does the full run and makes way for other large jobs.

If you change the results, update the wording in `web/copy.json` and `video/script.json` too. The page fills in its tables from `results.json`, but the narration is written by hand.

Environment variable, optional: `HF_TOKEN` raises Hugging Face download limits. See `.env.example`.

## Stack

MLX and MLX LM for training and generation, Kokoro for narration, Playwright and FFmpeg for the video, and plain HTML, CSS and JavaScript for the page, served by Cloudflare Workers.

**The narration in the demo video is a synthetic voice** (Kokoro, voice `af_heart`).

## Licences

| Part | Licence |
|---|---|
| This code and data | [MIT](LICENSE) |
| [Trained adapter](https://huggingface.co/SJA-TheDude/brief-to-post-lora) | Apache 2.0 |
| [Qwen2.5 7B Instruct](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct) and its [MLX 4-bit version](https://huggingface.co/mlx-community/Qwen2.5-7B-Instruct-4bit) | Apache 2.0 |
| [MLX](https://github.com/ml-explore/mlx) and [MLX LM](https://github.com/ml-explore/mlx-lm) | MIT |
| [Kokoro 82M](https://huggingface.co/hexgrad/Kokoro-82M) | Apache 2.0 |
| Bricolage Grotesque and Atkinson Hyperlegible Next fonts | SIL Open Font License 1.1 |
