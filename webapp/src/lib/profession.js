import { SOFTWARE_LABEL } from './software'

// Canonical profession list — same set as the Jobs category filter.
export const PROFESSIONS = [
  SOFTWARE_LABEL,
  'Admin & HR',
  'Engineering & Works',
  'Finance & Accounts',
  'Management & Director',
  'Support & Lower Staff',
  'Other',
]

export const PROFESSION_META = {
  [SOFTWARE_LABEL]: { emoji: '💻', blurb: 'Software, web, IT, networks & data' },
  'Admin & HR': { emoji: '🗂️', blurb: 'Administration, establishment, HR' },
  'Engineering & Works': { emoji: '🏗️', blurb: 'Civil, electrical, construction & works' },
  'Finance & Accounts': { emoji: '📊', blurb: 'Finance, accounts, audit & budget' },
  'Management & Director': { emoji: '🎯', blurb: 'Management, director & planning roles' },
  'Support & Lower Staff': { emoji: '🧹', blurb: 'Support, driver, attendant & staff' },
  'Other': { emoji: '📎', blurb: 'Baaki sab categories' },
}

const KEY = 'hireloom.profession'

// null = user ne abhi profession set nahi kiya (gate dikhana hai)
export function getProfession() {
  try {
    const raw = localStorage.getItem(KEY)
    if (raw === 'all' || PROFESSIONS.includes(raw)) return raw
    return null
  } catch {
    return null
  }
}

export function saveProfession(value) {
  try {
    localStorage.setItem(KEY, value)
  } catch {
    // storage blocked (private mode) — session ke liye state hi kaam karegi
  }
}

// Notices tenders hain, jobs nahi — unhe department/title keywords se
// profession se match karte hain. 'all' = sab dikhao, 'Other' = jo kisi
// aur profession se match na kare.
const NOTICE_MATCH = {
  [SOFTWARE_LABEL]: /information technology|software|computer|digital|network|cyber|telecom|\bsystems?\b|\bMIS\b/i,
  'Admin & HR': /administrat|establishment|labour|manpower|general administration|\bS&GD\b|services and general|education|school|recruit|appointment|local government/i,
  'Engineering & Works': /engineer|works|construction|civil|housing|physical planning|building|road|bridge|\bwater\b|public health|energy|solar|electric|development/i,
  'Finance & Accounts': /finan|audit|account|revenue|treasury|budget/i,
  'Management & Director': /management|director|chief|commissioner|secretary|planning|project/i,
  'Support & Lower Staff': /attendant|driver|peon|sweeper|guard|naib qasid|sanitary|storeman|chowkidar|support/i,
}

const ALL_NOTICE_RES = Object.values(NOTICE_MATCH)

export function noticeMatchesProfession(post, profession) {
  if (!profession || profession === 'all') return true
  const haystack = [post.department, post.title, post.section]
    .filter(Boolean)
    .join(' ')
  if (profession === 'Other') return !ALL_NOTICE_RES.some((re) => re.test(haystack))
  const re = NOTICE_MATCH[profession]
  return re ? re.test(haystack) : true
}
