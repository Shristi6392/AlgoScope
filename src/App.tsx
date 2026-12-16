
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
import AIExplainer from './components/AIExplainer'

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
) : activePage === 'AI Explainer' ? (
  <AIExplainer />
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
