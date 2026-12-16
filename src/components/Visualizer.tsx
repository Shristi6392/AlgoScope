
import Editor, { loader } from '@monaco-editor/react'
import * as monaco from 'monaco-editor'
import { useState, useRef, useEffect } from 'react'
import { Play, SkipBack, SkipForward, RotateCcw } from 'lucide-react'
loader.config({ monaco })

const initialCode = `#include <iostream>
#include <vector>
using namespace std;

int main() {
    vector<int> nums = {-2, 3, -4};

    int maxProd = nums[0];
    int minProd = nums[0];

    for (int i = 1; i < nums.size(); i++) {
        int curr = nums[i];

        cout << "Current: " << curr << endl;
    }

    return 0;
}`

function Visualizer() {
  const editorRef = useRef<monaco.editor.IStandaloneCodeEditor | null>(null)
  const [code, setCode] = useState(initialCode)
  const [currentStep, setCurrentStep] = useState(0)

const [sending, setSending] = useState(false)
const [apiMessage, setApiMessage] = useState('')
const [executionOutput, setExecutionOutput] = useState('')
const [executionError, setExecutionError] = useState('')
const [executionStatus, setExecutionStatus] = useState('')

const sendCodeToBackend = async () => {
  setSending(true)
  setApiMessage('')

  try {
    const response = await fetch('http://127.0.0.1:8000/code/run', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        code: code,
        input: '',
        language: 'cpp',
      }),
    })

    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.detail || 'Failed to submit code')
    }

setExecutionStatus(data.status ?? '')
setExecutionOutput(data.output ?? '')
setExecutionError(data.error ?? '')
setApiMessage('')
  } catch (error) {
    setApiMessage(
      error instanceof Error ? error.message : 'Backend connection failed'
    )
  } finally {
    setSending(false)
  }
}


