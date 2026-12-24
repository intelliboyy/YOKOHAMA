'use client'

import { DisplayedCount, RealtimeIndicator, StatusbarConnection, StatusbarLatency } from '@/components/system/system-widgets'
import { useCameraStore } from '@/lib/stores/camera-store'
import { APP_VERSION } from '@/lib/version'

function OnlineCount() {
  const label = useCameraStore((s) => `${s.cameras.filter((c) => c.status === 'online').length}/${s.cameras.length} cameras online`)
  return <span>{label}</span>
}

export function StatusBar() {
  return <footer className="statusbar"><StatusbarConnection /><RealtimeIndicator /><OnlineCount /><DisplayedCount /><span className="status-spacer" /><StatusbarLatency /><span>v{APP_VERSION}</span></footer>
}
