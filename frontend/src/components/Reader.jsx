import { useState, useRef, useCallback } from 'react'
import MarkdownPane from './MarkdownPane.jsx'

const VIEW_MODES = [
  { id: 'split', label: '双栏对照' },
  { id: 'zh',    label: '仅中文' },
  { id: 'en',    label: '仅英文' },
]

export default function Reader({ result }) {
  const [mode, setMode] = useState('split')
  const enRef = useRef(null)
  const zhRef = useRef(null)
  const syncing = useRef(false)

  const syncScroll = useCallback((from, to) => {
    if (syncing.current || !from || !to) return
    syncing.current = true
    const maxFrom = from.scrollHeight - from.clientHeight
    const ratio = maxFrom > 0 ? from.scrollTop / maxFrom : 0
    to.scrollTop = ratio * (to.scrollHeight - to.clientHeight)
    requestAnimationFrame(() => { syncing.current = false })
  }, [])

  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '16px', flexWrap: 'wrap' }}>
        <span style={{ fontWeight: 600, fontSize: '15px', color: '#374151', marginRight: 'auto' }}>
          {result.filename}
        </span>
        {VIEW_MODES.map(m => (
          <button
            key={m.id}
            onClick={() => setMode(m.id)}
            style={{
              padding: '6px 14px', borderRadius: '6px', border: '1px solid',
              borderColor: mode === m.id ? '#4f46e5' : '#d1d5db',
              background: mode === m.id ? '#4f46e5' : 'white',
              color: mode === m.id ? 'white' : '#374151',
              cursor: 'pointer', fontSize: '13px', fontWeight: 500,
            }}
          >
            {m.label}
          </button>
        ))}
      </div>

      <div style={{ display: 'flex', gap: '16px', height: 'calc(100vh - 180px)', overflow: 'hidden' }}>
        {(mode === 'split' || mode === 'en') && (
          <MarkdownPane
            label="English Original"
            content={result.en_markdown}
            scrollRef={enRef}
            onScroll={() => syncScroll(enRef.current, zhRef.current)}
          />
        )}
        {(mode === 'split' || mode === 'zh') && (
          <MarkdownPane
            label="中文翻译"
            content={result.zh_markdown}
            scrollRef={zhRef}
            onScroll={() => syncScroll(zhRef.current, enRef.current)}
          />
        )}
      </div>
    </div>
  )
}
