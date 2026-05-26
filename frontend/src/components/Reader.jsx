import { useState } from 'react'
import MarkdownPane from './MarkdownPane.jsx'

const VIEW_MODES = [
  { id: 'split', label: '双栏对照' },
  { id: 'zh', label: '仅中文' },
  { id: 'en', label: '仅英文' },
]

const styles = {
  toolbar: {
    display: 'flex',
    alignItems: 'center',
    gap: '8px',
    marginBottom: '16px',
    flexWrap: 'wrap',
  },
  filename: {
    fontWeight: 600,
    fontSize: '15px',
    color: '#374151',
    marginRight: 'auto',
  },
  modeBtn: (active) => ({
    padding: '6px 14px',
    borderRadius: '6px',
    border: '1px solid',
    borderColor: active ? '#4f46e5' : '#d1d5db',
    background: active ? '#4f46e5' : 'white',
    color: active ? 'white' : '#374151',
    cursor: 'pointer',
    fontSize: '13px',
    fontWeight: 500,
  }),
  readerContainer: {
    display: 'flex',
    gap: '16px',
    height: 'calc(100vh - 180px)',
    overflow: 'hidden',
  },
}

export default function Reader({ result }) {
  const [mode, setMode] = useState('split')

  return (
    <div>
      <div style={styles.toolbar}>
        <span style={styles.filename}>{result.filename}</span>
        {VIEW_MODES.map((m) => (
          <button
            key={m.id}
            style={styles.modeBtn(mode === m.id)}
            onClick={() => setMode(m.id)}
          >
            {m.label}
          </button>
        ))}
      </div>

      <div style={styles.readerContainer}>
        {(mode === 'split' || mode === 'en') && (
          <MarkdownPane label="English Original" content={result.en_markdown} />
        )}
        {(mode === 'split' || mode === 'zh') && (
          <MarkdownPane label="中文翻译" content={result.zh_markdown} />
        )}
      </div>
    </div>
  )
}
