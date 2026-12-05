import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MotionConfig } from 'motion/react'
import App from './App'
import './base.css'

const client = new QueryClient({defaultOptions: {queries: {retry: 1, refetchOnWindowFocus: true}, mutations: {retry: false}}})
createRoot(document.getElementById('root')!).render(
  <StrictMode><BrowserRouter><QueryClientProvider client={client}><MotionConfig reducedMotion="user">
    <App />
  </MotionConfig></QueryClientProvider></BrowserRouter></StrictMode>,
)
if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  window.addEventListener('load', () => { void navigator.serviceWorker.register('/sw.js').catch(() => undefined) })
}
