import { useState, useRef, useCallback, useEffect } from 'react'
import MarkdownPane from './MarkdownPane.jsx'

const VIEW_MODES = [
  { id: 'split', label: '双栏对照' },
  { id: 'zh',    label: '仅中文' },
  { id: 'en',    label: '仅英文' },
]

// Returns current page index + intra-page scroll ratio, or global ratio as fallback.
function getScrollInfo(containerEl) {
  const pageDivs = containerEl.querySelectorAll('[data-page-idx]')
  if (pageDivs.length === 0) {
    const max = containerEl.scrollHeight - containerEl.clientHeight
    return { type: 'ratio', ratio: max > 0 ? containerEl.scrollTop / max : 0 }
  }
  const scrollTop = containerEl.scrollTop
  let pageIdx = 0
  for (let i = 0; i < pageDivs.length; i++) {
    if (pageDivs[i].offsetTop <= scrollTop + 60) pageIdx = i
  }
  const pageTop = pageDivs[pageIdx].offsetTop
  const nextTop = pageDivs[pageIdx + 1]?.offsetTop ?? containerEl.scrollHeight
  const pageHeight = nextTop - pageTop
  const intraRatio = pageHeight > 0 ? Math.min(1, (scrollTop - pageTop) / pageHeight) : 0
  return { type: 'page', pageIdx, intraRatio }
}

// Applies scroll info to the target container.
function applyScrollInfo(containerEl, info) {
  if (info.type === 'ratio') {
    containerEl.scrollTop = info.ratio * (containerEl.scrollHeight - containerEl.clientHeight)
    return
  }
  const pageDivs = containerEl.querySelectorAll('[data-page-idx]')
  if (!pageDivs[info.pageIdx]) return
  const pageTop = pageDivs[info.pageIdx].offsetTop
  const nextTop = pageDivs[info.pageIdx + 1]?.offsetTop ?? containerEl.scrollHeight
  containerEl.scrollTop = pageTop + info.intraRatio * (nextTop - pageTop)
}

const PROGRESS_KEY = (taskId) => `reader:progress:${taskId}`

export default function Reader({ result }) {
  const [mode, setMode] = useState('split')
  const enRef = useRef(null)
  const zhRef = useRef(null)
  const scrollSource = useRef(null)
  const sourceTimer = useRef(null)
  const saveTimer = useRef(null)

  // Restore reading progress when document opens or pane layout changes (mode switch)
  useEffect(() => {
    const saved = localStorage.getItem(PROGRESS_KEY(result.task_id))
    if (!saved) return
    let info
    try { info = JSON.parse(saved) } catch { return }
    // Double rAF: wait for DOM layout to be fully computed after paint
    requestAnimationFrame(() => requestAnimationFrame(() => {
      if (enRef.current) applyScrollInfo(enRef.current, info)
      if (zhRef.current) applyScrollInfo(zhRef.current, info)
    }))
  }, [result.task_id, mode])

  const saveProgress = useCallback((containerEl) => {
    clearTimeout(saveTimer.current)
    saveTimer.current = setTimeout(() => {
      if (!containerEl) return
      localStorage.setItem(PROGRESS_KEY(result.task_id), JSON.stringify(getScrollInfo(containerEl)))
    }, 800)
  }, [result.task_id])

  const handleEnScroll = useCallback(() => {
    if (!enRef.current) return
    saveProgress(enRef.current)
    if (!zhRef.current || scrollSource.current === 'zh') return
    scrollSource.current = 'en'
    clearTimeout(sourceTimer.current)
    sourceTimer.current = setTimeout(() => { scrollSource.current = null }, 150)
    applyScrollInfo(zhRef.current, getScrollInfo(enRef.current))
  }, [saveProgress])

  const handleZhScroll = useCallback(() => {
    if (!zhRef.current) return
    saveProgress(zhRef.current)
    if (!enRef.current || scrollSource.current === 'en') return
    scrollSource.current = 'zh'
    clearTimeout(sourceTimer.current)
    sourceTimer.current = setTimeout(() => { scrollSource.current = null }, 150)
    applyScrollInfo(enRef.current, getScrollInfo(zhRef.current))
  }, [saveProgress])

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
            onScroll={handleEnScroll}
          />
        )}
        {(mode === 'split' || mode === 'zh') && (
          <MarkdownPane
            label="中文翻译"
            content={result.zh_markdown}
            scrollRef={zhRef}
            onScroll={handleZhScroll}
          />
        )}
      </div>
    </div>
  )
}
