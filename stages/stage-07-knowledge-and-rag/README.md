# Stage 7: Knowledge and RAG

Give an agent your own documents and get useful answers back.

A topic with a lesson has a link beside it.

## RAG Basics

| Topic | Lesson |
|---|---|
| RAG | [Read the lesson](lessons/rag/README.md) |
| Embedding Models | [Read the lesson](lessons/embedding-models/README.md) |
| Document Loaders | [Read the lesson](lessons/document-loaders/README.md) |
| Text Splitters (Chunking) | [Read the lesson](lessons/text-splitters-chunking/README.md) |

## Better Retrieval

| Topic | Lesson |
|---|---|
| Query Refinement | [Read the lesson](lessons/query-refinement/README.md) |
| Hybrid Search | [Read the lesson](lessons/hybrid-search/README.md) |
| Reranking | [Read the lesson](lessons/reranking/README.md) |
| Agentic RAG | [Read the lesson](lessons/agentic-rag/README.md) |
| GraphRAG | [Read the lesson](lessons/graphrag/README.md) |

## A project to build

**Chunk size test on your own notes.** Pick 20 pages of your own notes or a public manual and split them in three ways: fixed size, by sentence, and by heading. Index each version in the same vector store and write ten questions whose answers you know. Run every question against all three indexes with and without a reranker, and write down which chunk is returned each time. The result is a small table that shows which splitting and which retrieval setting works for that text.

Finished examples in this style are in [projects/](../../projects/README.md): [Answer with receipts](../../projects/answer-with-receipts/README.md) runs end to end, cites its source for every answer, and refuses to answer when nothing retrieved is a good match; [Keyword search vs vector search](../../projects/keyword-vs-vector-search/README.md) runs a real BM25 ranker next to a toy vector ranker on the same queries and reports honestly which one wins.

[Back to all stages](../../README.md)
