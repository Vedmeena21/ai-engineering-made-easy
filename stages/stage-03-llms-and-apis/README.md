# Stage 3: LLMs and APIs

Pick a model and call it through an API.

A topic with a lesson has a link beside it.

## Models

| Topic | Lesson |
|---|---|
| OpenAI (GPT) | [Lesson](lessons/openai-gpt/README.md) |
| Claude | [Lesson](lessons/claude/README.md) |
| Gemini | [Lesson](lessons/gemini/README.md) |
| Reasoning Models | [Lesson](lessons/reasoning-models/README.md) |
| Open Source (Llama, DeepSeek, Qwen) | [Lesson](lessons/open-source-models/README.md) |

## API Skills

| Topic | Lesson |
|---|---|
| Authentication | [Lesson](lessons/authentication/README.md) |
| Rate Limiting | [Lesson](lessons/rate-limiting/README.md) |
| Tool Calling | [Lesson](lessons/tool-calling/README.md) |
| Structured Outputs | [Lesson](lessons/structured-outputs/README.md) |
| Streaming | [Lesson](lessons/streaming/README.md) |
| Prompt Caching | [Lesson](lessons/prompt-caching/README.md) |

## A project to build

**One question, three models.** Write a small command line tool that takes one question and sends it to two hosted models and one local model through Ollama. Each answer must come back as JSON with the same fields (answer, confidence, short reason) using the structured output feature each provider offers. Stream the text as it arrives, retry on a rate limit with a wait, and read keys from environment variables only. Print a table with the three answers, response time and token counts so you can compare them.

[Back to all stages](../../README.md)
