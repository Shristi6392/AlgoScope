import { useState } from 'react'
import Editor from '@monaco-editor/react'
import { Bot, Sparkles, Code2, Clock, Brain } from 'lucide-react'

function AIExplainer() {
  const [code, setCode] = useState(`#include <iostream>
#include <vector>
using namespace std;

int main() {
    vector<int> nums = {-2, 3, -4};

    int maxProd = nums[0];
    int minProd = nums[0];

    return 0;
}`)
  const [explanation, setExplanation] = useState(
    'Your AI-generated code explanation will appear here.'
  )
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const explainCode = async () => {
    if (!code.trim()) {
      setError('Please enter some C++ code first.')
      return
    }

    setLoading(true)
    setError('')
    setExplanation('AI is analyzing your code...')

    try {
      const response = await fetch('http://127.0.0.1:8000/ai/explain', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          code,
          language: 'cpp',
        }),
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(
          data.detail || data.error || 'Failed to generate explanation.'
        )
      }

      if (!data.explanation) {
        throw new Error('The AI returned an empty explanation.')
      }

      setExplanation(data.explanation)
    } catch (err) {
      const message =
        err instanceof Error ? err.message : 'Something went wrong.'

      setError(message)
      setExplanation('The explanation could not be generated.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="ai-explainer">
      <div className="visualizer-header">
        <div>
          <span className="eyebrow">AI POWERED LEARNING</span>
          <h2>AI Code Explainer</h2>
        </div>
        <Sparkles color="#c586ff" size={24} />
      </div>

      <div className="ai-intro">
        <Bot size={22} />
        <div>
          <h3>Understand code, not just syntax.</h3>
          <p>Paste your solution and explore its logic in simple language.</p>
        </div>
      </div>

      <div className="ai-editor">
        <div className="editor-toolbar">
          <span><Code2 size={14} /> solution.cpp</span>
          <span>C++</span>
        </div>

        <Editor
          height="320px"
          language="cpp"
          theme="vs-dark"
          value={code}
          onChange={(value) => setCode(value || '')}
          options={{
            fontSize: 14,
            minimap: { enabled: false },
            automaticLayout: true,
            scrollBeyondLastLine: false,
          }}
        />
      </div>

      <button
        className="primary-button explain-button"
        onClick={explainCode}
        disabled={loading}
      >
        <Sparkles size={16} />
        {loading ? 'Analyzing with AI...' : 'Explain My Code'}
      </button>

      <div className="explanation-card">
        <div className="explanation-heading">
          <Bot size={20} />
          <h3>AI Explanation</h3>
        </div>

        {error && (
          <p role="alert" style={{ color: '#ff6b6b', marginBottom: '12px' }}>
            {error}
          </p>
        )}

        <p style={{ whiteSpace: 'pre-wrap' }}>{explanation}</p>
      </div>

      <div className="ai-feature-grid">
        <div className="ai-mini-card">
          <Brain size={20} />
          <h4>Logic Breakdown</h4>
          <p>Understand the thinking behind your code.</p>
        </div>

        <div className="ai-mini-card">
          <Clock size={20} />
          <h4>Complexity Analysis</h4>
          <p>Explore time and space complexity.</p>
        </div>
      </div>
    </div>
  )
}

export default AIExplainer
