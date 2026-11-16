import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'

// "Something changed": one number shared by the whole signed-in app.
//
// Adding a transaction from the quick-add button changes what the dashboard,
// the budgets and the goals should show, but those pages know nothing about
// the button. Instead of wiring every page to every form, anything that
// changes data calls changed(), the number goes up by one, and every page
// that loaded data with useLoad loads it again.
export const DataContext = createContext({ version: 0, changed: () => {} })

export function useData() {
  return useContext(DataContext)
}

// Loads something from the backend and keeps it current.
//
//   const { data, loading, error, reload } = useLoad(() => api.listBills(today), [today])
//
// It loads when the page opens, again when anything in `deps` changes, and
// again whenever data changes anywhere in the app (see DataContext).
//
// While it reloads, the old data stays on screen instead of flashing back to
// "Loading…". If two loads overlap (typing in a search box), only the answer
// to the newest one is kept, so an old slow answer can never overwrite a newer
// one.
export function useLoad(load, deps = []) {
  const [state, setState] = useState({ data: null, loading: true, error: null })
  const newest = useRef(0)
  const { version } = useData()

  const reload = useCallback(async () => {
    const id = ++newest.current
    setState((s) => ({ ...s, loading: true, error: null }))
    try {
      const data = await load()
      if (id === newest.current) setState({ data, loading: false, error: null })
    } catch (err) {
      if (id === newest.current) {
        setState((s) => ({ data: s.data, loading: false, error: err.message }))
      }
    }
    // `load` is a new function on every render; what it depends on is listed
    // by the caller in `deps`, exactly like useEffect.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)

  useEffect(() => {
    reload()
  }, [reload, version])

  return { ...state, reload }
}
