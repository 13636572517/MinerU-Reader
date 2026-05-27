import { useState } from 'react'
import Library from './components/Library.jsx'
import Upload from './components/Upload.jsx'
import Reader from './components/Reader.jsx'
import axios from 'axios'

export default function App() {
  const [view, setView] = useState('library')   // 'library' | 'reading'
  const [showUpload, setShowUpload] = useState(false)
  const [result, setResult] = useState(null)

  const handleOpen = async (book) => {
    try {
      const res = await axios.get(`/api/magazine/result/${book.task_id}`)
      setResult(res.data)
      setView('reading')
    } catch (e) {
      alert('无法加载该书籍，请重试')
    }
  }

  const handleUploadComplete = (resultData) => {
    setShowUpload(false)
    setResult(resultData)
    setView('reading')
  }

  const handleResume = async (book) => {
    try {
      await axios.post(`/api/magazine/resume/${book.task_id}`)
      setShowUpload(false)
    } catch (e) {
      alert('无法恢复翻译任务')
    }
  }

  return (
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column', background: '#f9fafb' }}>
      <header style={{ background: '#1a1a2e', color: 'white', padding: '14px 24px', display: 'flex', alignItems: 'center', gap: '12px' }}>
        <div style={{ cursor: 'pointer' }} onClick={() => setView('library')}>
          <h1 style={{ margin: 0, fontSize: '18px', fontWeight: 700 }}>📚 杂志翻译阅读器</h1>
        </div>
        {view === 'reading' && (
          <button
            onClick={() => setView('library')}
            style={{ marginLeft: 'auto', background: 'rgba(255,255,255,0.15)', border: 'none', color: 'white', padding: '7px 14px', borderRadius: '6px', cursor: 'pointer', fontSize: '13px' }}
          >
            ← 书架
          </button>
        )}
      </header>

      <main style={{ flex: 1, padding: '24px' }}>
        {view === 'library' && (
          <Library
            onOpen={handleOpen}
            onAddBook={() => setShowUpload(true)}
            onResume={handleResume}
          />
        )}
        {view === 'reading' && result && (
          <Reader result={result} />
        )}
      </main>

      {/* Upload modal overlay */}
      {showUpload && (
        <div style={{
          position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.5)',
          display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000,
        }}>
          <div style={{ background: '#f9fafb', borderRadius: '16px', padding: '24px', width: '500px', maxWidth: '90vw', position: 'relative' }}>
            <button
              onClick={() => setShowUpload(false)}
              style={{ position: 'absolute', top: 12, right: 16, background: 'none', border: 'none', fontSize: '20px', cursor: 'pointer', color: '#6b7280' }}
            >×</button>
            <h3 style={{ margin: '0 0 16px', fontSize: '16px' }}>添加杂志</h3>
            <Upload onComplete={handleUploadComplete} />
          </div>
        </div>
      )}
    </div>
  )
}
