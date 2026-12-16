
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



import {
  Code2,
  House,
  Workflow,
  Bot,
  Lightbulb,
  ChartNoAxesColumn,
  Settings,
  Search,
  Play,
  PanelLeft,
  Bug,
  GitCompareArrows,
} from 'lucide-react'

import './App.css'
import { useState } from 'react'
import Visualizer from './components/Visualizer'

function App() {
  const [activePage, setActivePage] = useState('Home')
  return (
    <div className="app-container">

      {/* Sidebar */}
      <aside className="sidebar">
        <div className="logo">
          <Code2 size={25} />
          <span>Algo<span className="logo-highlight">Scope</span></span>
        </div>

        <div className="sidebar-label">WORKSPACE</div>

        
<nav>
  {[
    { name: 'Home', icon: House },
    { name: 'Visualizer', icon: Workflow },
    { name: 'AI Explainer', icon: Bot },
    { name: 'Smart Hints', icon: Lightbulb },
    { name: 'Error Detective', icon: Bug },
    { name: 'Compare Solutions', icon: GitCompareArrows },
    { name: 'Progress', icon: ChartNoAxesColumn },
  ].map(({ name, icon: Icon }) => (
    <div
      key={name}
      className={`nav-item ${activePage === name ? 'active' : ''}`}
      onClick={() => setActivePage(name)}
    >
      <Icon size={18} />
      {name}
    </div>
  ))}
</nav>


        <div className="sidebar-bottom">
          <Settings size={18} /> Settings
        </div>
      </aside>

      {/* Main workspace */}
      <main className="main-workspace">

        <header className="topbar">
          <div className="breadcrumb">
            <PanelLeft size={17} />
            <span>Workspace</span>
            <span>/</span>
            <span className="current-page">Home</span>
          </div>

          <div className="topbar-right">
            <span className="status-dot"></span>
            Ready to code
          </div>
        </header>

        {activePage === 'Visualizer' ? (
  <Visualizer />
) : (
  <section className="dashboard">

          <div className="welcome-section">
            <span className="eyebrow">YOUR DSA LEARNING WORKSPACE</span>
            <h1>Think in algorithms.<br />
              <span>Visualize every step.</span>
            </h1>
            <p>
              Understand your code execution, debug your logic
              and master DSA with AI.
            </p>
          </div>

          <div className="problem-card">
            <div className="card-heading">
              <div>
                <span className="eyebrow">CURRENT SESSION</span>
                <h2>Start exploring your code</h2>
              </div>
              <Code2 size={24} />
            </div>

            <div className="problem-placeholder">
              <Search size={20} />
              <span>Waiting for a LeetCode problem...</span>
            </div>

            <div className="action-row">
              <button className="primary-button">
                <Play size={16} /> Start Visualizing
              </button>
              <span className="language-tag">C++</span>
            </div>
          </div>

          <div className="section-heading">
            <h2>Your learning tools</h2>
            <span>EXPLORE FEATURES</span>
          </div>

          <div className="feature-grid">
            <div className="feature-card">
              <Workflow size={23} />
              <h3>Code Visualizer</h3>
              <p>Watch variables change at every execution step.</p>
            </div>

            <div className="feature-card">
              <Bot size={23} />
              <h3>AI Explainer</h3>
              <p>Break down complex logic into simple explanations.</p>
            </div>

            <div className="feature-card">
              <Lightbulb size={23} />
              <h3>Smart Hints</h3>
              <p>Get progressive hints without revealing the answer.</p>
            </div>

            <div className="feature-card">
              <Bug size={23} />
              <h3>Error Detective</h3>
              <p>Find logical mistakes and understand why they happen.</p>
            </div>
          </div>

        </section>
)}
      </main>
    </div>
  )
}

export default App
     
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
