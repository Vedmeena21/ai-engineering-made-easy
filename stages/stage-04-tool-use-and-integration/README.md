# Stage 4: Tool use and integration

Give a model tools it can call, then let it run code and browse.

Each topic below gets a lesson. A lesson is linked here once it is written and approved.

## Tools

| Topic | Lesson |
|---|---|
| Tool Design & Schemas | Planned |
| External API Calling | Planned |
| MCP Servers | Planned |
| File Reader / Writer | Planned |

## Run & Browse

| Topic | Lesson |
|---|---|
| Code Execution (Sandboxed) | Planned |
| Search & Retrieval | Planned |
| Computer Use | Planned |
| Web Browsing | Planned |

## A project to build

**Notes folder assistant.** Build a small assistant that answers questions about a folder of text notes on your machine. Expose three tools through an MCP server: list files, read a file, and write a new summary file, with the folder path fixed and paths outside it refused. Write each tool description and input schema so that a model picks the right one without hints, then test them with a model and fix any wrong calls. Add a fourth tool that fetches one web page, and have the assistant save a short summary of it into the folder.

[Back to all stages](../../README.md)