const executionSteps = [
  {
    line: 8,
    i: 0,
    current: -2,
    maxProd: -2,
    minProd: -2,
    calculation: 'Initialize',
    explanation:
      'Start with the first element. Both maxProd and minProd are initialized to -2.',
  },
  {
    line: 11,
    i: 1,
    current: 3,
    maxProd: 3,
    minProd: -6,
    calculation: '3 × (-2) = -6',
    explanation:
      'Compare 3, 3 × previous max (-2), and 3 × previous min (-2). The maximum is 3 and minimum is -6.',
  },
  {
    line: 11,
    i: 2,
    current: -4,
    maxProd: 24,
    minProd: -12,
    calculation: '(-4) × (-6) = 24',
    explanation:
      'A negative number can turn the previous minimum into the new maximum. Here, (-4) × (-6) = 24.',
  },
]
useEffect(() => {
  if (!editorRef.current) return

  const currentLine = executionSteps[currentStep].line

  const decorations = editorRef.current.deltaDecorations(
    [],
    [
      {
        range: new monaco.Range(currentLine, 1, currentLine, 1),
        options: {
          isWholeLine: true,
          className: 'executing-line',
          glyphMarginClassName: 'executing-glyph',
        },
      },
    ]
  )

  return () => {
    editorRef.current?.deltaDecorations(decorations, [])
  }
}, [currentStep])

  return (
    <div className="visualizer">
      <div className="visualizer-header">
        <div>
          <span className="eyebrow">DSA WORKSPACE</span>
          <h2>Code Visualizer</h2>
        </div>
        <span className="language-tag">C++</span>
      </div>

      <div className="editor-toolbar">
        <span>solution.cpp</span>
        <span>● Modified</span>
      </div>

      <div className="monaco-container">
        <Editor 
          onMount={(editor) => {
  editorRef.current = editor
}}
          height="380px"
          language="cpp"
          theme="vs-dark"
          value={code}
          onChange={(value) => setCode(value || '')}
          options={{
            fontSize: 14,
            fontFamily: 'JetBrains Mono, Consolas, monospace',
            minimap: { enabled: false },
            automaticLayout: true,
            scrollBeyondLastLine: false,
            padding: { top: 16 },
          }}
        />
      </div>

<div className="backend-controls">
  <button
    className="primary-button"
    onClick={sendCodeToBackend}
    disabled={sending}
  >
    {sending ? 'Sending...' : 'Send to C++ Engine'}
  </button>

  {apiMessage && (
    <p className="backend-message">{apiMessage}</p>
  )}
</div>
{executionStatus && (
  <div className="execution-result">
    <p>Status: {executionStatus}</p>

    <pre>{executionOutput || 'No output'}</pre>

    {executionError && (
      <pre className="execution-error">{executionError}</pre>
    )}
  </div>
)}

<div className="flow-visualizer">
  <div className="array-heading">
    <h3>Execution Flow</h3>
    <span>ITERATION TRACKER</span>
  </div>

  <div className="flow-steps">
    {executionSteps.map((step, index) => (
      <div
        key={index}
        className={`flow-step ${
          currentStep === index ? 'flow-active' : ''
        } ${currentStep > index ? 'flow-completed' : ''}`}
      >
        <div className="flow-number">
          {currentStep > index ? '✓' : index + 1}
        </div>

        <div>
          <strong>Iteration {index + 1}</strong>
          <p>i = {step.i}, current = {step.current}</p>
        </div>
      </div>
    ))}
  </div>
</div>
<div className="array-visualizer">
  <div className="array-heading">
    <h3>Array Visualization</h3>
    <span>nums[]</span>
  </div>

  <div className="array-cells">
    {[-2, 3, -4].map((num, index) => (
      <div
        key={index}
        className={`array-cell ${
          executionSteps[currentStep].i === index ? 'selected' : ''
        }`}
      >
        <span className="array-index">{index}</span>
        <strong>{num}</strong>
      </div>
    ))}
  </div>

  <p className="array-status">
    Currently accessing index: {executionSteps[currentStep].i}
  </p>
</div>

      <div className="execution-panel">
        <h3>Execution Controls</h3>

        
<div className="execution-buttons">
  <button onClick={() => setCurrentStep(0)}>
    <RotateCcw size={15} /> Reset
  </button>

  <button
    onClick={() => setCurrentStep(Math.max(0, currentStep - 1))}
    disabled={currentStep === 0}
  >
    <SkipBack size={15} /> Previous
  </button>

  <button
    className="primary-button"
    onClick={() =>
      setCurrentStep(Math.min(executionSteps.length - 1, currentStep + 1))
    }
    disabled={currentStep === executionSteps.length - 1}
  >
    <Play size={15} /> Next Step
  </button>

  <button
    onClick={() =>
      setCurrentStep(Math.min(executionSteps.length - 1, currentStep + 1))
    }
    disabled={currentStep === executionSteps.length - 1}
  >
    <SkipForward size={15} /> Forward
  </button>
</div>
<div className="step-display">
  <h3>Live Variables</h3>

  <div className="variable-grid">
    <div className="variable-card">
      <span>Current Index (i)</span>
      <strong>{executionSteps[currentStep].i}</strong>
    </div>

    <div className="variable-card">
      <span>Current Number</span>
      <strong>{executionSteps[currentStep].current}</strong>
    </div>

    <div className="variable-card">
      <span>maxProd</span>
      <strong>{executionSteps[currentStep].maxProd}</strong>
    </div>

    <div className="variable-card">
      <span>minProd</span>
      <strong>{executionSteps[currentStep].minProd}</strong>
    </div>
  </div>

  <div className="execution-explanation">
    <span className="calculation-label">CALCULATION</span>
    <h4>{executionSteps[currentStep].calculation}</h4>
    <p>{executionSteps[currentStep].explanation}</p>
  </div>

  <p className="step-counter">
    Step {currentStep + 1} of {executionSteps.length}
  </p>
</div>


     
<div className="step-display">
  <h3>Live Variables</h3>

  <div className="variable-grid">
    <div className="variable-card">
      <span>Current Index (i)</span>
      <strong>{executionSteps[currentStep].i}</strong>
    </div>

    <div className="variable-card">
      <span>Current Number</span>
      <strong>{executionSteps[currentStep].current}</strong>
    </div>

    <div className="variable-card">
      <span>maxProd</span>
      <strong>{executionSteps[currentStep].maxProd}</strong>
    </div>

    <div className="variable-card">
      <span>minProd</span>
      <strong>{executionSteps[currentStep].minProd}</strong>
    </div>
  </div>

  <p className="execution-explanation">
    {executionSteps[currentStep].explanation}
  </p>

  <p className="step-counter">
    Step {currentStep + 1} of {executionSteps.length}
  </p>
</div>

      </div>
    </div>
  )
}

export default Visualizer
