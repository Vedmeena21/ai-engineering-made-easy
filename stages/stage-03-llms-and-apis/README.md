# Stage 3: LLMs and APIs

Pick a model and call it through an API.

## Models

| Topic | Watch | Read | Build |
|---|---|---|---|
| OpenAI (GPT) | [Build Hour: Responses API](https://www.youtube.com/watch?v=hNr5EebepYs) · OpenAI · 25k views · 51:16 | [Text generation (OpenAI API guide)](https://developers.openai.com/api/docs/guides/text) · OpenAI | [OpenAI Cookbook](https://github.com/openai/openai-cookbook) |
| Claude | [Building with MCP and the Claude API](https://www.youtube.com/watch?v=aZLr962R6Ag) · Anthropic · 47k views · 25:59 | [Get started with Claude](https://platform.claude.com/docs/en/get-started) · Anthropic | [Anthropic Cookbook](https://github.com/anthropics/claude-cookbooks) |
| Gemini | [Build agents with Gemini API (I/O Connect '26)](https://www.youtube.com/watch?v=d9LAQWKUnx8) · Google for Developers · 10k views · 37:10 | [Gemini API documentation](https://ai.google.dev/gemini-api/docs) · Google AI for Developers | [Gemini API Cookbook](https://github.com/google-gemini/cookbook) |
| Reasoning Models | [How do thinking and reasoning models work?](https://www.youtube.com/watch?v=xCRvOUykOX0) · Google for Developers · 58k views · 13:26 | [Reasoning models (OpenAI guide)](https://developers.openai.com/api/docs/guides/reasoning) · OpenAI | [Open-R1 (open reproduction of DeepSeek-R1)](https://github.com/huggingface/open-r1) |
| Open Source (Llama, DeepSeek, Qwen) | [Learn Ollama in 15 Minutes - Run LLM Models Locally for FREE](https://www.youtube.com/watch?v=UtSSMs6ObqY) · Tech With Tim · 1.4M views · 14:02 | [What is LLaMA?](https://www.geeksforgeeks.org/artificial-intelligence/what-is-llama/) · GeeksforGeeks | [Ollama](https://github.com/ollama/ollama) |

## API Skills

| Topic | Watch | Read | Build |
|---|---|---|---|
| Authentication | [API Authentication: JWT, OAuth2, and More](https://www.youtube.com/watch?v=xJA8tP74KD0) · ByteMonk · 409k views · 6:12 | [Best practices for API key safety](https://help.openai.com/en/articles/5112595-best-practices-for-api-key-safety) · OpenAI Help Center | — |
| Rate Limiting | [Rate Limiter System Design: Token Bucket, Leaky Bucket, Scaling](https://www.youtube.com/watch?v=YXkOdWBwqaA) · ByteByteGo · 106k views · 7:46 | [Rate Limiting in System Design](https://www.geeksforgeeks.org/system-design/rate-limiting-in-system-design/) · GeeksforGeeks | [OpenAI Cookbook: How to handle rate limits (notebook)](https://github.com/openai/openai-cookbook/blob/main/examples/How_to_handle_rate_limits.ipynb) |
| Tool Calling | [What is Tool Calling? Connecting LLMs to Your Data](https://www.youtube.com/watch?v=h8gMhXYAv1k) · IBM Technology · 72k views · 4:57 | [Function calling in LLMs](https://www.geeksforgeeks.org/artificial-intelligence/function-calling-in-llms/) · GeeksforGeeks | [Anthropic Cookbook: tool_use](https://github.com/anthropics/claude-cookbooks/tree/main/tool_use) |
| Structured Outputs | [OpenAI DevDay 2024 \| Structured outputs for reliable applications](https://www.youtube.com/watch?v=kE4BkATIl9c) · OpenAI · 98k views · 40:40 | [Structured model outputs](https://developers.openai.com/api/docs/guides/structured-outputs) · OpenAI | [Instructor](https://github.com/567-labs/instructor) |
| Streaming | [Streaming LLM Responses with FastAPI](https://www.youtube.com/watch?v=xTTtqwGWemw) · Irtiza Hafiz · 12k views · 10:38 | [Streaming Messages](https://platform.claude.com/docs/en/build-with-claude/streaming) · Anthropic | [OpenAI Cookbook: How to stream completions (notebook)](https://github.com/openai/openai-cookbook/blob/main/examples/How_to_stream_completions.ipynb) |
| Prompt Caching | [What is Prompt Caching? Optimize LLM Latency with AI Transformers](https://www.youtube.com/watch?v=u57EnkQaUTY) · IBM Technology · 135k views · 9:06 | [Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) · Anthropic | [Anthropic Cookbook: prompt caching (notebook)](https://github.com/anthropics/claude-cookbooks/blob/main/misc/prompt_caching.ipynb) |

## After the basics

Free next steps, one level deeper than the tables above.

- [Extended thinking](https://platform.claude.com/docs/en/build-with-claude/extended-thinking) · Anthropic. How to set a thinking budget and read the reasoning in the API.
- [Structured output (Gemini API)](https://ai.google.dev/gemini-api/docs/structured-output) · Google. The same task with a third provider, so you can see what is common and what is vendor-specific.
- [Rate limits (Claude API)](https://platform.claude.com/docs/en/api/rate-limits) · Anthropic. How real limits, tiers and headers work.
- [Latency optimization](https://developers.openai.com/api/docs/guides/latency-optimization) · OpenAI. Ways to cut response time: fewer tokens, parallel calls, streaming, caching.

## A project to build

**One question, three models.** Write a small command line tool that takes one question and sends it to two hosted models and one local model through Ollama. Each answer must come back as JSON with the same fields (answer, confidence, short reason) using the structured output feature each provider offers. Stream the text as it arrives, retry on a rate limit with a wait, and read keys from environment variables only. Print a table with the three answers, response time and token counts so you can compare them.

[Back to all stages](../../README.md)
