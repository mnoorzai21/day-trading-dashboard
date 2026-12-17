import './DemoBanner.css'

/** Always visible in demo mode, so nobody mistakes the numbers for a real market. */
export function DemoBanner() {
  return (
    <div className="demo-banner" role="status">
      Demo — simulated data
    </div>
  )
}
