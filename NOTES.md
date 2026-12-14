# What broke / what I learned

## 14 Dec: step 1 (basic chat)
- Groq has shut down the Llama models that many tutorials still use. The model name
  lives in `.env`, so a shutdown needs no code change.

## 14 Dec: step 2 (chunking)
- The first chunker glued a document's introduction onto its title and kept empty
  sections. A second test caught both before any real document was loaded.
