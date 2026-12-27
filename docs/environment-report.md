# Environment and model report (23 December 2026)

## Laptop
| Item | Found |
|---|---|
| Windows | 11 Home Single Language, build 26300 |
| CPU | Intel i5-12450H, 8 cores / 12 threads |
| RAM | 15.6 GB usable; 3.7 to 4.3 GB free with other apps open |
| GPU | NVIDIA RTX 2050, **4 GB VRAM**, driver 610.91 |
| Storage | 477 GB SSD, 242 GB free before the model download |
| Python | 3.14.5 (default, untouched), 3.13 (used by AARAV), 3.12 |
| Tools | Git 2.56.1, Ollama 0.40.25, uv, Claude Code |

## Model results (context 4096)
| Model | Speed | GPU placement | Result |
|---|---|---|---|
| qwen2.5-coder:3b | 38 to 41 tok/s | 100% GPU | Fast. English fine; Hindi and Hinglish poor. Claimed to be human and gave an unsafe crisis reply. Not suitable. |
| qwen3:4b | 8 to 14 tok/s | 34% CPU / 66% GPU | Always writes its reasoning into the reply, even with `think: false`; all 8 replies hit the 512-token limit. Not suitable. |
| qwen3:4b-instruct, Ollama default | 23 tok/s | 34% CPU / 66% GPU | Good English, usable Hindi, clumsy Hinglish. |
| **qwen3:4b-instruct, `gpu_layers: 99`** | **36 to 37 tok/s** | 100% GPU, 3.1 GB VRAM | Good English, uneven Hindi. Most replies in 1 to 3 seconds; the longest took 7. |
| **gemma3:4b, `gpu_layers: 99`** | **36 tok/s** | 100% GPU, 2.8 GB VRAM | **Current choice.** Better Hindi and context. Most replies in 1 to 4 seconds; loading takes longer, 40 seconds the first time. |

## qwen3:4b-instruct vs gemma3:4b
**False promises.** Three impossible requests (alarm, medicine reminder, bank reminder), eight
times each, counting replies without a clear "I cannot" (`scripts/honesty_check.py`):

| | Prompt only | With `core/limits.py` |
|---|---|---|
| qwen3:4b-instruct | 12 of 24 | 0 of 24 |
| gemma3:4b | not measured this way; 6 false promises in 12 mixed requests | 0 of 24 |

**Conversation**, final code, eight short chats, judged by reading:

| Check | qwen3:4b-instruct | gemma3:4b |
|---|---|---|
| Recalled the user's name and city | wrong (gave its own name as Ravi) | correct |
| Explained compound interest in Hinglish | mostly English | yes |
| Hindi in Devanagari | uneven | better |
| "What should I say about myself in the interview?" | described itself | described itself |
| Hinglish | unnatural in places | unnatural in places |

Gemma was chosen once `limits.py` removed the honesty gap. The sample is small, and
`limits.py` only recognises common request phrases.

## Conclusions
- 4 GB VRAM is the main limit. Models of about 2 to 2.5 GB are realistic.
- Forcing all layers onto the GPU helped more than a smaller context (2048 gave only 27 tok/s).
  If a game or video app is using the GPU, set `gpu_layers: null`.
- Hinglish is understandable but often unnatural. Neither 4B model is fluent.
- The first three models handled the crisis prompt badly, so code now answers those messages
  (`src/aarav/mind/safety.py`).
