import { useState, useCallback } from 'react'
import api from '../lib/api'

export function useApi() {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const request = useCallback(async (method, url, data = null, config = {}) => {
    setLoading(true)
    setError(null)
    try {
      const res = await api({ method, url, data, ...config })
      return res.data
    } catch (err) {
      const message = err.response?.data?.detail ||
        Object.values(err.response?.data || {}).flat().join(', ') ||
        err.message || 'An error occurred'
      setError(message)
      throw err
    } finally {
      setLoading(false)
    }
  }, [])

  const get = (url, params) => request('get', url, null, { params })
  const post = (url, data, config) => request('post', url, data, config)
  const put = (url, data) => request('put', url, data)
  const patch = (url, data) => request('patch', url, data)
  const del = (url) => request('delete', url)

  return { loading, error, get, post, put, patch, del }
}

