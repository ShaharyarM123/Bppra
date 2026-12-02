// Source name -> flat SVG thumbnail (same set the Live Scraping page uses).
const SOURCE_IMAGES = {
  fpsc: '/sources/fpsc.svg',
  ppsc: '/sources/ppsc.svg',
  bpsc: '/sources/bpsc.svg',
  kppsc: '/sources/kppsc.svg',
  jobscenter: '/sources/jobscenter.svg',
  bppraofficial: '/sources/bppra-official.svg',
  googlenews: '/sources/google-news.svg',
  websearch: '/sources/web-search.svg',
}

const sourceKey = (name) => String(name || '').toLowerCase().replace(/[^a-z]/g, '')

export const sourceImage = (name) => SOURCE_IMAGES[sourceKey(name)] || '/sources/generic-job.svg'
