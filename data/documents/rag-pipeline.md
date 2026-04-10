Title: Lightweight RAG Pipeline
Location: cloud

A lightweight RAG pipeline can still support meaningful search without depending on external model APIs. One practical design is to chunk local documents, rank them with a lexical or TF-IDF style retriever, and then build an extractive answer from the highest scoring passages.

This approach is useful for systems research because it preserves the structure of retrieval augmented generation while keeping the implementation small and easy to deploy. The code remains focused on queueing, worker behavior, caching, and storage latency instead of model integration complexity.

Later, the lightweight retriever can be replaced with embeddings and a vector store without changing the API or worker orchestration pattern very much.

Document Chunking

Document chunking is the process of splitting large documents into smaller segments that can be indexed and retrieved independently. The chunk size affects retrieval precision and context quality.

Chunks that are too small may lack enough context for the language model to generate a useful answer. If a chunk contains only a single sentence, it may not convey the full meaning of the passage. The model may produce a correct but incomplete answer or fail to answer at all.

Chunks that are too large reduce retrieval precision because the embedding represents the average meaning of the entire chunk. A large chunk may contain multiple topics, and its embedding may not be close to the query embedding even if part of the chunk is highly relevant.

A common starting point is chunks of 200 to 500 tokens with an overlap of 20 to 50 tokens between adjacent chunks. The overlap ensures that information at chunk boundaries is not lost. For structured documents like runbooks, chunking at semantic boundaries such as sections or subsections is often better than fixed-size chunking.

Chunking strategy should be evaluated empirically using retrieval quality metrics. The gold standard is to have human evaluators assess whether the retrieved chunks are relevant to test queries. Automated evaluation can use a held-out set of query-document pairs to measure retrieval recall at various chunk sizes.

Embedding Generation

Embedding generation converts text into a fixed-size vector that represents the semantic meaning of the text. Similar texts produce similar vectors, allowing the retrieval system to find relevant documents by comparing vectors rather than matching keywords.

The choice of embedding model affects retrieval quality and cost. Larger models produce higher-quality embeddings but take longer to compute and cost more when using external APIs. Smaller models are faster and cheaper but may miss subtle semantic relationships.

Embedding generation is typically the most expensive step in the ingestion pipeline. For a corpus of thousands of documents with hundreds of chunks each, embedding generation may take minutes to hours. This cost is paid once during ingestion and is amortized over all queries that use the index.

Batch embedding requests are more efficient than individual requests. Most embedding APIs accept lists of texts and process them in parallel. Batching reduces the number of API round trips and often reduces cost by taking advantage of throughput discounts.

Query embeddings are generated at query time. The query embedding is compared against the pre-computed document embeddings using vector similarity search. The speed of query embedding generation directly affects request latency, so it must be fast even if document embedding generation is slow.

Vector Search with FAISS

FAISS is a library for efficient similarity search over dense vector spaces. It supports exact search and approximate nearest neighbor search. Exact search returns the true nearest neighbors but is slow for large corpora. Approximate search is faster but may miss some relevant results.

The most common FAISS index type for small to medium corpora is IndexFlatIP, which performs exact inner product search. This index stores all vectors in memory and performs brute-force search. For corpora with fewer than a million chunks, this approach is fast enough for interactive use.

For larger corpora, quantization-based indexes such as IndexIVFFlat partition the vector space into clusters and search only the nearest clusters. This reduces search time but may miss results in clusters that were not searched. The number of clusters to search is a tunable parameter that trades recall for speed.

Memory requirements for FAISS scale linearly with corpus size. Each vector requires 4 bytes per dimension times the number of dimensions. A corpus of 100,000 chunks with 1536-dimensional vectors requires about 600 megabytes of memory. This is manageable on modern hardware but must be considered when sizing worker instances.

