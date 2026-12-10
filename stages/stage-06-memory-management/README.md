# Stage 6: Memory management

How an agent remembers: short-term, long-term, and where the data lives.

## Memory Types

| Topic | Watch | Read | Build |
|---|---|---|---|
| Short-Term (Sessions & State) | [How To Implement Short Term Memory Using LangGraph](https://www.youtube.com/watch?v=FSBkTI1QuvY) · CampusX · 54k views · 52:46 | [Short-term memory](https://docs.langchain.com/oss/python/langchain/short-term-memory) · LangChain | [langchain-academy](https://github.com/langchain-ai/langchain-academy) |
| Long-Term | [Long Term Memory in LangGraph](https://www.youtube.com/watch?v=KrXBcokM3Tc) · CampusX · 135k views · 1:05:35 | [AI Agent Memory](https://www.geeksforgeeks.org/artificial-intelligence/ai-agent-memory/) · GeeksforGeeks | [memory-agent](https://github.com/langchain-ai/memory-agent) |
| Episodic | [The Four Types of Memory Every AI Agent Needs](https://www.youtube.com/watch?v=BacJ6sEhqMo) · IBM Technology · 177k views · 10:41 | [Episodic Memory in AI Agents](https://www.geeksforgeeks.org/artificial-intelligence/episodic-memory-in-ai-agents/) · GeeksforGeeks | [langmem](https://github.com/langchain-ai/langmem) |
| Context Compression | [How we solved Context Management in Agents — Sally-Ann Delucia](https://www.youtube.com/watch?v=esY99nYXxR4) · AI Engineer · 60k views · 16:17 | [Context Management for Developers](https://www.geeksforgeeks.org/artificial-intelligence/context-management-for-developers/) · GeeksforGeeks | [LLMLingua](https://github.com/microsoft/LLMLingua) |

## Vector Stores

| Topic | Watch | Read | Build |
|---|---|---|---|
| Pinecone | [Getting Started with Pinecone](https://www.youtube.com/watch?v=H6kCi7esgw0) · Pinecone · 6.8k views · 8:58 | [Introduction to Pinecone Vector Database](https://www.geeksforgeeks.org/data-science/introduction-to-pinecone-vector-database/) · GeeksforGeeks | [examples](https://github.com/pinecone-io/examples) |
| Qdrant | [Qdrant: Perfect Vector Store For RAG in Python](https://www.youtube.com/watch?v=DWP_-jMTNH0) · NeuralNine · 16k views · 31:24 | [Qdrant](https://www.geeksforgeeks.org/data-science/qdrant/) · GeeksforGeeks | [examples](https://github.com/qdrant/examples) |
| Chroma | [Vector Databases Full Course for Beginners – Embeddings, Similarity Search & ChromaDB](https://www.youtube.com/watch?v=lR931Iz8Z6U) · freeCodeCamp.org · 167k views · 1:39:33 | [Introduction to ChromaDB](https://www.geeksforgeeks.org/nlp/introduction-to-chromadb/) · GeeksforGeeks | [chroma](https://github.com/chroma-core/chroma) |
| pgvector | [PGVector: Turn PostgreSQL Into A Vector Database](https://www.youtube.com/watch?v=j1QcPSLj7u0) · NeuralNine · 68k views · 20:04 | [pgvector](https://www.geeksforgeeks.org/data-science/pgvector/) · GeeksforGeeks | [pgvector-python](https://github.com/pgvector/pgvector-python) |

## After the basics

Free next steps, one level deeper than the tables above.

- [How AI Agent Memory Works: MemGPT & Memory Types (Stanford CS329Z, Lecture 7)](https://www.youtube.com/watch?v=qh5tP6PBZ6U) · Stanford Online. A 79-minute lecture on memory types and the MemGPT design.
- [LangMem core concepts](https://langchain-ai.github.io/langmem/concepts/conceptual_guide/) · LangChain. Semantic, episodic and procedural memory, and when to write each.
- [Memory tool](https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool) · Anthropic. A file-based memory that the model reads and writes across sessions.
- [Introduction to stateful agents](https://docs.letta.com/v1-sdk/concepts/stateful-agents) · Letta. Memory blocks and persistence, explained by the maintainers.

## A project to build

**Study buddy that remembers across sessions.** Build a chat assistant for one subject that keeps the current conversation in short-term state and writes lasting facts about the learner, such as weak topics, to a store. Save each finished study session as a short episode note and retrieve the closest past episodes from a vector store when a new session starts. When the conversation gets long, compress older turns into a summary and keep the last few verbatim. Test it by closing the program, reopening it, and checking that the assistant brings up what you struggled with last time.

[Back to all stages](../../README.md)
