import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import { AuthProvider } from './context/AuthContext'
import { ThemeProvider } from './context/ThemeContext'
import { ToastProvider } from './context/ToastContext'
import { registerServiceWorker } from './hooks/usePwa'
import './index.css'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider><ThemeProvider><ToastProvider><App /></ToastProvider></ThemeProvider></AuthProvider>
    </BrowserRouter>
  </React.StrictMode>,
)

registerServiceWorker()
