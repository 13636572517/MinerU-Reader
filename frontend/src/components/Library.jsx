import { useState, useEffect } from 'react'
import axios from 'axios'
import BookCard from './BookCard.jsx'

const POLL_MS = 3000

export default function Library({ onOpen, onAddBook, onResume }) {
  const [books, setBooks] = useState([])

  useEffect(() => {
    const load = () => axios.get('/api/library').then(r => setBooks(r.data)).catch(() => {})
    load()
    const t = setInterval(load, POLL_MS)
    return () => clearInterval(t)
  }, [])

  return (
    <div style={{ maxWidth: '1100px', margin: '0 auto' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '24px' }}>
        <h2 style={{ margin: 0, fontSize: '18px', fontWeight: 700, color: '#1f2937' }}>
          我的书架 ({books.length})
        </h2>
        <button
          onClick={onAddBook}
          style={{ padding: '10px 20px', background: '#4f46e5', color: 'white', border: 'none', borderRadius: '8px', cursor: 'pointer', fontSize: '14px', fontWeight: 600 }}
        >
          + 添加杂志
        </button>
      </div>

      {books.length === 0 ? (
        <div style={{ textAlign: 'center', padding: '80px 0', color: '#9ca3af' }}>
          <p style={{ fontSize: '48px', marginBottom: '16px' }}>📚</p>
          <p style={{ fontSize: '16px' }}>书架还是空的，点击"添加杂志"上传 PDF</p>
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))', gap: '16px' }}>
          {books.map(book => (
            <BookCard key={book.task_id} book={book} onOpen={onOpen} onResume={onResume} />
          ))}
        </div>
      )}
    </div>
  )
}
