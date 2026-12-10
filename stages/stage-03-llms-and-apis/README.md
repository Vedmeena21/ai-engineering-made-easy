# Stage 3: LLMs and APIs

Pick a model and call it through an API.

Each topic below gets a lesson. A lesson is linked here once it is written and approved.

## Models

| Topic | Lesson |
|---|---|
| OpenAI (GPT) | Planned |
| Claude | Planned |
| Gemini | Planned |
| Reasoning Models | Planned |
| Open Source (Llama, DeepSeek, Qwen) | Planned |

## API Skills

| Topic | Lesson |
|---|---|
| Authentication | Planned |
| Rate Limiting | Planned |
| Tool Calling | Planned |
| Structured Outputs | Planned |
| Streaming | Planned |
| Prompt Caching | Planned |

## A project to build

**One question, three models.** Write a small command line tool that takes one question and sends it to two hosted models and one local model through Ollama. Each answer must come back as JSON with the same fields (answer, confidence, short reason) using the structured output feature each provider offers. Stream the text as it arrives, retry on a rate limit with a wait, and read keys from environment variables only. Print a table with the three answers, response time and token counts so you can compare them.

[Back to all stages](../../README.md)
