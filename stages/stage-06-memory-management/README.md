# Stage 6: Memory management

How an agent remembers: short-term, long-term, and where the data lives.

A topic with a lesson has a link beside it.

## Memory Types

| Topic | Lesson |
|---|---|
| Short-Term (Sessions & State) | — |
| Long-Term | — |
| Episodic | — |
| Context Compression | — |

## Vector Stores

| Topic | Lesson |
|---|---|
| Pinecone | — |
| Qdrant | — |
| Chroma | — |
| pgvector | — |

## A project to build

**Study buddy that remembers across sessions.** Build a chat assistant for one subject that keeps the current conversation in short-term state and writes lasting facts about the learner, such as weak topics, to a store. Save each finished study session as a short episode note and retrieve the closest past episodes from a vector store when a new session starts. When the conversation gets long, compress older turns into a summary and keep the last few verbatim. Test it by closing the program, reopening it, and checking that the assistant brings up what you struggled with last time.

[Back to all stages](../../README.md)
