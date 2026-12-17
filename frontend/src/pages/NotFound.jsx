import { Link } from 'react-router-dom'
export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-3 p-6 text-center">
      <p className="text-5xl font-semibold text-accent">404</p>
      <p className="text-mute">This page does not exist.</p>
      <Link to="/" className="btn-primary">Back to dashboard</Link>
    </div>
  )
}
