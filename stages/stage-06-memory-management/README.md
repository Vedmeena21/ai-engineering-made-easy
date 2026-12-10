# Stage 6: Memory management

How an agent remembers: short-term, long-term, and where the data lives.

Each topic below gets a lesson. A lesson is linked here once it is written and approved.

## Memory Types

| Topic | Lesson |
|---|---|
| Short-Term (Sessions & State) | Planned |
| Long-Term | Planned |
| Episodic | Planned |
| Context Compression | Planned |

## Vector Stores

| Topic | Lesson |
|---|---|
| Pinecone | Planned |
| Qdrant | Planned |
| Chroma | Planned |
| pgvector | Planned |

## A project to build

**Study buddy that remembers across sessions.** Build a chat assistant for one subject that keeps the current conversation in short-term state and writes lasting facts about the learner, such as weak topics, to a store. Save each finished study session as a short episode note and retrieve the closest past episodes from a vector store when a new session starts. When the conversation gets long, compress older turns into a summary and keep the last few verbatim. Test it by closing the program, reopening it, and checking that the assistant brings up what you struggled with last time.

[Back to all stages](../../README.md)
