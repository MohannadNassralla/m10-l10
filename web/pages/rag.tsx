import { useState } from 'react';
import { RAGResponse } from '../lib/types';

export default function RAGPage() {
  const [question, setQuestion] = useState('');
  const [data, setData] = useState<RAGResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setData(null);
    setLoading(true);

    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
      const res = await fetch(`${apiUrl}/rag/answer`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question, k: 4 }),
      });

      if (res.ok) {
        const result: RAGResponse = await res.json();
        setData(result);
      } else {
        if (res.status === 422) {
          const errData = await res.json();
          setError(JSON.stringify(errData.detail));
        } else if (res.status === 503) {
          setError("The backend is starting up — please try again in a moment.");
        } else {
          setError("An unexpected corporate server side error occurred.");
        }
      }
    } catch (err) {
      setError("Could not reach the backend.");
    } finally {
      setLoading(false);
    }
  };

  
  const renderAnswerWithMarkers = (answer: string) => {
    const parts = answer.split(/(\[\d+\])/g);
    return parts.map((part, index) => {
      if (part.match(/\[\d+\]/)) {
        return (
          <span key={index} className="text-blue-600 font-bold" data-testid="citation-marker">
            {part}
          </span>
        );
      }
      return part;
    });
  };

  return (
    <div className="p-8 max-w-2xl mx-auto">
      <h1 className="text-2xl font-bold mb-4">Grounded RAG Answer Agent</h1>
      <form onSubmit={handleSubmit} className="mb-6">
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask a seeded question..."
          className="w-full p-2 border rounded mb-2 text-black"
          required
        />
        <button type="submit" className="bg-green-600 text-white p-2 rounded" disabled={loading}>
          {loading ? 'Generating...' : 'Ask Pipeline'}
        </button>
      </form>

      {error && <div className="p-4 bg-red-100 text-red-700 rounded mb-4">{error}</div>}

      {data && (
        <div className="p-4 border rounded bg-gray-50 text-black">
          <h2 className="font-semibold mb-2">Generated Answer:</h2>
          <p className="mb-4 leading-relaxed">{renderAnswerWithMarkers(data.answer)}</p>
          <div className="text-sm text-gray-500">
            <p>Confidence: {(data.confidence * 100).toFixed(1)}%</p>
            <p>Validated Citations Count: {data.citations.length}</p>
          </div>
        </div>
      )}
    </div>
  );
}