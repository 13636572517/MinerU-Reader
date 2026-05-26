import { useState, useRef, useCallback, useEffect } from 'react'
import axios from 'axios'

const POLL_INTERVAL_MS = 2000

const STATUS_MESSAGES = {
  pending: '等待处理...',
  parsing: '正在解析文档结构...',
  translating: '正在翻译内容...',
  done: '处理完成！',
  error: '处理失败',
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
    return (
      <div style={styles.container}>
        <div style={{ background: 'white', borderRadius: '12px', padding: '32px', textAlign: 'center' }}>
          <p style={{ fontSize: '18px', fontWeight: 600, marginBottom: '24px' }}>
            {STATUS_MESSAGES[status.status] || status.status}
          </p>
          <div style={styles.bar}>
            <div style={styles.fill(pct)} />
          </div>
          <p style={styles.msg}>{status.message || `${pct}%`}</p>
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
