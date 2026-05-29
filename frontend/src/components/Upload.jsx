import { useState, useRef, useCallback, useEffect } from 'react'
import axios from 'axios'

const POLL_INTERVAL_MS = 1000

const STEPS = [
  { key: 'parsing',    label: '解析',  detail: 'MinerU pipeline (YOLO + PaddleOCR)' },
  { key: 'translating', label: '翻译', detail: 'Google Translate API' },
  { key: 'done',       label: '完成',  detail: '' },
]

function stepIndex(status) {
  if (status === 'pending')     return -1
  if (status === 'parsing')     return 0
  if (status === 'translating') return 1
  if (status === 'done')        return 2
  return -1
}

const styles = {
  container: { maxWidth: '600px', margin: '0 auto', paddingTop: '48px' },
  dropzone: (active) => ({
    border: `2px dashed ${active ? '#4f46e5' : '#ccc'}`,
    borderRadius: '12px',
    padding: '48px 24px',
    textAlign: 'center',
    cursor: 'pointer',
    background: active ? '#eef2ff' : 'white',
    transition: 'all 0.2s',
  }),
  icon: { fontSize: '48px', marginBottom: '12px' },
  hint: { color: '#888', fontSize: '14px', marginTop: '8px' },
  button: {
    marginTop: '16px',
    background: '#4f46e5',
    color: 'white',
    border: 'none',
    padding: '10px 24px',
    borderRadius: '8px',
    cursor: 'pointer',
    fontSize: '15px',
  },
  bar: {
    height: '8px',
    background: '#e5e7eb',
    borderRadius: '4px',
    overflow: 'hidden',
  },
  fill: (pct) => ({
    height: '100%',
    width: `${pct}%`,
    background: '#4f46e5',
    transition: 'width 0.4s ease',
    borderRadius: '4px',
  }),
  msg: { marginTop: '10px', fontSize: '14px', color: '#555', textAlign: 'center' },
  error: { marginTop: '10px', color: '#dc2626', fontSize: '14px', textAlign: 'center' },
}

export default function Upload({ onComplete }) {
  const [dragActive, setDragActive] = useState(false)
  const [status, setStatus] = useState(null)
  const [error, setError] = useState(null)
  const inputRef = useRef(null)
  const pollRef = useRef(null)

  useEffect(() => {
    return () => {
      if (pollRef.current) clearInterval(pollRef.current)
    }
  }, [])

  const startUpload = useCallback(async (file) => {
    setError(null)
    const form = new FormData()
    form.append('file', file)

    let taskId
    try {
      const res = await axios.post('/api/magazine/upload', form)
      taskId = res.data.task_id
      setStatus({ status: 'pending', progress: 0, message: '' })
    } catch (e) {
      setError(e.response?.data?.detail || '上传失败，请重试')
      return
    }

    pollRef.current = setInterval(async () => {
      try {
        const res = await axios.get(`/api/magazine/status/${taskId}`)
        const job = res.data
        setStatus(job)

        if (job.status === 'done') {
          clearInterval(pollRef.current)
          const resultRes = await axios.get(`/api/magazine/result/${taskId}`)
          onComplete(resultRes.data)
        } else if (job.status === 'error') {
          clearInterval(pollRef.current)
          setError(job.error || '处理失败')
          setStatus(null)
        }
      } catch {
        clearInterval(pollRef.current)
        setError('网络错误，请刷新重试')
        setStatus(null)
      }
    }, POLL_INTERVAL_MS)
  }, [onComplete])

  const handleDrop = useCallback((e) => {
    e.preventDefault()
    setDragActive(false)
    const file = e.dataTransfer.files[0]
    if (file) startUpload(file)
  }, [startUpload])

  const handleFileChange = useCallback((e) => {
    const file = e.target.files[0]
    if (file) startUpload(file)
  }, [startUpload])

  if (status) {
    const pct = status.progress || 0
    const currentStep = stepIndex(status.status)
    return (
      <div style={styles.container}>
        <div style={{ background: 'white', borderRadius: '12px', padding: '28px 32px' }}>

          {/* Step indicator */}
          <div style={{ display: 'flex', alignItems: 'center', marginBottom: '24px' }}>
            {STEPS.map((s, i) => {
              const done = i < currentStep
              const active = i === currentStep
              const color = done ? '#16a34a' : active ? '#4f46e5' : '#d1d5db'
              return (
                <div key={s.key} style={{ display: 'flex', alignItems: 'center', flex: i < STEPS.length - 1 ? 1 : 0 }}>
                  <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', minWidth: '64px' }}>
                    <div style={{
                      width: 28, height: 28, borderRadius: '50%',
                      background: color, color: 'white',
                      display: 'flex', alignItems: 'center', justifyContent: 'center',
                      fontSize: '13px', fontWeight: 700,
                    }}>
                      {done ? '✓' : i + 1}
                    </div>
                    <span style={{ fontSize: '12px', color: active ? '#4f46e5' : '#888', marginTop: 4, fontWeight: active ? 600 : 400 }}>
                      {s.label}
                    </span>
                    {active && s.detail && (
                      <span style={{ fontSize: '10px', color: '#a5b4fc', marginTop: 2, whiteSpace: 'nowrap' }}>{s.detail}</span>
                    )}
                  </div>
                  {i < STEPS.length - 1 && (
                    <div style={{ flex: 1, height: 2, background: done ? '#16a34a' : '#e5e7eb', margin: '0 4px', marginBottom: 20 }} />
                  )}
                </div>
              )
            })}
          </div>

          {/* Progress bar + percentage */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '10px' }}>
            <div style={{ ...styles.bar, flex: 1 }}>
              <div style={styles.fill(pct)} />
            </div>
            <span style={{ fontSize: '15px', fontWeight: 700, color: '#4f46e5', minWidth: '40px', textAlign: 'right' }}>{pct}%</span>
          </div>

          {/* Detailed message */}
          <p style={{ ...styles.msg, textAlign: 'left', fontSize: '13px', minHeight: '20px' }}>
            {status.message || '处理中...'}
          </p>
        </div>
      </div>
    )
  }

  return (
    <div style={styles.container}>
      <div
        style={styles.dropzone(dragActive)}
        onDragEnter={(e) => { e.preventDefault(); setDragActive(true) }}
        onDragOver={(e) => e.preventDefault()}
        onDragLeave={() => setDragActive(false)}
        onDrop={handleDrop}
        onClick={() => inputRef.current?.click()}
      >
        <div style={styles.icon}>📄</div>
        <p style={{ margin: 0, fontSize: '16px', fontWeight: 500 }}>拖拽 PDF 文件到此处，或点击选择</p>
        <p style={styles.hint}>支持 PDF、PNG、JPG 格式</p>
        <button style={styles.button} onClick={(e) => { e.stopPropagation(); inputRef.current?.click() }}>
          选择文件
        </button>
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.png,.jpg,.jpeg"
          style={{ display: 'none' }}
          onChange={handleFileChange}
        />
      </div>
      {error && <p style={styles.error}>{error}</p>}
    </div>
  )
}
