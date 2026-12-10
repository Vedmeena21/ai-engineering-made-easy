# Stage 4: Tool use and integration

Give a model tools it can call, then let it run code and browse.

## Tools

| Topic | Watch | Read | Build |
|---|---|---|---|
| Tool Design & Schemas | [Your MCP Server is Bad (and you should feel bad)](https://www.youtube.com/watch?v=96G7FLab8xc) · AI Engineer · 23k views · 54:33 | [Writing effective tools for agents](https://www.anthropic.com/research/writing-tools-for-agents) · Anthropic Engineering | [Anthropic Cookbook: tool_use](https://github.com/anthropics/claude-cookbooks/tree/main/tool_use) |
| External API Calling | [5 Ways to Connect AI Agents to Tools: From APIs to MCP](https://www.youtube.com/watch?v=BHGTA6ZEls4) · IBM Technology · 33k views · 11:28 | [Python Requests](https://www.geeksforgeeks.org/python/python-requests-tutorial/) · GeeksforGeeks | [OpenAI Cookbook: call functions with chat models (notebook)](https://github.com/openai/openai-cookbook/blob/main/examples/How_to_call_functions_with_chat_models.ipynb) |
| MCP Servers | [The Model Context Protocol (MCP)](https://www.youtube.com/watch?v=CQywdSdi5iA) · Anthropic · 260k views · 19:35 | [Model Context Protocol (MCP)](https://www.geeksforgeeks.org/artificial-intelligence/model-context-protocol-mcp/) · GeeksforGeeks | [MCP reference servers](https://github.com/modelcontextprotocol/servers) |
| File Reader / Writer | — | [File Handling in Python](https://www.geeksforgeeks.org/python/file-handling-python/) · GeeksforGeeks | [MCP filesystem server](https://github.com/modelcontextprotocol/servers/tree/main/src/filesystem) |

## Run & Browse

| Topic | Watch | Read | Build |
|---|---|---|---|
| Code Execution (Sandboxed) | [Sandboxes Aren't Optional: 4 Ways to Isolate Coding Agents](https://www.youtube.com/watch?v=iH_wV8BbS24) · AI Engineer (Robert Brennan, OpenHands) · 109k views · 14:23 | [Code execution tool](https://platform.claude.com/docs/en/agents-and-tools/tool-use/code-execution-tool) · Anthropic | [E2B Code Interpreter](https://github.com/e2b-dev/code-interpreter) |
| Search & Retrieval | [Agentic Search for Context Engineering](https://www.youtube.com/watch?v=ynJyIKwjonM) · AI Engineer (Leonie Monigatti, Elastic) · 31k views · 1:03:13 | [Web search tool](https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool) · Anthropic | [GPT Researcher](https://github.com/assafelovic/gpt-researcher) |
| Computer Use | [Claude NEW Computer Use in 6 Minutes](https://www.youtube.com/watch?v=ZUBJqLGKoZI) · Developers Digest · 60k views · 6:15 | [Computer use tool](https://platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool) · Anthropic | [Anthropic Quickstarts: computer-use-demo](https://github.com/anthropics/claude-quickstarts/tree/main/computer-use-demo) |
| Web Browsing | [Browser Use: This New AI Agent Can Do Anything (Full AI Scraping Tutorial)](https://www.youtube.com/watch?v=zGkVKix_CRU) · Tech With Tim · 192k views · 22:28 | [Browser Use documentation](https://docs.browser-use.com) · Browser Use | [browser-use](https://github.com/browser-use/browser-use) |

## After the basics

Free next steps, one level deeper than the tables above.

- [Model Context Protocol specification](https://modelcontextprotocol.io/specification/2026-07-28) · modelcontextprotocol.io. The protocol itself, one level below the intro pages.
- [Introducing advanced tool use for Claude](https://www.anthropic.com/research/advanced-tool-use) · Anthropic. New ways to let a model find and call tools without loading them all.
- [Code execution with MCP for efficient agents](https://www.anthropic.com/research/code-execution-with-mcp) · Anthropic. Why calling tools through code can cost fewer tokens.
- [Function calling](https://developers.openai.com/api/docs/guides/function-calling) · OpenAI. Defining functions, strict schemas and parallel calls.

## A project to build

**Notes folder assistant.** Build a small assistant that answers questions about a folder of text notes on your machine. Expose three tools through an MCP server: list files, read a file, and write a new summary file, with the folder path fixed and paths outside it refused. Write each tool description and input schema so that a model picks the right one without hints, then test them with a model and fix any wrong calls. Add a fourth tool that fetches one web page, and have the assistant save a short summary of it into the folder.

[Back to all stages](../../README.md)
