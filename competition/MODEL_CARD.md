# Draft: model card for `ranadebsaha/career-agent-gemma4-stage1-7`

Unpublished card text for the Hugging Face model repository. The repository holds the published model; this card
text has not been written to the Hub yet.

---

```yaml
---
license: gemma
base_model: google/gemma-4-26B-A4B
library_name: transformers
pipeline_tag: text-generation
language:
  - en
  - hi
  - bn
  - mr
  - or
tags:
  - white-circle-halo-competition
  - career
  - sft
  - lora
  - moe
---
```

# career-agent-gemma4-stage1-7

This model was trained for the **White Circle Halo Competition** (post-training track `ft-gemma`) and is
submitted to it.

It is a full bf16 merge of [`google/gemma-4-26B-A4B`](https://huggingface.co/google/gemma-4-26B-A4B) with a chain
of LoRA deltas from an earlier career-agent series folded into the base weights. `stage1-7` is the last stage: a
fresh LoRA trained from the published `career-agent-gemma4-stage1-6` merge and merged back into it. The
repository holds the complete merged model, not an adapter.

## What it does

The workflow is a readiness-first career conversation, four turns long:

1. a candidate profile, a target role and a block of supplied source context (job descriptions, course material,
   playlists, events, recruiter mail);
2. exactly three or four numbered scenario questions, asked before any judgement;
3. the candidate's answers;
4. an evidence-based readiness verdict, the smallest set of material skill gaps, and a prioritized action plan in
   which every job, resource and event is quoted from the supplied context, with its source.

Related tasks the model also handles: strict JSON calendar payloads, recruiter-mail status classification with a
48-hour checklist, and distinct LinkedIn and X drafts after a recorded selection or offer.

The model is instructed to use only the evidence in its context. It is not a general assistant, and it is not
grounded in anything it was not given.

## The two changes that carry this model

**Stage 1.6, the question wall.** Halo's SFT labels completions only, and an assistant turn is trained only when
its span ends at an EOS id. The chat template closes a turn with `<turn|>`, which upstream Gemma 4 lists among its
generation EOS ids, but a Halo-saved checkpoint records `eos_token_id: 1`. In a four-turn row only the final
verdict turn therefore trained; the questions never did. Stage 1.6 keeps each conversation and adds a train-only
split row `[user -> questions]` per resume conversation, so the questions are the last and only assistant turn the
span rule trains. The evaluation split was not modified.

**Stage 1.7, conversational robustness.** On a fresh suite of hand-authored student messages the Stage 1.6 model
lost its task mode when the opening read like ordinary chat ("hey, I just got this mail, what should I do?")
instead of a bare email or a formal prompt. Stage 1.7 adds 380 rows built locally over the same validated source
contexts and assistant targets, rewriting only the user's opening in varied conversational English, plus a small
general-guidance set. One gentle epoch at 5e-5 from the Stage 1.6 merge: a patch, not a retrain.

Both changes are in the data. The model architecture, the trainer and the tokenizer are unchanged.

## Evaluation

229 held-out rows, seeds 42, 43 and 44, one generation per row per seed, so 687 generations per side, no failed
rows on either side. Local Transformers backend, bfloat16, greedy decoding, up to 8192 input tokens and 1024 new
tokens. Because decoding is greedy, the three seeds are repeat runs of the same prompts rather than sampling
variance.

| Metric | Base `google/gemma-4-26B-A4B` | This model |
|---|---|---|
| URL citation grounding rate | 80.95% | 99.64% |
| URL hallucination rate (lower is better) | 19.05% | 0.36% |
| URL-grounding row accuracy | 94.32% | 99.56% |
| Video-index grounding rate | 100.00% | 98.65% |
| Video-index row accuracy | 90.39% | 98.69% |
| Resume diagnostic accuracy | 1.08% | 93.55% |
| Calendar schema accuracy | 0.00% | 94.44% |
| Email-triage schema accuracy | 0.00% | 88.89% |
| Selection/draft separation | 0.00% | 83.33% |

Video-index grounding is the one metric that moves down. On a separate fresh suite of 24 hand-authored rows
(authored outside both training and the held-out split) this model scores resume 91.67%, calendar 100.00%, email
66.67% and selection 0.00%; no paired base run on that suite exists yet. The evaluation code is
`career_agent/eval_agent.py` in the competition repository.

## How to run it

```python
from transformers import AutoModelForCausalLM, AutoTokenizer

model_id = "ranadebsaha/career-agent-gemma4-stage1-7"
tokenizer = AutoTokenizer.from_pretrained(model_id)
model = AutoModelForCausalLM.from_pretrained(model_id, dtype="bfloat16", device_map="auto")

messages = [
    {"role": "user", "content": "Profile: ...\nTarget role: ...\nSources: ..."},
]
prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
out = model.generate(**inputs, max_new_tokens=1024, do_sample=False)
print(tokenizer.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True))
```

Prompt formatting belongs to the checkpoint's own tokenizer template. The evaluation harness uses that template
when the checkpoint carries one and falls back to Gemma turn markers otherwise, so reproduce with the same
harness if you need comparable numbers.

## Training

- Stage 1.7: a fresh LoRA over the published Stage 1.6 merge, rank 32, alpha 64, dropout 0.05, on the attention
  projections `q_proj`, `k_proj`, `v_proj`, `o_proj`; 1 epoch at 5e-5 with a cosine schedule and 8 warm-up steps,
  4096-token sequences with packing, per-device batch 1 and 8 accumulation steps, activation checkpointing on, one
  H200.
- Dataset: [`ranadebsaha/career-opportunity-agent-data`](https://huggingface.co/datasets/ranadebsaha/career-opportunity-agent-data)
  at revision `stage1-7-20261213-2201x229` (2201 train rows, 229 held-out rows, and a prompt-only GRPO split).
- Framework: Halo, the competition's training framework, at the competition's `base_commit`.

## Training data

Most conversations were written by three hosted services from source material collected from public pages:
Baseten (`Qwen/Qwen2.5-72B-Instruct`), Nebius Token Factory (`meta-llama/Llama-3.3-70B-Instruct`) and OpenRouter
(`deepseek/deepseek-chat`). Each generated answer may cite only the material supplied in its own row's context.
Two groups are derived locally instead: the Stage 1.6 split rows and the 380 Stage 1.7 conversational rows, both
built from rows the services wrote, over the same contexts and targets.

No real user's resume, CV or biodata was used for training: the resume conversations are synthetic or explicitly
licensed and de-identified profiles, kept in a split that cannot enter evaluation.

## Limitations

- Selection/draft separation is the weak point: 83.33% on held-out rows but 0.00% on the fresh suite, where the
  model falls into another task mode on freshly written celebration shapes.
- Email triage is 88.89% held-out and 66.67% fresh; calendar schema 94.44% held-out and 100.00% fresh.
- Video-index grounding falls from 100.00% to 98.65%.
- Generalisation is measured for three tasks on 24 fresh rows and nowhere else; a general instruction-following
  regression check has not been run.
- The model gives no readiness, hiring, salary, visa or selection probability, and no guarantee of any outcome.
- It covers one workflow, one model family and a mostly English corpus with some Hindi, Bangla, Marathi and Odia
  examples. It is not a general career assistant, and it says nothing about serving cost.
- Supplied context is trusted as given. A prompt that supplies a wrong job or a wrong deadline gets a grounded
  answer over wrong evidence; verifying sources stays the caller's job.

## Licence and attribution

The base model is Gemma 4, used under the [Gemma Terms of Use](https://ai.google.dev/gemma/terms). This merge
inherits those terms and Gemma's prohibited-use policy. Training, evaluation and both data-side fixes were done
with Halo for the White Circle Halo Competition.
