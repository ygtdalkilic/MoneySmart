import { useState } from 'react'
import { api } from '../api.js'

// Upload a CSV or Excel file of transactions and show what happened to each
// row. The backend checks every row; this component only sends the file and
// shows the reply (see docs/api-examples.md).
export default function ImportPanel({ validUser, onImported }) {
  const [file, setFile] = useState(null)
  // Changing the key empties the file box after a successful upload.
  const [inputKey, setInputKey] = useState(0)
  const [uploading, setUploading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)

  function pickFile(e) {
    setFile(e.target.files[0] ?? null)
    // The old result belongs to the old file.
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
      // Rows may have been saved, so the list above has to be refreshed.
      await onImported()
    } catch (err) {
      // The whole file was refused (wrong columns, wrong type, too big...).
      setError(err.message)
    } finally {
      setUploading(false)
    }
  }

  return (
    <section className="panel">
      <h2>Import transactions</h2>
      <p className="muted small">
        Choose a .csv or .xlsx file with the columns <code>date</code>,{' '}
        <code>type</code>, <code>category</code> and <code>amount</code>, and
        optionally <code>payment_method</code>, <code>saving_goal</code> and{' '}
        <code>note</code>. Dates look like 2026-10-01. Rows that pass are saved;
        rows that don&rsquo;t are listed below with the reason. A file you
        exported here can be imported again.
      </p>

      <form className="import-form" onSubmit={upload}>
        <input
          key={inputKey}
          type="file"
          accept=".csv,.xlsx"
          onChange={pickFile}
          disabled={!validUser || uploading}
          aria-label="File to import"
        />
        <button type="submit" disabled={!validUser || !file || uploading}>
          {uploading ? 'Importing…' : 'Import'}
        </button>
      </form>

      {error && <p className="error">{error}</p>}

      {result && (
        <div className="import-result">
          <p>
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
          {result.errors.length > 0 && (
            <p className="muted small">
              Row 1 is the header, so the first transaction is row 2, the same
              as in a spreadsheet.
            </p>
          )}
        </div>
      )}
    </section>
  )
}