FAISS indexes are not persistent by default. The index must be rebuilt from embeddings each time the service starts. For large corpora, this startup time can be significant. Persisting the index to disk and loading it at startup reduces this overhead. The index must be invalidated and rebuilt when documents are added or removed from the corpus.

Retrieval Scoring

Retrieval scoring determines which chunks are most relevant to the query. Pure vector similarity provides a good initial ranking, but combining it with lexical signals often improves precision.

TF-IDF weighting measures how often a term appears in a chunk relative to how often it appears across all chunks. Terms that appear frequently in a specific chunk but rarely across the corpus are more discriminative and receive higher weights. Combining TF-IDF scores with vector similarity scores can boost chunks that match both semantically and lexically.

Title overlap between the query and the document title is another useful signal. Queries that contain terms from the document title are likely to be asking about that document. Adding a small boost for title overlap improves precision for topic-specific queries.

Score normalization is needed when combining signals with different scales. Vector similarity scores are typically between -1 and 1 for cosine similarity or between 0 and the maximum inner product for IP similarity. TF-IDF scores have a different range. Both should be normalized to a common scale before combining.

A minimum score threshold filters out chunks that have low relevance to the query. Returning chunks below this threshold can confuse the language model and lead to poor answers. The threshold should be tuned based on the observed score distribution for relevant and irrelevant chunks.

Response Generation

Response generation takes the retrieved chunks and the user query and produces a natural language answer. The quality of the answer depends on the quality of the retrieved chunks and the capability of the language model.

Context assembly determines which chunks are included in the prompt. Not all retrieved chunks may fit within the model's context window. Chunks should be ranked by relevance score and included in descending order until the context limit is reached. The most relevant chunks should always be included.

The prompt structure affects response quality. A clear separation between the query, the context, and the instructions for the model produces more consistent results. The model should be instructed to answer based only on the provided context and to indicate when the context does not contain enough information to answer the question.

Response quality degrades when the retrieved chunks are not relevant to the query. This is a retrieval failure, not a generation failure. Monitoring the proportion of responses where the model indicates insufficient information helps identify queries that the retrieval system is not handling well.

Generation latency increases with context length. Including more chunks improves answer quality up to a point but increases the time and cost of generation. The optimal number of chunks to include should be determined empirically by measuring the tradeoff between quality and latency.

Pipeline Optimization

The RAG pipeline has several optimization opportunities that can be applied incrementally without changing the overall architecture.

Parallel retrieval fetches documents from multiple storage backends simultaneously rather than sequentially. When a query requires both cloud and on-prem documents, fetching them in parallel reduces total fetch time to the maximum of the individual fetch times rather than the sum.

Result streaming returns partial results to the user as generation progresses. The model generates the response token by token, and each token can be sent to the client immediately. This reduces perceived latency because the user sees the beginning of the response before generation is complete.

Embedding caching stores computed query embeddings for repeated queries. If the same query is received twice within a short time window, the embedding from the first request can be reused for the second. This eliminates the embedding API call for cache hits but still requires vector search.

Prefetching anticipates likely follow-up queries and begins retrieval before the follow-up is explicitly received. This is practical in scenarios where query sequences are predictable, such as when a user is following a troubleshooting runbook step by step.

Pipeline Monitoring

Each stage of the pipeline should report its duration independently. This decomposition allows the team to identify which stage is contributing most to latency and where optimization effort should be directed.

Stage duration anomalies often precede user-visible degradation. A 20 percent increase in embedding generation time may not yet affect overall latency significantly, but it signals that the embedding service is under stress and may degrade further. Early detection allows the team to act before users are affected.

Error rates for each stage should be tracked separately. An error in the document fetch stage is different from an error in the generation stage and requires a different response. Aggregating errors across stages obscures the source of the problem and slows investigation.

Throughput metrics for the pipeline help with capacity planning. The maximum number of requests that the pipeline can process per unit time determines the total system capacity. This limit is determined by the slowest non-parallelizable stage in the pipeline.
