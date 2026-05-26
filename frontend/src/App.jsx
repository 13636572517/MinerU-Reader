import { useState } from 'react'
import Upload from './components/Upload.jsx'
import Reader from './components/Reader.jsx'

const styles = {
  header: {
    background: '#1a1a2e',
    color: 'white',
    padding: '16px 24px',
    display: 'flex',
    alignItems: 'center',
    gap: '12px',
  },
  title: { margin: 0, fontSize: '20px', fontWeight: 600 },
  subtitle: { margin: 0, fontSize: '13px', opacity: 0.7 },
}

export default function App() {
  const [result, setResult] = useState(null)

  return (
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      <header style={styles.header}>
        <div>
          <h1 style={styles.title}>杂志翻译阅读器</h1>
          <p style={styles.subtitle}>上传英文杂志 PDF，自动翻译为中文对照阅读</p>
        </div>
        {result && (
          <button
            onClick={() => setResult(null)}
            style={{ marginLeft: 'auto', background: 'rgba(255,255,255,0.15)', border: 'none', color: 'white', padding: '8px 16px', borderRadius: '6px', cursor: 'pointer', fontSize: '14px' }}
          >
            ← 重新上传
          </button>
        )}
      </header>

      <main style={{ flex: 1, padding: '24px' }}>
        {result ? (
          <Reader result={result} />
        ) : (
          <Upload onComplete={setResult} />
        )}
      </main>
    </div>
  )
}
