const STATUS_COLORS = {
  done: '#16a34a',
  translating: '#4f46e5',
  parsing: '#f59e0b',
  error: '#dc2626',
  pending: '#9ca3af',
}

const STATUS_LABELS = {
  done: '已完成',
  translating: '翻译中',
  parsing: '解析中',
  error: '失败',
  pending: '等待中',
}

export default function BookCard({ book, onOpen, onResume }) {
  const color = STATUS_COLORS[book.status] || '#9ca3af'
  const isDone = book.status === 'done'
  const isResumable = ['error', 'translating', 'parsing'].includes(book.status)
  const title = book.filename.replace(/\.(pdf|PDF)$/, '').replace(/_/g, ' ')

  return (
    <div style={{
      background: 'white',
      borderRadius: '12px',
      padding: '16px',
      boxShadow: '0 1px 4px rgba(0,0,0,0.08)',
      display: 'flex',
      flexDirection: 'column',
      gap: '10px',
      transition: 'box-shadow 0.2s',
      cursor: isDone ? 'pointer' : 'default',
    }}
      onClick={() => isDone && onOpen(book)}
    >
      {/* Status badge */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <span style={{
          fontSize: '11px', fontWeight: 600, padding: '2px 8px',
          borderRadius: '20px', background: color + '22', color,
        }}>
          {STATUS_LABELS[book.status] || book.status}
        </span>
        {book.progress > 0 && book.status !== 'done' && (
          <span style={{ fontSize: '11px', color: '#9ca3af' }}>{book.progress}%</span>
        )}
      </div>

      {/* Title */}
      <p style={{ margin: 0, fontSize: '14px', fontWeight: 600, color: '#1f2937', lineHeight: 1.4 }}>
        {title}
      </p>

      {/* Message */}
      {book.message && (
        <p style={{ margin: 0, fontSize: '12px', color: '#6b7280', lineHeight: 1.3 }}>
          {book.message}
        </p>
      )}

      {/* Progress bar (non-done) */}
      {book.status !== 'done' && book.progress > 0 && (
        <div style={{ height: 4, background: '#e5e7eb', borderRadius: 2, overflow: 'hidden' }}>
          <div style={{ height: '100%', width: `${book.progress}%`, background: color, borderRadius: 2 }} />
        </div>
      )}

      {/* Actions */}
      <div style={{ display: 'flex', gap: '8px', marginTop: 'auto' }}>
        {isDone && (
          <button
            onClick={(e) => { e.stopPropagation(); onOpen(book) }}
            style={{ flex: 1, padding: '7px', background: '#4f46e5', color: 'white', border: 'none', borderRadius: '6px', cursor: 'pointer', fontSize: '13px', fontWeight: 600 }}
          >
            打开阅读
          </button>
        )}
        {isResumable && (
          <button
            onClick={(e) => { e.stopPropagation(); onResume(book) }}
            style={{ flex: 1, padding: '7px', background: '#f59e0b', color: 'white', border: 'none', borderRadius: '6px', cursor: 'pointer', fontSize: '13px', fontWeight: 600 }}
          >
            继续翻译
          </button>
        )}
      </div>
    </div>
  )
}
