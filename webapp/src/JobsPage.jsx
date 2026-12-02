import Jobs from './components/Jobs'
import NotifyPrompt from './components/NotifyPrompt'
import { useJobs } from './hooks/useJobs'
import { useNotify } from './hooks/useNotify'

export default function JobsPage({ initialRequest }) {
  const feed = useJobs(initialRequest)
  const alerts = useNotify()

  return (
    <>
      <Jobs api={feed} notify={alerts} />
      <NotifyPrompt show={alerts.showPrompt} onAllow={alerts.allow} onDismiss={alerts.dismiss} />
    </>
  )
}
