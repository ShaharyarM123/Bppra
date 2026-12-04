import Notices from './components/Notices'
import { useNotices } from './hooks/useNotices'

export default function NoticesPage() {
  return <Notices feed={useNotices()} />
}
