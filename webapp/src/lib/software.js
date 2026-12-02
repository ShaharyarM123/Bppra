export const SOFTWARE_LABEL = 'Software / IT'

const SOFTWARE_RE = /\b(software|developer|programmer|programming|web|website|application|full[\s-]?stack|frontend|front[\s-]?end|backend|back[\s-]?end|mobile app|android|ios|database|oracle|sql|devops|cloud|data processing|data entry|data science|machine learning|artificial intelligence|python|java|php|\.net|react|node|angular|laravel|wordpress|computer|information technology|mis|network|cyber|information security|security analyst|security engineer|gis|analyst)\b/i
const NOTICE_RE = /\b(public notice|press release|notification regarding|maintenance|maintainance)\b/i

export const isSoftwareJob = (job) =>
  SOFTWARE_RE.test(job.title || '') && !NOTICE_RE.test(job.title || '')
