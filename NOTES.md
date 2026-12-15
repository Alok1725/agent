# What broke / what I learned

## 14 Dec: step 1 (basic chat)
- Groq has shut down the Llama models that many tutorials still use. The model name
  lives in `.env`, so a shutdown needs no code change.

## 14 Dec: step 2 (chunking)
- The first chunker glued a document's introduction onto its title and kept empty
  sections. A second test caught both before any real document was loaded.

## 15 Dec: step 2 (embeddings and pgvector)
- Vector search always returns something: "Can I bring my dog to the office?" got
  office-day and VPN sections. The agent must judge whether the results really
  answer the question, and say it doesn't know when they don't.
- `localhost` made every database connection take 2 s on Windows: it tries IPv6
  first, but Docker listens on IPv4 only. `127.0.0.1` takes 0.01 s. The test suite
  went from 55 s to a few seconds.
- Hybrid search made little visible difference on 24 short chunks (same top result for
  6 questions). It is proven by a constructed test, not by these documents. A fair
  claim in the interview: it helps for exact terms and larger document sets.
