import { useState, useEffect } from 'react'
import axios from 'axios'

export default function UsagePanel({ onClose }) {
  const [stats, setStats] = useState({})
  const [bailianKey, setBailianKey] = useState('')
  const [bailianModel, setBailianModel] = useState('qwen-turbo')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    axios.get('/api/usage').then(r => setStats(r.data)).catch(() => {})
  }, [])

  const handleSaveProvider = async () => {
    setSaving(true)
    try {
      await axios.post('/api/config/provider', { bailian_api_key: bailianKey, bailian_model: bailianModel })
      alert('配置已保存（本次运行有效）')
    } catch { alert('保存失败') }
    setSaving(false)
  }

  const PROVIDERS = [
    { key: 'google', label: 'Google Translate (主)' },
    { key: 'bailian', label: '百炼 DashScope (备)' },
  ]

  return (
    <div style={{
      position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.4)',
      display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 2000,
    }}>
      <div style={{ background: 'white', borderRadius: '16px', padding: '28px', width: '480px', maxWidth: '90vw' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
          <h3 style={{ margin: 0, fontSize: '16px' }}>翻译用量 & 配置</h3>
          <button onClick={onClose} style={{ background: 'none', border: 'none', fontSize: '20px', cursor: 'pointer', color: '#6b7280' }}>×</button>
        </div>

        {/* Usage stats */}
        <div style={{ marginBottom: '24px' }}>
          <p style={{ fontWeight: 600, fontSize: '13px', color: '#6b7280', marginBottom: '10px' }}>API 用量统计</p>
          {PROVIDERS.map(({ key, label }) => {
            const s = stats[key] || { requests: 0, chars: 0, errors: 0 }
            return (
              <div key={key} style={{ padding: '10px 14px', background: '#f9fafb', borderRadius: '8px', marginBottom: '8px' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                  <span style={{ fontWeight: 600, fontSize: '13px' }}>{label}</span>
                  {s.errors > 0 && <span style={{ fontSize: '12px', color: '#dc2626' }}>⚠ {s.errors} 次错误</span>}
                </div>
                <div style={{ fontSize: '13px', color: '#6b7280', display: 'flex', gap: '16px' }}>
                  <span>请求 {s.requests} 次</span>
                  <span>字符 {(s.chars / 1000).toFixed(1)}K</span>
                </div>
              </div>
            )
          })}
        </div>

        {/* Bailian config */}
        <div>
          <p style={{ fontWeight: 600, fontSize: '13px', color: '#6b7280', marginBottom: '10px' }}>百炼备用 API 配置</p>
          <input
            placeholder="DashScope API Key (sk-...)"
            value={bailianKey}
            onChange={e => setBailianKey(e.target.value)}
            style={{ width: '100%', padding: '8px 10px', border: '1px solid #d1d5db', borderRadius: '6px', fontSize: '13px', marginBottom: '8px', boxSizing: 'border-box' }}
          />
          <select
            value={bailianModel}
            onChange={e => setBailianModel(e.target.value)}
            style={{ width: '100%', padding: '8px 10px', border: '1px solid #d1d5db', borderRadius: '6px', fontSize: '13px', marginBottom: '12px' }}
          >
            <option value="qwen-turbo">qwen-turbo（快速，低成本）</option>
            <option value="qwen-plus">qwen-plus（均衡）</option>
            <option value="qwen-max">qwen-max（最高质量）</option>
          </select>
          <button
            onClick={handleSaveProvider}
            disabled={saving}
            style={{ width: '100%', padding: '10px', background: '#4f46e5', color: 'white', border: 'none', borderRadius: '8px', cursor: 'pointer', fontSize: '14px', fontWeight: 600 }}
          >
            {saving ? '保存中...' : '保存配置'}
          </button>
        </div>
      </div>
    </div>
  )
}
