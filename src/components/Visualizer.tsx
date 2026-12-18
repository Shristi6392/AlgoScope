import Editor, { loader } from '@monaco-editor/react'
import * as monaco from 'monaco-editor'
import { useEffect, useRef, useState } from 'react'
import {
  Play,
  Pause,
  SkipBack,
  SkipForward,
  RotateCcw,
} from 'lucide-react'

loader.config({ monaco })

const initialCode = `#include <iostream>
using namespace std;

int main() {
    int arr[4] = {10, 20, 30, 40};

    arr[1] = 99;
    arr[2] += 5;

    for (int i = 0; i < 4; i++) {
        cout << arr[i] << " ";
    }

    return 0;
}`

type VariableState = {
  value: unknown
  initialized: boolean
  type: string
}

type CallStackFrame = {
  frame_id: number
  function: string
  args: Record<string, number>
  locals: Record<string, { value: unknown; type: string }>
  return_value: number | null
}

type ExecutionStep = {
  step_index: number
  line: number
  event: string
  function: string
  description: string
  branch: string | null
  result: boolean | null
  loop_type: string | null
  loop_id: number | null
  iteration: number | null
  changed_index: number | null
  changed_row: number | null
  changed_col: number | null
  variables: Record<string, VariableState>
  frame_id?: number | null
  call_stack?: CallStackFrame[]
  popped_frame?: CallStackFrame | null
}

type ExecutionTrace = {
  status: string
  error: string | null
  total_steps: number
  steps: ExecutionStep[]
}

type RunResponse = {
  status: string
  output: string
  error: string
  execution_trace: ExecutionTrace
  detail?: string
}

function formatValue(value: unknown): string {
  if (Array.isArray(value)) {
    return `[${value.join(', ')}]`
  }

  if (value === null) return 'null'

  if (typeof value === 'object') {
    return JSON.stringify(value)
  }

  return String(value)
}

function formatEvent(event: string): string {
  return event
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (letter) => letter.toUpperCase())
}

type BinaryTreeNode = {
  id: number
  value: number
  left: number | null
  right: number | null
}

type PositionedTreeNode = BinaryTreeNode & {
  x: number
  y: number
  depth: number
}

function layoutBinaryTree(
  root: number | null,
  nodes: BinaryTreeNode[]
): PositionedTreeNode[] {
  const nodeMap = new Map(nodes.map((node) => [node.id, node]))
  const visited = new Set<number>()
  const positioned: PositionedTreeNode[] = []
  let cursor = 0

  const visit = (id: number | null, depth: number) => {
    if (id === null || visited.has(id)) return

    const node = nodeMap.get(id)
    if (!node) return

    visited.add(id)
    visit(node.left, depth + 1)

    positioned.push({
      ...node,
      x: 80 + cursor * 130,
      y: 65 + depth * 112,
      depth,
    })

    cursor += 1
    visit(node.right, depth + 1)
  }

  visit(root, 0)
  return positioned
}

