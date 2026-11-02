import { useState } from 'react'
import { api } from '../api.js'
import { IconUpload } from './Icons.jsx'
import { ErrorNote } from './AsyncState.jsx'

// Upload a CSV or Excel file of transactions and show what happened to each
// row. The backend checks every row; this component only sends the file and
// shows the reply (see docs/api-examples.md).
export default function ImportPanel({ validUser, onImported }) {
  const [file, setFile] = useState(null)
  const [inputKey, setInputKey] = useState(0)
  const [uploading, setUploading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)

  function pickFile(e) {
    setFile(e.target.files[0] ?? null)
    setResult(null)
    setError(null)
  }

  async function upload(e) {
    e.preventDefault()
    if (!file) return
    setError(null)
    setResult(null)
    setUploading(true)
    try {
      setResult(await api.importTransactions(file))
      setFile(null)
      setInputKey((k) => k + 1)
      await onImported()
    } catch (err) {
      setError(err.message)
    } finally {
      setUploading(false)
    }
  }

  return (
    <section className="panel">
      <div className="panel-head">
        <div className="panel-title-group">
          <p className="mono-tag">Batch Import</p>
          <h2>Import transactions</h2>
        </div>
      </div>
      <p className="muted small">
        Choose a .csv or .xlsx file with the columns <code>date</code>,{' '}
        <code>type</code>, <code>category</code> and <code>amount</code>, and
        optionally <code>payment_method</code>, <code>saving_goal</code> and{' '}
        <code>note</code>. Dates look like 2026-10-01. Rows that pass are saved;
        rows that don&rsquo;t are listed below with the reason. A category
        that isn&rsquo;t on the category list is saved as <em>Other</em>.
      </p>

      <form className="import-form" onSubmit={upload}>
        <input
          key={inputKey}
          type="file"
          accept=".csv,.xlsx"
          onChange={pickFile}
          disabled={!validUser || uploading}
          aria-label="File to import"
          style={{ background: 'var(--surface-alt)' }}
        />
        <button type="submit" disabled={!validUser || !file || uploading}>
          <IconUpload size={15} />
          {uploading ? 'Importing…' : 'Import file'}
        </button>
      </form>

      {error && <ErrorNote message={error} />}

      {result && (
        <div className="import-result" style={{ background: 'var(--surface-alt)', padding: '16px', borderRadius: '12px' }}>
          <p style={{ fontWeight: 600, color: 'var(--text-h)' }}>
            <strong>{result.saved}</strong> saved,{' '}
            <strong>{result.rejected}</strong> refused.
          </p>
          {result.errors.length > 0 && (
            <table className="import-table">
              <thead>
                <tr>
                  <th>Row</th>
                  <th>Why it was refused</th>
                </tr>
              </thead>
              <tbody>
                {result.errors.map((e) => (
                  <tr key={`${e.row}-${e.reason}`}>
                    <td>{e.row}</td>
                    <td>{e.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {result.changed?.length > 0 && (
            <table className="import-table">
              <thead>
                <tr>
                  <th>Row</th>
                  <th>Saved, with this change</th>
                </tr>
              </thead>
              <tbody>
                {result.changed.map((c) => (
                  <tr key={c.row}>
                    <td>{c.row}</td>
                    <td>{c.change}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {(result.errors.length > 0 || result.changed?.length > 0) && (
            <p className="muted small" style={{ marginTop: '8px' }}>
              Row 1 is the header, so the first transaction is row 2, the same
              as in a spreadsheet.
            </p>
          )}
        </div>
      )}
    </section>
  )
}
