import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import Header from './components/Header'
import Footer from './components/Footer'
import ScrollProgress from './components/ScrollProgress'
import { preloadJobs } from './hooks/useJobs'
import './styles.css'

const livePage = /^\/live-scraping(?:\/(?:index\.html)?)?$/.test(window.location.pathname) || window.location.hash === '#live-scraping'
const jobsPage = /^\/jobs(?:\/(?:index\.html)?)?$/.test(window.location.pathname)
const noticesPage = /^\/notices(?:\/(?:index\.html)?)?$/.test(window.location.pathname)

function redirectLegacyJobsLink() {
  const { pathname, search, hash } = window.location
  if (pathname !== '/' && pathname !== '/index.html') return false
  if (hash === '#live-scraping') {
    window.location.replace('/live-scraping/' + search)
    return true
  }
  if (hash !== '#jobs' && !/^#job-[a-f0-9]{16}$/.test(hash)) return false
  window.location.replace('/jobs/' + search + (hash === '#jobs' ? '' : hash))
  return true
}

if (!redirectLegacyJobsLink()) {
  if (!jobsPage && !livePage && !noticesPage) {
    window.addEventListener('hashchange', redirectLegacyJobsLink)
  }
  if (livePage) document.title = 'Live Agent Scraping | HireLoom'
  else if (jobsPage) document.title = 'Government jobs | HireLoom'
  else if (noticesPage) document.title = 'BPPRA tenders & notices | HireLoom'

  const initialRequest = jobsPage ? preloadJobs() : null
  const pageModule = livePage
    ? import('./LiveScraperPage')
    : jobsPage
      ? import('./JobsPage')
      : noticesPage
        ? import('./NoticesPage')
        : import('./App')

  pageModule.then(({ default: Page }) => {
    createRoot(document.getElementById('root')).render(
      <StrictMode>
        <ScrollProgress />
        <Header jobsPage={jobsPage} livePage={livePage} noticesPage={noticesPage} />
        <main id={jobsPage || livePage || noticesPage ? 'top' : undefined}>
          <Page initialRequest={initialRequest} />
        </main>
        <Footer />
      </StrictMode>,
    )
  })
}
