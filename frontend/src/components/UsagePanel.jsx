import { useState, useEffect } from 'react'
import axios from 'axios'

const MODELS = [
  { value: 'qwen-turbo', label: 'qwen-turbo（快速，低成本）' },
  { value: 'qwen-plus',  label: 'qwen-plus（均衡）' },
  { value: 'qwen-max',   label: 'qwen-max（最高质量）' },
]

function StatusDot({ status }) {
  const colors = { ok: '#16a34a', error: '#dc2626', idle: '#d1d5db', testing: '#f59e0b' }
  const labels = { ok: '✓ 连通', error: '✗ 失败', idle: '未测试', testing: '测试中…' }
  const c = colors[status] || colors.idle
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontSize: 12, color: c, fontWeight: 600 }}>
      <span style={{ width: 8, height: 8, borderRadius: '50%', background: c, display: 'inline-block' }} />
      {labels[status] || labels.idle}
    </span>
  )
}

function ProviderCard({ title, badge, children }) {
  return (
    <div style={{ border: '1px solid #e5e7eb', borderRadius: 10, padding: '14px 16px', marginBottom: 12 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
        <span style={{ fontWeight: 700, fontSize: 13, color: '#1f2937' }}>{title}</span>
        {badge && (
          <span style={{ fontSize: 10, fontWeight: 700, padding: '2px 7px', borderRadius: 20,
            background: '#eef2ff', color: '#4f46e5' }}>{badge}</span>
        )}
      </div>
      {children}
    </div>
  )
}

function inputStyle(disabled) {
  return {
    width: '100%', padding: '7px 10px', border: '1px solid #d1d5db',
    borderRadius: 6, fontSize: 13, boxSizing: 'border-box',
    background: disabled ? '#f9fafb' : 'white', color: '#1f2937',
  }
}

function TestButton({ onClick, testing }) {
  return (
    <button onClick={onClick} disabled={testing}
      style={{ padding: '6px 14px', background: testing ? '#e5e7eb' : '#f3f4f6',
        border: '1px solid #d1d5db', borderRadius: 6, cursor: testing ? 'default' : 'pointer',
        fontSize: 12, fontWeight: 600, color: '#374151', whiteSpace: 'nowrap' }}>
      {testing ? '测试中…' : '联通测试'}
    </button>
  )
}

export default function UsagePanel({ onClose }) {
  const [stats, setStats]           = useState({})
  const [chainName, setChainName]   = useState('')
  const [baiduApiKey, setBaiduApiKey] = useState('')
  const [baiduSecret, setBaiduSecret] = useState('')
  const [baiduSecretSet, setBaiduSecretSet] = useState(false)
  const [bailianKey, setBailianKey] = useState('')
  const [bailianKeySet, setBailianKeySet] = useState(false)
  const [bailianModel, setBailianModel] = useState('qwen-turbo')
  const [saving, setSaving]         = useState(false)
  const [saveMsg, setSaveMsg]       = useState('')
  const [testStatus, setTestStatus] = useState({ google: 'idle', baidu: 'idle', bailian: 'idle' })
  const [testMsg, setTestMsg]       = useState({ google: '', baidu: '', bailian: '' })

  useEffect(() => {
    axios.get('/api/usage').then(r => setStats(r.data)).catch(() => {})
    axios.get('/api/config/keys').then(r => {
      const d = r.data
      setBaiduApiKey(d.baidu_api_key || '')
      setBaiduSecretSet(!!d.baidu_secret_set)
      setBailianKeySet(!!d.bailian_api_key_set)
      setBailianModel(d.bailian_model || 'qwen-turbo')
      setChainName(d.chain || '')
    }).catch(() => {})
  }, [])

  const handleSave = async () => {
    setSaving(true); setSaveMsg('')
    const body = { baidu_api_key: baiduApiKey, bailian_model: bailianModel }
    if (baiduSecret)  body.baidu_secret    = baiduSecret
    if (bailianKey)   body.bailian_api_key = bailianKey
    try {
      const r = await axios.post('/api/config/keys', body)
      setChainName(r.data.chain || '')
      if (baiduSecret)  { setBaiduSecretSet(true);  setBaiduSecret('') }
      if (bailianKey)   { setBailianKeySet(true);    setBailianKey('') }
      setSaveMsg('✓ 已保存，下次上传自动生效')
    } catch { setSaveMsg('✗ 保存失败') }
    setSaving(false)
  }

  const handleTest = async (provider) => {
    setTestStatus(s => ({ ...s, [provider]: 'testing' }))
    setTestMsg(s => ({ ...s, [provider]: '' }))
    try {
      const r = await axios.post('/api/config/test', { provider })
      if (r.data.status === 'ok') {
        setTestStatus(s => ({ ...s, [provider]: 'ok' }))
        setTestMsg(s => ({ ...s, [provider]: `"${r.data.result}"` }))
      } else {
        setTestStatus(s => ({ ...s, [provider]: 'error' }))
        setTestMsg(s => ({ ...s, [provider]: r.data.error || '未知错误' }))
      }
    } catch (e) {
      setTestStatus(s => ({ ...s, [provider]: 'error' }))
      setTestMsg(s => ({ ...s, [provider]: e.response?.data?.detail || e.message }))
    }
  }

  const USAGE_KEYS = [
    { key: 'google',  label: 'Google Translate' },
    { key: 'baidu',   label: '百度智能云' },
    { key: 'bailian', label: '百炼 DashScope' },
  ]

  return (
    <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.45)',
      display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 2000 }}>
      <div style={{ background: 'white', borderRadius: 16, padding: '28px 28px 24px',
        width: 520, maxWidth: '94vw', maxHeight: '90vh', overflowY: 'auto' }}>

        {/* Header */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 }}>
          <div>
            <h3 style={{ margin: 0, fontSize: 16, fontWeight: 700 }}>翻译通道配置</h3>
            {chainName && (
              <p style={{ margin: '4px 0 0', fontSize: 12, color: '#6b7280' }}>
                当前链路：{chainName}
              </p>
            )}
          </div>
          <button onClick={onClose} style={{ background: 'none', border: 'none',
            fontSize: 22, cursor: 'pointer', color: '#9ca3af', lineHeight: 1 }}>×</button>
        </div>

        {/* Usage stats */}
        <div style={{ marginBottom: 20 }}>
          <p style={{ margin: '0 0 8px', fontSize: 12, fontWeight: 600, color: '#6b7280',
            textTransform: 'uppercase', letterSpacing: '0.05em' }}>本次用量统计</p>
          <div style={{ display: 'flex', gap: 8 }}>
            {USAGE_KEYS.map(({ key, label }) => {
              const s = stats[key] || { requests: 0, chars: 0, errors: 0 }
              return (
                <div key={key} style={{ flex: 1, padding: '8px 10px', background: '#f9fafb',
                  borderRadius: 8, fontSize: 12 }}>
                  <div style={{ fontWeight: 600, color: '#374151', marginBottom: 3 }}>{label}</div>
                  <div style={{ color: '#6b7280' }}>{s.requests} 次 · {(s.chars/1000).toFixed(1)}K 字</div>
                  {s.errors > 0 && <div style={{ color: '#dc2626' }}>⚠ {s.errors} 错误</div>}
                </div>
              )
            })}
          </div>
        </div>

        <hr style={{ border: 'none', borderTop: '1px solid #e5e7eb', margin: '0 0 16px' }} />

        {/* Google */}
        <ProviderCard title="Google Translate" badge="第一优先">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <p style={{ margin: 0, fontSize: 12, color: '#6b7280' }}>
              免费非官方通道，无需配置 API Key
            </p>
            <TestButton onClick={() => handleTest('google')} testing={testStatus.google === 'testing'} />
          </div>
          <div style={{ marginTop: 6, minHeight: 18 }}>
            <StatusDot status={testStatus.google} />
            {testMsg.google && (
              <span style={{ marginLeft: 8, fontSize: 12,
                color: testStatus.google === 'ok' ? '#16a34a' : '#dc2626' }}>
                {testMsg.google}
              </span>
            )}
          </div>
        </ProviderCard>

        {/* Baidu */}
        <ProviderCard title="百度智能云机器翻译" badge="第二优先">
          <div style={{ display: 'flex', gap: 8, marginBottom: 8 }}>
            <div style={{ flex: 1 }}>
              <label style={{ fontSize: 11, color: '#6b7280', display: 'block', marginBottom: 3 }}>
                API Key
              </label>
              <input value={baiduApiKey} onChange={e => setBaiduApiKey(e.target.value)}
                placeholder="百度智能云 API Key" style={inputStyle(false)} />
            </div>
            <div style={{ flex: 1 }}>
              <label style={{ fontSize: 11, color: '#6b7280', display: 'block', marginBottom: 3 }}>
                Secret Key {baiduSecretSet && !baiduSecret && <span style={{ color: '#16a34a' }}>（已设置）</span>}
              </label>
              <input type="password" value={baiduSecret} onChange={e => setBaiduSecret(e.target.value)}
                placeholder={baiduSecretSet ? '留空保持原密钥' : '百度智能云 Secret Key'}
                style={inputStyle(false)} />
            </div>
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <p style={{ margin: 0, fontSize: 11, color: '#9ca3af' }}>
              文本翻译通用版 · 每月 200 万免费字符
            </p>
            <TestButton onClick={() => handleTest('baidu')} testing={testStatus.baidu === 'testing'} />
          </div>
          <div style={{ marginTop: 6, minHeight: 18 }}>
            <StatusDot status={testStatus.baidu} />
            {testMsg.baidu && (
              <span style={{ marginLeft: 8, fontSize: 12,
                color: testStatus.baidu === 'ok' ? '#16a34a' : '#dc2626' }}>
                {testMsg.baidu}
              </span>
            )}
          </div>
        </ProviderCard>

        {/* Bailian */}
        <ProviderCard title="百炼 DashScope（通义千问）" badge="第三优先">
          <div style={{ display: 'flex', gap: 8, marginBottom: 8 }}>
            <div style={{ flex: 2 }}>
              <label style={{ fontSize: 11, color: '#6b7280', display: 'block', marginBottom: 3 }}>
                API Key {bailianKeySet && !bailianKey && <span style={{ color: '#16a34a' }}>（已设置）</span>}
              </label>
              <input type="password" value={bailianKey} onChange={e => setBailianKey(e.target.value)}
                placeholder={bailianKeySet ? '留空保持原密钥' : 'sk-...'}
                style={inputStyle(false)} />
            </div>
            <div style={{ flex: 1 }}>
              <label style={{ fontSize: 11, color: '#6b7280', display: 'block', marginBottom: 3 }}>模型</label>
              <select value={bailianModel} onChange={e => setBailianModel(e.target.value)}
                style={{ ...inputStyle(false), paddingTop: 6, paddingBottom: 6 }}>
                {MODELS.map(m => <option key={m.value} value={m.value}>{m.label}</option>)}
              </select>
            </div>
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <p style={{ margin: 0, fontSize: 11, color: '#9ca3af' }}>
              LLM 翻译，质量最高，费用约 ¥0.3/百万 token
            </p>
            <TestButton onClick={() => handleTest('bailian')} testing={testStatus.bailian === 'testing'} />
          </div>
          <div style={{ marginTop: 6, minHeight: 18 }}>
            <StatusDot status={testStatus.bailian} />
            {testMsg.bailian && (
              <span style={{ marginLeft: 8, fontSize: 12,
                color: testStatus.bailian === 'ok' ? '#16a34a' : '#dc2626' }}>
                {testMsg.bailian}
              </span>
            )}
          </div>
        </ProviderCard>

        {/* Save */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginTop: 4 }}>
          <button onClick={handleSave} disabled={saving}
            style={{ flex: 1, padding: '10px', background: saving ? '#e5e7eb' : '#4f46e5',
              color: 'white', border: 'none', borderRadius: 8,
              cursor: saving ? 'default' : 'pointer', fontSize: 14, fontWeight: 700 }}>
            {saving ? '保存中…' : '保存所有配置'}
          </button>
          {saveMsg && (
            <span style={{ fontSize: 13, color: saveMsg.startsWith('✓') ? '#16a34a' : '#dc2626' }}>
              {saveMsg}
            </span>
          )}
        </div>

      </div>
    </div>
  )
}