function Visualizer() {
  const editorRef = useRef<monaco.editor.IStandaloneCodeEditor | null>(null)
  const decorationsRef = useRef<string[]>([])

  const [code, setCode] = useState(initialCode)
  const [currentStep, setCurrentStep] = useState(0)
  const [isPlaying, setIsPlaying] = useState(false)
  const [playbackSpeed, setPlaybackSpeed] = useState(1)
  const [sending, setSending] = useState(false)
  const [apiMessage, setApiMessage] = useState('')
  const [executionOutput, setExecutionOutput] = useState('')
  const [executionError, setExecutionError] = useState('')
  const [executionStatus, setExecutionStatus] = useState('')
  const [executionTrace, setExecutionTrace] =
    useState<ExecutionTrace | null>(null)

  const steps = executionTrace?.steps ?? []
  const activeStep = steps[currentStep] ?? null

  const callStack = activeStep?.call_stack ?? []
  const activeFrame = callStack.length > 0
    ? callStack[callStack.length - 1]
    : null

  const variables = activeStep?.variables ?? {}

  const variableEntries = Object.entries(variables)

  const linkedListEntries = variableEntries.filter(([, variable]) =>
    variable.type === 'linked_list<int>'
  )

  const binaryTreeEntries = variableEntries.filter(([, variable]) =>
    variable.type === 'binary_tree<int>'
  )

  const graphEntries = variableEntries.filter(([, variable]) =>
    variable.type === 'graph<int>'
  )

  const arrayEntries = variableEntries.filter(([, variable]) =>
    Array.isArray(variable.value)
  )

  const scalarEntries = variableEntries.filter(([, variable]) =>
    !Array.isArray(variable.value) &&
    variable.type !== 'linked_list<int>' &&
    variable.type !== 'binary_tree<int>' &&
    variable.type !== 'graph<int>'
  )

  const sendCodeToBackend = async () => {
    setIsPlaying(false)
    setSending(true)
    setApiMessage('')
    setExecutionTrace(null)
    setCurrentStep(0)
    setExecutionOutput('')
    setExecutionError('')
    setExecutionStatus('')

    try {
      const response = await fetch('http://127.0.0.1:8000/code/run', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          code,
          input: '',
          language: 'cpp',
        }),
      })

      const data = (await response.json()) as RunResponse

      if (!response.ok) {
        throw new Error(
          data.detail || data.error || 'Failed to execute C++ code'
        )
      }

      setExecutionStatus(data.status ?? '')
      setExecutionOutput(data.output ?? '')
      setExecutionError(data.error ?? '')

      if (data.execution_trace) {
        setExecutionTrace(data.execution_trace)
      } else {
        setApiMessage('Execution completed, but no trace was returned.')
      }
    } catch (error) {
      setApiMessage(
        error instanceof Error
          ? error.message
          : 'Backend connection failed'
      )
    } finally {
      setSending(false)
    }
  }

  useEffect(() => {
    if (!editorRef.current) return

    const line = activeStep?.line ?? 0

    const validLine =
      line > 0 &&
      line <= (editorRef.current.getModel()?.getLineCount() ?? 0)

    const decorations = validLine
      ? [
          {
            range: new monaco.Range(line, 1, line, 1),
            options: {
              isWholeLine: true,
              className: 'executing-line',
              glyphMarginClassName: 'executing-glyph',
            },
          },
        ]
      : []

    decorationsRef.current = editorRef.current.deltaDecorations(
      decorationsRef.current,
      decorations
    )

    if (validLine) {
      editorRef.current.revealLineInCenterIfOutsideViewport(line)
    }
  }, [currentStep, executionTrace])

  useEffect(() => {
    if (!isPlaying || steps.length === 0) return

    if (currentStep >= steps.length - 1) {
      setIsPlaying(false)
      return
    }

    const timer = window.setInterval(() => {
      setCurrentStep((previous) => {
        if (previous >= steps.length - 1) {
          setIsPlaying(false)
          return previous
        }

        return previous + 1
      })
    }, 1000 / playbackSpeed)

    return () => window.clearInterval(timer)
  }, [isPlaying, currentStep, steps.length, playbackSpeed])

  const resetExecution = () => {
    setIsPlaying(false)
    setCurrentStep(0)
  }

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
            glyphMargin: true,
          }}
        />
      </div>

      <div className="backend-controls">
        <button
          className="primary-button"
          onClick={sendCodeToBackend}
          disabled={sending}
        >
          <Play size={15} />
          {sending ? 'Executing...' : 'Run C++ Code'}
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

      {executionTrace && (
        <>
          <div className="flow-visualizer">
            <div className="array-heading">
              <h3>Execution Flow</h3>
              <span>
                {steps.length} EVENTS
              </span>
            </div>

            {steps.length > 0 ? (
              <div className="flow-steps">
                {steps.map((step, index) => (
                  <div
                    key={`${step.step_index}-${index}`}
                    className={`flow-step ${
                      currentStep === index ? 'flow-active' : ''
                    } ${
                      currentStep > index ? 'flow-completed' : ''
                    }`}
                    onClick={() => {
                      setIsPlaying(false)
                      setCurrentStep(index)
                    }}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(event) => {
                      if (event.key === 'Enter' || event.key === ' ') {
                        setIsPlaying(false)
                        setCurrentStep(index)
                      }
                    }}
                  >
                    <div className="flow-number">
                      {currentStep > index ? '✓' : index + 1}
                    </div>

                    <div>
                      <strong>{formatEvent(step.event)}</strong>
                      <p>Line {step.line}</p>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="array-status">
                No runtime events were captured for this program.
              </p>
            )}
          </div>

          <div className="call-stack-visualizer">
            <div className="array-heading">
              <h3>
                <span className="call-stack-heading-icon">▤</span>
                Call Stack
              </h3>
              <span>
                {callStack.length} ACTIVE FRAME{callStack.length === 1 ? '' : 'S'}
              </span>
            </div>

            <div className="call-stack-content">
              <div className="call-stack-list">
                {callStack.length > 0 ? (
                  [...callStack].reverse().map((frame, index) => {
                    const isActive = frame.frame_id === activeFrame?.frame_id
                    const args = Object.entries(frame.args ?? {})
                    const locals = Object.entries(frame.locals ?? {})

                    return (
                      <div
                        key={frame.frame_id}
                        className={`call-stack-frame ${
                          isActive ? 'call-frame-active' : ''
                        }`}
                      >
                        <div className="call-frame-header">
                          <div className="call-frame-function">
                            <span className="call-frame-symbol">ƒ</span>
                            <strong>{frame.function}()</strong>
                            {isActive && (
                              <span className="call-frame-active-label">
                                ACTIVE
                              </span>
                            )}
                          </div>
                          <span className="call-frame-id">
                            #{frame.frame_id}
                          </span>
                        </div>

                        <div className="call-frame-details">
                          <div className="call-frame-section">
                            <span className="call-frame-label">ARGUMENTS</span>
                            {args.length > 0 ? (
                              <div className="call-frame-values">
                                {args.map(([name, value]) => (
                                  <span className="call-frame-value" key={name}>
                                    <span>{name}</span>
                                    <strong>{formatValue(value)}</strong>
                                  </span>
                                ))}
                              </div>
                            ) : (
                              <span className="call-frame-muted">No arguments</span>
                            )}
                          </div>

                          <div className="call-frame-section">
                            <span className="call-frame-label">LOCAL VARIABLES</span>
                            {locals.length > 0 ? (
                              <div className="call-frame-values">
                                {locals.map(([name, variable]) => (
                                  <span className="call-frame-value" key={name}>
                                    <span>
                                      {name}
                                      <small>{variable.type}</small>
                                    </span>
                                    <strong>{formatValue(variable.value)}</strong>
                                  </span>
                                ))}
                              </div>
                            ) : (
                              <span className="call-frame-muted">No local variables yet</span>
                            )}
                          </div>
                        </div>

                        {frame.return_value !== null &&
                          frame.return_value !== undefined && (
                            <div className="call-frame-return">
                              <span>RETURN VALUE</span>
                              <strong>{formatValue(frame.return_value)}</strong>
                            </div>
                          )}
                      </div>
                    )
                  })
                ) : (
                  <div className="call-stack-empty">
                    <span className="call-stack-empty-icon">↳</span>
                    <strong>No active function frames</strong>
                    <p>Run a program with function calls to visualize its call stack.</p>
                  </div>
                )}
              </div>

              {activeStep?.event === 'function_exit' &&
                activeStep.popped_frame && (
                  <div className="call-stack-returned">
                    <div className="call-stack-returned-heading">
                      <span>↗</span>
                      JUST RETURNED
                    </div>
                    <div className="call-stack-returned-body">
                      <strong>{activeStep.popped_frame.function}()</strong>
                      <span>
                        Frame #{activeStep.popped_frame.frame_id} completed
                      </span>
                    </div>
                  </div>
                )}
            </div>

            <div className="call-stack-footer">
              <span>
                {activeFrame
                  ? `Currently executing: ${activeFrame.function}()`
                  : 'Call stack is empty'}
              </span>
              <span>FRAME DEPTH · {callStack.length}</span>
            </div>
          </div>

          {arrayEntries.map(([name, variable]) => {
            const isStack = variable.type === 'stack<int>'
            const isQueue = variable.type === 'queue<int>'
            const isPriorityQueue = variable.type === 'priority_queue<int>'
            const isVector = variable.type === 'vector<int>'
            const isMap = variable.type === 'map<int,int>'
            const isSet = variable.type === 'set<int>'
            const isMatrix = variable.type === 'int[][]'
            const values = variable.value as unknown[]
            const matrixValues = values as unknown[][]

            return (
              <div className="array-visualizer" key={name}>
                <div className="array-heading">
                  <h3>
                    {isMatrix
                      ? '2D Matrix Visualization'
                      : isStack
                      ? 'Stack Visualization'
                      : isQueue
                        ? 'Queue Visualization'
                        : isPriorityQueue
                          ? 'Priority Queue / Max-Heap'
                        : isVector
                          ? 'Vector Visualization'
                          : isMap
                            ? 'Map Visualization'
                            : isSet
                              ? 'Set Visualization'
                              : 'Array Visualization'}
                  </h3>
                  <span>
                    {isMatrix
                      ? `${name} (${matrixValues.length} × ${matrixValues[0]?.length ?? 0})`
                      : isStack
                      ? `${name} (stack)`
                      : isQueue
                        ? `${name} (queue)`
                        : isPriorityQueue
                          ? `${name} (max-heap)`
                        : isVector
                          ? `${name} (vector)`
                          : isMap
                            ? `${name} (map<int, int>)`
                            : isSet
                              ? `${name} (set<int>)`
                              : `${name}[]`}
                  </span>
                </div>

                {isMatrix ? (
                  <div className="matrix-grid-wrapper">
                    <div
                      className="matrix-column-labels"
                      style={{
                        gridTemplateColumns: `76px repeat(${matrixValues[0]?.length ?? 0}, minmax(76px, 92px))`,
                      }}
                    >
                      <span className="matrix-corner-label">INDEX</span>
                      {matrixValues[0]?.map((_, colIndex) => (
                        <span className="matrix-axis-label" key={colIndex}>
                          COL {colIndex}
                        </span>
                      ))}
                    </div>

                    {matrixValues.map((row, rowIndex) => (
                      <div
                        className="matrix-row"
                        key={rowIndex}
                        style={{
                          gridTemplateColumns: `76px repeat(${row.length}, minmax(76px, 92px))`,
                        }}
                      >
                        <span className="matrix-axis-label matrix-row-label">
                          ROW {rowIndex}
                        </span>

                        {row.map((value, colIndex) => {
                          const isActiveCell =
                            activeStep?.event === 'matrix_update' &&
                            activeStep.changed_row === rowIndex &&
                            activeStep.changed_col === colIndex

                          return (
                            <div
                              key={`${rowIndex}-${colIndex}`}
                              className={`matrix-cell ${
                                isActiveCell ? 'selected' : ''
                              }`}
                            >
                              <span className="matrix-cell-index">
                                [{rowIndex}][{colIndex}]
                              </span>
                              <strong>{formatValue(value)}</strong>
                            </div>
                          )
                        })}
                      </div>
                    ))}
                  </div>
                ) : (
                <div className={`array-cells ${
                  isStack ? 'stack-cells' :
                  isQueue ? 'queue-cells' :
                  isPriorityQueue ? 'priority-queue-cells' :
                  isMap ? 'map-cells' :
                  isSet ? 'set-cells' : ''
                }`}>
                  {values.length === 0 && (isStack || isQueue || isPriorityQueue) ? (
                    <div className="stack-empty">
                      {isPriorityQueue ? 'Priority queue is empty' : isQueue ? 'Queue is empty' : 'Stack is empty'}
                    </div>
                  ) : (
                    values.map((value, index) => {
                      const mapEntry = isMap ? value as [number, number] : null

                      return (
                        <div
                          key={index}
                          className={`array-cell ${
                            isStack ? 'stack-cell' :
                            isQueue ? 'queue-cell' :
                            isPriorityQueue ? 'priority-queue-cell' :
                            isMap ? 'map-cell' :
                            isSet ? 'set-cell' : ''
                          } ${
                            isStack && index === 0 && activeStep?.event === 'stack_update'
                              ? 'selected'
                              : isQueue && (
                                  (index === 0 || index === values.length - 1) &&
                                  activeStep?.event === 'queue_update'
                                )
                                ? 'selected'
                                : isPriorityQueue && activeStep?.event === 'priority_queue_update'
                                  ? 'selected'
                                  : isMap && activeStep?.event === 'map_update'
                                  ? 'selected'
                                  : isSet && activeStep?.event === 'set_update'
                                    ? 'selected'
                                    : !isStack && !isQueue && !isMap && !isSet &&
                                        activeStep?.changed_index === index
                                      ? 'selected'
                                      : ''
                          }`}
                        >
                          {isMap && mapEntry ? (
                            <>
                              <span className="map-key-label">KEY</span>
                              <strong>{mapEntry[0]}</strong>
                              <span className="map-value-label">VALUE</span>
                              <strong>{mapEntry[1]}</strong>
                            </>
                          ) : isSet ? (
                            <>
                              <span className="array-index">ELEMENT {index + 1}</span>
                              <strong>{formatValue(value)}</strong>
                            </>
                          ) : (
                            <>
                              {isStack && index === 0 ? (
                                <span className="stack-top-label">TOP</span>
                              ) : isPriorityQueue && index === 0 ? (
                                <span className="priority-queue-top-label">TOP</span>
                              ) : isQueue && index === 0 ? (
                                <span className="queue-end-label">FRONT</span>
                              ) : isQueue && index === values.length - 1 ? (
                                <span className="queue-end-label">REAR</span>
                              ) : (
                                <span className="array-index">{index}</span>
                              )}
                              <strong>{formatValue(value)}</strong>
                            </>
                          )}
                        </div>
                      )
                    })
                  )}
                </div>
                )}

                <p className="array-status">
                  {isMatrix
                    ? activeStep?.event === 'matrix_update'
                      ? activeStep.description
                      : 'Matrix layout: rows × columns'
                    : isStack
                    ? activeStep?.event === 'stack_update'
                      ? activeStep.description
                      : 'Current stack state (top to bottom)'
                    : isQueue
                      ? activeStep?.event === 'queue_update'
                        ? activeStep.description
                        : 'Queue order: FRONT → REAR'
                      : isPriorityQueue
                        ? activeStep?.event === 'priority_queue_update'
                          ? activeStep.description
                          : 'Max-heap order: highest priority → lowest priority'
                      : isVector
                        ? activeStep?.event === 'vector_update'
                          ? activeStep.description
                          : 'Current vector state'
                        : isMap
                          ? activeStep?.event === 'map_update'
                            ? activeStep.description
                            : 'Map entries ordered by key'
                          : isSet
                            ? activeStep?.event === 'set_update'
                              ? activeStep.description
                              : 'Sorted unique set elements'
                            : activeStep?.changed_index !== null &&
                                activeStep?.changed_index !== undefined
                              ? `Changed index: ${activeStep.changed_index}`
                              : 'Array initialized'}
                </p>
              </div>
            )
          })}

          {linkedListEntries.map(([name, variable]) => {
            const list = variable.value as {
              head: number | null
              nodes: { id: number; value: number; next: number | null }[]
              has_cycle: boolean
            }
            const nodes = Array.isArray(list?.nodes) ? list.nodes : []

            return (
              <div className="array-visualizer linked-list-visualizer" key={name}>
                <div className="array-heading">
                  <h3>Linked List Visualization</h3>
                  <span>{name} · SINGLY LINKED</span>
                </div>

                <div className="linked-list-head-row">
                  <span className="linked-list-head-label">HEAD</span>
                  <span className="linked-list-pointer">
                    {list?.head == null ? 'NULL' : `NODE #${list.head}`}
                  </span>
                  {list?.has_cycle && (
                    <span className="linked-list-cycle">CYCLE DETECTED</span>
                  )}
                </div>

                {nodes.length > 0 ? (
                  <div className="linked-list-track">
                    {nodes.map((node, index) => (
                      <div className="linked-list-sequence-item" key={node.id}>
                        <div
                          className="linked-list-node"
                          style={{ animationDelay: `${index * 70}ms` }}
                        >
                          <span className="linked-list-node-id">NODE #{node.id}</span>
                          <strong>{node.value}</strong>
                          <span className="linked-list-next">
                            next: {node.next === null ? 'NULL' : `#${node.next}`}
                          </span>
                        </div>
                        <div className="linked-list-arrow" aria-hidden="true">
                          <span>→</span>
                          <small>{node.next === null ? 'NULL' : `#${node.next}`}</small>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="linked-list-empty">
                    Linked list is empty · HEAD → NULL
                  </div>
                )}

                <p className="array-status">
                  {activeStep?.event === 'linked_list_update'
                    ? activeStep.description
                    : `Current linked-list state · ${nodes.length} node${nodes.length === 1 ? '' : 's'}`}
                </p>
              </div>
            )
          })}

          {graphEntries.map(([name, variable]) => {
            const graph = variable.value as {
              vertices: number
              adjacency: number[][]
            }

            const vertexCount = Number.isInteger(graph?.vertices)
              ? Math.max(0, graph.vertices)
              : 0
            const adjacency = Array.isArray(graph?.adjacency)
              ? graph.adjacency
              : []

            const width = 640
            const height = 430
            const centerX = width / 2
            const centerY = height / 2
            const radius = Math.min(155, 75 + vertexCount * 13)

            const positions = Array.from(
              { length: vertexCount },
              (_, id) => {
                const angle = -Math.PI / 2 + (2 * Math.PI * id) / Math.max(1, vertexCount)
                return {
                  id,
                  x: centerX + radius * Math.cos(angle),
                  y: centerY + radius * Math.sin(angle),
                }
              }
            )

            const positionMap = new Map(
              positions.map((point) => [point.id, point])
            )

            const previousGraph = (
              currentStep > 0
                ? steps[currentStep - 1]?.variables[name]?.value
                : null
            ) as { adjacency?: number[][] } | null

            const previousAdjacency = previousGraph?.adjacency ?? []

            const edges = new Map<string, {
              from: number
              to: number
              active: boolean
            }>()

            adjacency.forEach((neighbors, from) => {
              if (!Array.isArray(neighbors)) return

              neighbors.forEach((to) => {
                if (!Number.isInteger(to) || to < 0 || to >= vertexCount) return

                const low = Math.min(from, to)
                const high = Math.max(from, to)
                const key = `${low}-${high}`

                const existed = (previousAdjacency[low] ?? []).includes(high) ||
                  (previousAdjacency[high] ?? []).includes(low)

                if (!edges.has(key)) {
                  edges.set(key, {
                    from: low,
                    to: high,
                    active: !existed && activeStep?.event === 'graph_update',
                  })
                }
              })
            })

            const changedVertices = new Set<number>()

            if (activeStep?.event === 'graph_update') {
              adjacency.forEach((neighbors, vertex) => {
                const previous = previousAdjacency[vertex] ?? []
                if (JSON.stringify(neighbors) !== JSON.stringify(previous)) {
                  changedVertices.add(vertex)
                  neighbors.forEach((neighbor) => changedVertices.add(neighbor))
                }
              })
            }

            return (
              <div className="array-visualizer graph-visualizer" key={name}>
                <div className="array-heading">
                  <h3>Graph Visualization</h3>
                  <span>{name} · ADJACENCY LIST</span>
                </div>

                <div className="graph-meta">
                  <span>{vertexCount} VERTICES</span>
                  <span>{edges.size} CONNECTIONS</span>
                  <span>UNDIRECTED VIEW</span>
                </div>

                {vertexCount > 0 ? (
                  <div className="graph-canvas">
                    <svg
                      className="graph-svg"
                      viewBox={`0 0 ${width} ${height}`}
                      role="img"
                      aria-label={`Graph with ${vertexCount} vertices and ${edges.size} connections`}
                    >
                      {Array.from(edges.values()).map((edge) => {
                        const from = positionMap.get(edge.from)
                        const to = positionMap.get(edge.to)
                        if (!from || !to) return null

                        if (edge.from === edge.to) {
                          return (
                            <circle
                              key={`${edge.from}-${edge.to}`}
                              className="graph-self-loop"
                              cx={from.x}
                              cy={from.y - 28}
                              r="17"
                            />
                          )
                        }

                        return (
                          <line
                            key={`${edge.from}-${edge.to}`}
                            className={`graph-edge ${edge.active ? 'graph-edge-active' : ''}`}
                            x1={from.x}
                            y1={from.y}
                            x2={to.x}
                            y2={to.y}
                          />
                        )
                      })}

                      {positions.map((point, index) => (
                        <g
                          key={point.id}
                          className={`graph-node ${changedVertices.has(point.id) ? 'graph-node-active' : ''}`}
                          style={{ animationDelay: `${index * 65}ms` }}
                        >
                          <circle cx={point.x} cy={point.y} r="27" />
                          <text
                            className="graph-node-value"
                            x={point.x}
                            y={point.y + 5}
                            textAnchor="middle"
                          >
                            {point.id}
                          </text>
                          <text
                            className="graph-node-label"
                            x={point.x}
                            y={point.y + 43}
                            textAnchor="middle"
                          >
                            V{point.id}
                          </text>
                        </g>
                      ))}
                    </svg>
                  </div>
                ) : (
                  <div className="graph-empty">
                    No vertices in this graph.
                  </div>
                )}

                <div className="graph-adjacency">
                  <div className="graph-adjacency-heading">
                    <strong>ADJACENCY LIST</strong>
                    <span>LIVE STATE</span>
                  </div>

                  <div className="graph-adjacency-grid">
                    {adjacency.map((neighbors, vertex) => (
                      <div className="graph-adjacency-row" key={vertex}>
                        <span className="graph-adjacency-vertex">{vertex}</span>
                        <span className="graph-adjacency-arrow">→</span>
                        <span className="graph-adjacency-neighbors">
                          {Array.isArray(neighbors) && neighbors.length > 0
                            ? neighbors.join(', ')
                            : '∅'}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>

                <p className="array-status">
                  {activeStep?.event === 'graph_update'
                    ? activeStep.description
                    : `Current graph state · ${vertexCount} vertices · ${edges.size} connections`}
                </p>
              </div>
            )
          })}

          {binaryTreeEntries.map(([name, variable]) => {
            const tree = variable.value as {
              root: number | null
              nodes: BinaryTreeNode[]
            }

            const nodes = Array.isArray(tree?.nodes) ? tree.nodes : []
            const positionedNodes = layoutBinaryTree(tree?.root ?? null, nodes)
            const positionMap = new Map(
              positionedNodes.map((node) => [node.id, node])
            )

            const maxDepth = Math.max(
              0,
              ...positionedNodes.map((node) => node.depth)
            )
            const svgWidth = Math.max(640, positionedNodes.length * 130 + 30)
            const svgHeight = Math.max(150, (maxDepth + 1) * 112 + 45)

            const previousTree = (
              currentStep > 0
                ? steps[currentStep - 1]?.variables[name]?.value
                : null
            ) as { nodes?: BinaryTreeNode[] } | null

            const previousMap = new Map(
              (previousTree?.nodes ?? []).map((node) => [node.id, node])
            )

            const changedNodeIds = new Set(
              activeStep?.event === 'tree_update'
                ? nodes
                    .filter((node) => {
                      const previous = previousMap.get(node.id)
                      return (
                        !previous ||
                        previous.value !== node.value ||
                        previous.left !== node.left ||
                        previous.right !== node.right
                      )
                    })
                    .map((node) => node.id)
                : []
            )

            return (
              <div className="array-visualizer binary-tree-visualizer" key={name}>
                <div className="array-heading">
                  <h3>Binary Tree Visualization</h3>
                  <span>{name} · BINARY TREE</span>
                </div>

                <div className="binary-tree-meta">
                  <span className="binary-tree-root-label">ROOT</span>
                  <span className="binary-tree-root-value">
                    {tree?.root == null ? 'NULL' : `NODE #${tree.root}`}
                  </span>
                  <span className="binary-tree-count">
                    {nodes.length} NODE{nodes.length === 1 ? '' : 'S'}
                  </span>
                </div>

                {positionedNodes.length > 0 ? (
                  <div className="binary-tree-canvas">
                    <svg
                      className="binary-tree-svg"
                      viewBox={`0 0 ${svgWidth} ${svgHeight}`}
                      width={svgWidth}
                      height={svgHeight}
                      role="img"
                      aria-label={`Binary tree containing ${nodes.length} nodes`}
                    >
                      {positionedNodes.map((node) => {
                        const children = [
                          { id: node.left, label: 'L' },
                          { id: node.right, label: 'R' },
                        ]

                        return children.map(({ id, label }) => {
                          if (id === null) return null

                          const child = positionMap.get(id)
                          if (!child) return null

                          const midX = (node.x + child.x) / 2
                          const midY = (node.y + child.y) / 2

                          return (
                            <g key={`${node.id}-${label}-${id}`}>
                              <line
                                className="binary-tree-edge"
                                x1={node.x}
                                y1={node.y + 30}
                                x2={child.x}
                                y2={child.y - 30}
                              />
                              <text
                                className="binary-tree-edge-label"
                                x={midX + (label === 'L' ? -9 : 9)}
                                y={midY - 5}
                                textAnchor="middle"
                              >
                                {label}
                              </text>
                            </g>
                          )
                        })
                      })}

                      {positionedNodes.map((node, index) => (
                        <g
                          key={node.id}
                          className={`binary-tree-node ${
                            changedNodeIds.has(node.id) ? 'tree-node-active' : ''
                          }`}
                          style={{ animationDelay: `${index * 65}ms` }}
                        >
                          {node.id === tree.root && (
                            <text
                              className="binary-tree-root-caption"
                              x={node.x}
                              y={node.y - 43}
                              textAnchor="middle"
                            >
                              ROOT
                            </text>
                          )}

                          <circle
                            cx={node.x}
                            cy={node.y}
                            r="29"
                          />

                          <text
                            className="binary-tree-node-value"
                            x={node.x}
                            y={node.y + 6}
                            textAnchor="middle"
                          >
                            {node.value}
                          </text>

                          <text
                            className="binary-tree-node-id"
                            x={node.x}
                            y={node.y + 46}
                            textAnchor="middle"
                          >
                            #{node.id}
                          </text>
                        </g>
                      ))}
                    </svg>
                  </div>
                ) : (
                  <div className="binary-tree-empty">
                    Tree is empty · ROOT → NULL
                  </div>
                )}

                <p className="array-status">
                  {activeStep?.event === 'tree_update'
                    ? activeStep.description
                    : `Current binary-tree state · ${nodes.length} node${nodes.length === 1 ? '' : 's'}`}
                </p>
              </div>
            )
          })}

          <div className="execution-panel">
            <h3>Execution Controls</h3>

            <div className="execution-buttons">
              <button
                onClick={resetExecution}
                disabled={steps.length === 0 || currentStep === 0}
              >
                <RotateCcw size={15} /> Reset
              </button>

              <button
                onClick={() => {
                  setIsPlaying(false)
                  setCurrentStep((step) => Math.max(0, step - 1))
                }}
                disabled={currentStep === 0 || steps.length === 0}
              >
                <SkipBack size={15} /> Previous
              </button>

              <button
                className="primary-button"
                onClick={() => {
                  if (currentStep >= steps.length - 1) {
                    setCurrentStep(0)
                    setIsPlaying(true)
                  } else {
                    setIsPlaying((playing) => !playing)
                  }
                }}
                disabled={steps.length === 0}
              >
                {isPlaying ? <Pause size={15} /> : <Play size={15} />}
                {isPlaying ? 'Pause' : currentStep >= steps.length - 1 ? 'Replay' : 'Play'}
              </button>

              <label className="playback-speed">
                Speed
                <select
                  value={playbackSpeed}
                  onChange={(event) => setPlaybackSpeed(Number(event.target.value))}
                >
                  <option value={0.5}>0.5×</option>
                  <option value={1}>1×</option>
                  <option value={2}>2×</option>
                </select>
              </label>

              <button
                onClick={() => {
                  setIsPlaying(false)
                  setCurrentStep((step) =>
                    Math.min(steps.length - 1, step + 1)
                  )
                }}
                disabled={
                  steps.length === 0 ||
                  currentStep >= steps.length - 1
                }
              >
                <SkipForward size={15} /> Forward
              </button>
            </div>

            <div className="step-display">
              <h3>Live Variables</h3>

              {scalarEntries.length > 0 ? (
                <div className="variable-grid">
                  {scalarEntries.map(([name, variable]) => (
                    <div className="variable-card" key={name}>
                      <span>{name} · {variable.type}</span>
                      <strong>{formatValue(variable.value)}</strong>

                      {typeof variable.value === 'string' && (
                        <div className="string-character-strip">
                          {Array.from(variable.value).map((character, index) => (
                            <div
                              className="string-character"
                              key={`${index}-${character}`}
                              title={`Character ${index}`}
                              style={{ animationDelay: `${index * 45}ms` }}
                            >
                              {character === ' ' ? '\u00A0' : character}
                              <small>{index}</small>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="array-status">
                  No scalar variables in this snapshot.
                </p>
              )}

              <div className="execution-explanation">
                <span className="calculation-label">CURRENT EVENT</span>
                <h4>
                  {activeStep
                    ? formatEvent(activeStep.event)
                    : 'Execution finished'}
                </h4>
                <p>
                  {activeStep?.description ||
                    'No execution event selected.'}
                </p>
                {activeStep?.branch && (
                  <p>Branch: {activeStep.branch}</p>
                )}
                {activeStep?.loop_type && (
                  <p>
                    Loop: {activeStep.loop_type}
                    {activeStep.iteration !== null
                      ? ` · Iteration ${activeStep.iteration}`
                      : ''}
                  </p>
                )}
              </div>

              <p className="step-counter">
                Step {steps.length > 0 ? currentStep + 1 : 0} of {steps.length}
              </p>
            </div>
          </div>
        </>
      )}
    </div>
  )
}

export default Visualizer
