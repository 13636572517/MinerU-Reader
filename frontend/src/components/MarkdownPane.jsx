import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

const PAGE_SEP = '%%PAGE_BREAK%%'

const styles = {
  pane: {
    flex: 1,
    minWidth: 0,
    background: 'white',
    borderRadius: '10px',
    padding: '24px 32px',
    overflowY: 'auto',
    fontSize: '15px',
    lineHeight: '1.8',
    color: '#1a1a1a',
  },
  paneHeader: {
    position: 'sticky',
    top: 0,
    background: 'white',
    borderBottom: '1px solid #e5e7eb',
    padding: '8px 0 12px',
    marginBottom: '16px',
    fontSize: '13px',
    fontWeight: 600,
    color: '#6b7280',
    textTransform: 'uppercase',
    letterSpacing: '0.05em',
    zIndex: 1,
  },
  pageDivider: {
    display: 'flex',
    alignItems: 'center',
    gap: 8,
    margin: '20px 0',
    opacity: 0.4,
  },
}

const markdownComponents = {
  img: ({ src, alt }) => (
    <img
      src={src}
      alt={alt}
      style={{ maxWidth: '100%', height: 'auto', borderRadius: '6px', margin: '12px 0' }}
    />
  ),
  table: ({ children }) => (
    <div style={{ overflowX: 'auto', margin: '16px 0' }}>
      <table style={{ borderCollapse: 'collapse', width: '100%', fontSize: '14px' }}>
        {children}
      </table>
    </div>
  ),
  th: ({ children }) => (
    <th style={{ padding: '8px 12px', background: '#f3f4f6', border: '1px solid #e5e7eb', textAlign: 'left' }}>
      {children}
    </th>
  ),
  td: ({ children }) => (
    <td style={{ padding: '8px 12px', border: '1px solid #e5e7eb' }}>
      {children}
    </td>
  ),
  code: ({ children }) => {
    const isBlock = String(children).includes('\n')
    return isBlock ? (
      <pre style={{ background: '#1e1e2e', color: '#cdd6f4', padding: '16px', borderRadius: '8px', overflowX: 'auto' }}>
        <code style={{ fontSize: '13px' }}>{children}</code>
      </pre>
    ) : (
      <code style={{ background: '#f3f4f6', padding: '2px 5px', borderRadius: '3px', fontSize: '13px' }}>
        {children}
      </code>
    )
  },
}

export default function MarkdownPane({ label, content, scrollRef, onScroll }) {
  const pages = content.split(PAGE_SEP)
  const isPaged = pages.length > 1

  return (
    <div ref={scrollRef} onScroll={onScroll} style={styles.pane}>
      <div style={styles.paneHeader}>{label}</div>
      {isPaged ? (
        pages.map((page, i) => (
          <div key={i} data-page-idx={i}>
            <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
              {page.trim()}
            </ReactMarkdown>
            {i < pages.length - 1 && (
              <div style={styles.pageDivider}>
                <div style={{ flex: 1, height: 1, background: '#d1d5db' }} />
                <span style={{ fontSize: 11, color: '#9ca3af', whiteSpace: 'nowrap' }}>— {i + 1} —</span>
                <div style={{ flex: 1, height: 1, background: '#d1d5db' }} />
              </div>
            )}
          </div>
        ))
      ) : (
        <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
          {content}
        </ReactMarkdown>
      )}
    </div>
  )
}
