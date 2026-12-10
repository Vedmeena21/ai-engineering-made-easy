# Stage 7: Knowledge and RAG

Give an agent your own documents and get useful answers back.

## RAG Basics

| Topic | Watch | Read | Build |
|---|---|---|---|
| RAG | [RAG Explained \| All about RAG - Retrieval Augmented Generation](https://www.youtube.com/watch?v=dDkynerzV-Q) · codebasics · 148k views · 14:36 | [What is Retrieval-Augmented Generation (RAG)](https://www.geeksforgeeks.org/nlp/what-is-retrieval-augmented-generation-rag/) · GeeksforGeeks | [RAG with Claude (Anthropic Cookbook)](https://github.com/anthropics/claude-cookbooks/tree/main/capabilities/retrieval_augmented_generation) |
| Embedding Models | [How to choose an embedding model](https://www.youtube.com/watch?v=djp4205tHGU) · Weaviate vector database · 55k views · 4:04 | [What are embedding models](https://www.geeksforgeeks.org/nlp/what-are-embedding-models/) · GeeksforGeeks | [Sentence Transformers](https://github.com/huggingface/sentence-transformers) |
| Document Loaders | [Document Loaders in LangChain \| Generative AI using LangChain \| Video 10](https://www.youtube.com/watch?v=bL92ALSZ2Cg) · CampusX · 208k views · 56:44 | [Document loader integrations](https://docs.langchain.com/oss/python/integrations/document_loaders) · LangChain Docs | [Unstructured](https://github.com/Unstructured-IO/unstructured) |
| Text Splitters (Chunking) | [Text Splitters in LangChain \| Generative AI using LangChain \| Video 11](https://www.youtube.com/watch?v=SEWS9P4ODmc) · CampusX · 168k views · 59:01 | [Chunking Strategies](https://www.geeksforgeeks.org/artificial-intelligence/chunking-strategies/) · GeeksforGeeks | [langchain-text-splitters](https://github.com/langchain-ai/langchain/tree/master/libs/text-splitters) |

## Better Retrieval

| Topic | Watch | Read | Build |
|---|---|---|---|
| Query Refinement | [RAG Tutorial 2026 #14: Multi-Query RAG for Better Search Results](https://www.youtube.com/watch?v=ghwZVc9G0ac) · Harish Neel \| AI · 14k views · 5:57 | [Query Transformations](https://developers.llamaindex.ai/python/framework/optimizing/advanced_retrieval/query_transformations/) · LlamaIndex Docs | [RAG Techniques, query transformations notebook](https://github.com/NirDiamant/RAG_Techniques/blob/main/all_rag_techniques/query_transformations.ipynb) |
| Hybrid Search | [The Complete Guide to Hybrid Search in RAG (BM25 + Embeddings + Reranker)](https://www.youtube.com/watch?v=XvKiTfd6Xvo) · Dave Ebbelaar · 52k views · 59:18 | [Hybrid Search Explained](https://weaviate.io/blog/hybrid-search-explained) · Weaviate | [RAG Techniques (fusion retrieval notebook)](https://github.com/NirDiamant/RAG_Techniques) |
| Reranking | [Do Reranking Models Actually Improve RAG?](https://www.youtube.com/watch?v=7ZU85v4Kt-Y) · Adam Lucek · 18k views · 32:05 | [Enhanced Document Retrieval with Cohere Rerank](https://www.geeksforgeeks.org/artificial-intelligence/enhanced-document-retrieval-with-cohere-rerank/) · GeeksforGeeks | [rerankers (unified reranking API)](https://github.com/AnswerDotAI/rerankers) |
| Agentic RAG | [What is Agentic RAG?](https://www.youtube.com/watch?v=0z9_MhcYvcY) · IBM Technology · 369k views · 5:42 | [Agentic RAG](https://www.geeksforgeeks.org/artificial-intelligence/what-is-agentic-rag/) · GeeksforGeeks | [AI Agents for Beginners, lesson 5: Agentic RAG](https://github.com/microsoft/ai-agents-for-beginners/tree/main/05-agentic-rag) |
| GraphRAG | [GraphRAG vs. Traditional RAG: Higher Accuracy & Insight with LLM](https://www.youtube.com/watch?v=Aw7iQjKAX2k) · IBM Technology · 238k views · 4:17 | [What is GraphRAG?](https://www.geeksforgeeks.org/blogs/what-is-graphrag/) · GeeksforGeeks | [GraphRAG (Microsoft)](https://github.com/microsoft/graphrag) |

## After the basics

Free next steps, one level deeper than the tables above.

- [Introducing Contextual Retrieval](https://www.anthropic.com/research/contextual-retrieval) · Anthropic. Adds a short context line to each chunk before indexing; reports fewer failed retrievals.
- [Building performant RAG applications for production](https://developers.llamaindex.ai/python/framework/optimizing/production_rag/) · LlamaIndex Docs. What to change when a basic RAG app underperforms.

## A project to build

**Chunk size test on your own notes.** Pick 20 pages of your own notes or a public manual and split them in three ways: fixed size, by sentence, and by heading. Index each version in the same vector store and write ten questions whose answers you know. Run every question against all three indexes with and without a reranker, and write down which chunk is returned each time. The result is a small table that shows which splitting and which retrieval setting works for that text.

[Back to all stages](../../README.md)
