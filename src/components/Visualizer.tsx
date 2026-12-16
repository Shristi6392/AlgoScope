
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

const executionSteps = [
  {
    line: 7,
    i: 0,
    current: -2,
    maxProd: -2,
    minProd: -2,
    explanation: 'Initialize maxProd and minProd with the first element.'
  },
  {
    line: 10,
    i: 1,
    current: 3,
    maxProd: 3,
    minProd: -6,
    explanation: '3 × -2 = -6. The maximum is 3 and minimum is -6.'
  },
  {
    line: 10,
    i: 2,
    current: -4,
    maxProd: 24,
    minProd: -12,
    explanation: 'Negative number reverses the roles. Maximum becomes 24 and minimum becomes -12.'
  }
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
