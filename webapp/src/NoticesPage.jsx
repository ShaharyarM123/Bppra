import Notices from './components/Notices'
import { useNotices } from './hooks/useNotices'
import { useJobs } from './hooks/useJobs'

export default function NoticesPage() {
  return <Notices feed={useNotices()} jobsApi={useJobs()} />
}
