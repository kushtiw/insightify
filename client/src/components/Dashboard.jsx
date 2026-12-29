import { useEffect, useState } from 'react'
import { analyticsURL, fetchJSON } from '../api'
import NowPlaying from './NowPlaying'
import StatCards from './StatCards'
import TopTracks from './TopTracks'
import TopArtists from './TopArtists'
import RecentlyPlayed from './RecentlyPlayed'
import Analytics from './Analytics'

export default function Dashboard() {
  const [data, setData] = useState(null)
  const [recent, setRecent] = useState([])
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    Promise.all([
      fetchJSON('/api/recently-played'),
      fetchJSON(analyticsURL('all')),
      fetchJSON('/api/top-tracks?time_range=medium_term'),
      fetchJSON('/api/top-artists?time_range=medium_term'),
    ]).then(([r, analytics, topTracks, topArtists]) => {
      setRecent(r)
      setData({ analytics, topTracks, topArtists })
    }).catch(err => {
      console.error(err)
      setFailed(true)
    })

    const recentTimer = setInterval(async () => {
      const r = await fetchJSON('/api/recently-played').catch(() => null)
      if (r) setRecent(r)
    }, 30000)

    return () => clearInterval(recentTimer)
  }, [])

  if (failed) return <p className="empty">Couldn’t load your Spotify data. Refresh the page to try again.</p>
  // The sections take their starting data once, so wait until it has all arrived.
  if (!data) return <p className="empty">Loading your listening data…</p>

  return (
    <>
      <NowPlaying />
      <StatCards topTracks={data.topTracks} topArtists={data.topArtists} recentCount={recent.length} />
      <TopTracks initial={data.topTracks} />
      <TopArtists initial={data.topArtists} />
      <Analytics initial={data.analytics} />
      <RecentlyPlayed items={recent} />
    </>
  )
}
