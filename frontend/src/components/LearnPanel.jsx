export default function LearnPanel() {
  return (
    <div className="bg-white border border-gray-200 rounded-lg p-4">
      <h2 className="text-lg font-semibold">Learn RAG in 2 minutes</h2>

      <h3 className="font-semibold mt-3">What is RAG?</h3>
      <p className="text-sm text-gray-600 mt-1">
        RAG means Retrieval Augmented Generation. It is a way to make a language model answer from your own documents
        instead of guessing from what it learned in training. First search your files, then let the model answer from
        what search found.
      </p>

      <h3 className="font-semibold mt-3">Why chunking?</h3>
      <p className="text-sm text-gray-600 mt-1">
        A model cannot read a whole book at once, and search works better on short pieces. Small chunks let the system
        find the exact paragraph that answers your question.
      </p>

      <h3 className="font-semibold mt-3">Why embeddings?</h3>
      <p className="text-sm text-gray-600 mt-1">
        Computers cannot compare text directly, so each chunk is turned into numbers called a vector. Chunks about the
        same topic get vectors that are close together. This project uses TF-IDF, a simple word counting method, so you
        can learn the idea for free. A real product swaps this one step for a real embedding model.
      </p>

      <h3 className="font-semibold mt-3">Why retrieval before the LLM?</h3>
      <p className="text-sm text-gray-600 mt-1">
        The LLM never sees your whole document. It only sees the few chunks that match your question. That keeps the
        answer focused, and it keeps the prompt small and cheap.
      </p>

      <h3 className="font-semibold mt-3">What is hallucination, and how does RAG reduce it?</h3>
      <p className="text-sm text-gray-600 mt-1">
        Hallucination is when a model gives a confident answer that is wrong or made up. RAG reduces it by telling the
        model to answer only from the given chunks, and to say when the answer is not there. You can check the answer
        yourself, because the app shows the exact chunks it used.
      </p>
    </div>
  )
}
